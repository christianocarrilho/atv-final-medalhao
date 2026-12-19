import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import asyncpg

from pipeline.carga import ingerir, ler_arquivos_v2, publicar_estados
from pipeline.estados import validar_v2

CORTE = datetime.fromisoformat("2026-12-21T12:00:00-04:00")
FONTES = ler_arquivos_v2(Path("dados/referencia"))


class Gold(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(self.db.close)
        tx = self.db.transaction()
        await tx.start()

        async def reverter():
            await tx.rollback()

        self.addAsyncCleanup(reverter)
        await self.carregar(FONTES)

    async def carregar(self, fontes):
        foto, arquivos = await ingerir(self.db, fontes, corte=CORTE)
        dados = validar_v2(*arquivos, CORTE)
        await publicar_estados(self.db, foto, dados, incluir_gold=True)

    async def linhas(self, sql):
        return [tuple(r) for r in await self.db.fetch(sql)]

    async def test_atividade_origem_responsavel(self):
        self.assertEqual(await self.linhas("""
            SELECT extract(month FROM mes), executor, cadastros, distribuicoes, conclusoes, conflitos
            FROM gold.atividade ORDER BY mes, executor
        """), [(11,'B',1,1,0,0), (11,'C',1,0,0,0), (12,'A',4,4,0,0),
               (12,'B',4,2,0,0), (12,'C',4,3,0,0), (12,'G',0,0,1,0)])
        self.assertEqual(await self.linhas("""
            SELECT origem, saldo_anterior, cadastros, conclusoes, devolucoes, pendentes
            FROM gold.saldos WHERE mes='2026-12-01' ORDER BY origem
        """), [('A',0,4,0,0,4), ('B',1,4,1,1,3), ('C',1,4,0,0,5)])
        self.assertEqual(await self.linhas("""
            SELECT setor, sum(pendentes) FROM gold.filas WHERE mes='2026-12-01'
            GROUP BY setor ORDER BY setor
        """), [('A',1), ('B',1), ('C',4), ('G',6)])
        self.assertEqual(await self.linhas("""
            SELECT faixa_idade, sum(pendentes) FROM gold.filas WHERE mes='2026-12-01'
            GROUP BY faixa_idade ORDER BY 1
        """), [('0-7',4), ('16-30',3), ('8-15',5)])
        self.assertEqual(await self.linhas("""
            SELECT tema, sum(pendentes) FROM gold.filas WHERE mes='2026-12-01'
            AND estado='ENCAMINHADO_AO_GABINETE' GROUP BY tema ORDER BY 1
        """), [('CONVENIOS',1), ('LICITACOES',2), ('SERVIDORES',3)])
        self.assertEqual(await self.linhas("""
            SELECT processo_id, estado, setor, parcial, ato_final_em, ultima_movimentacao <= corte
            FROM gold.processos_mensais WHERE mes='2026-11-01' ORDER BY 1
        """), [('P05','EM_ELABORACAO','B',False,None,True), ('P13','ACEITO','C',False,None,True)])

    async def test_fluxo(self):
        linhas = await self.linhas("""
            SELECT estado, sum(saldo_anterior), sum(entradas), sum(saidas), sum(pendentes)
            FROM gold.fluxo WHERE mes='2026-12-01' GROUP BY estado
        """)
        self.assertEqual({e: valores for e, *valores in linhas}, {
            'RECEBIDO':[0,12,10,2], 'ACEITO':[1,9,9,1], 'EM_ELABORACAO':[1,9,8,2],
            'EM_REVISAO':[0,8,7,1], 'ENCAMINHADO_AO_GABINETE':[0,7,1,6],
            'EM_ELABORACAO_GABINETE':[0,1,1,0], 'EM_REVISAO_GABINETE':[0,1,1,0],
            'ASSINADO_GABINETE':[0,1,1,0],
        })
        self.assertEqual(await self.linhas("""
            SELECT aberta, quantidade, media, mediana, p90 FROM gold.permanencia
            WHERE mes='2026-12-01' AND estado='EM_REVISAO' AND setor IS NULL ORDER BY aberta
        """), [(False,7,timedelta(seconds=1146599)/7,timedelta(hours=48),timedelta(hours=85,minutes=3)),
               (True,1,*([timedelta(hours=72)]*3))])
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM gold.trajetoria"), 56)
        self.assertEqual(await self.db.fetchval("""
            SELECT count(*) FROM gold.passagens WHERE processo_id='P03' AND estado='EM_REVISAO'
        """), 1)

    async def test_taxas(self):
        self.assertEqual(await self.linhas("""
            SELECT indicador, numerador, denominador, excluidos, percentual::text
            FROM gold.taxas WHERE mes='2026-12-01' AND executor IS NULL AND modalidade IS NULL ORDER BY 1
        """), [('ATO_FINAL',3,7,0,'42.86'), ('DISTRIBUICAO_48H',7,8,1,'87.50'),
               ('DISTRIBUIDO_VENCIDO',1,8,1,'12.50'), ('TRIAGEM',9,10,0,'90.00')])
        self.assertEqual(await self.linhas("""
            SELECT coalesce(executor,modalidade), numerador, denominador FROM gold.taxas
            WHERE indicador='ATO_FINAL' AND (executor IS NULL) <> (modalidade IS NULL) ORDER BY 1
        """), [('A',1,3), ('B',2,3), ('C',0,1), ('REGULAR',2,5), ('URGENTE',1,2)])
        self.assertEqual(await self.linhas("""
            SELECT modalidade, avaliaveis, ja_vencidos, mediana_saldo FROM gold.revisoes ORDER BY 1
        """), [('REGULAR',6,1,timedelta(seconds=222299)), ('URGENTE',2,1,timedelta(seconds=4650))])
        self.assertEqual(await self.linhas("""
            SELECT estado_no_vencimento, sum(quantidade) FROM gold.situacoes
            WHERE estado_no_vencimento IS NOT NULL GROUP BY 1 ORDER BY 1
        """), [('ACEITO',1), ('EM_ELABORACAO',1), ('EM_REVISAO',2), ('SEM_HISTORICO',1)])
        self.assertEqual(await self.linhas("""
            SELECT consumo_percentual::float, distribuicao_pontual, distribuido_vencido
            FROM gold.processos_mensais WHERE processo_id='P02'
        """), [(107.8125,True,True)])

    async def test_sem_denominador(self):
        p, a, m = FONTES
        # Em B a distribuição de P06 já não tem hora real. Retirar também a de P14.
        p = p.replace(b'P14,SERVIDORES,NORMAL,2026-12-21,06:00:00-04:00,1',
                      b'P14,SERVIDORES,NORMAL,2026-12-21,,0')
        await self.carregar((p, a, m))
        self.assertEqual(await self.linhas("""
            SELECT numerador, denominador, excluidos, percentual FROM gold.taxas
            WHERE mes='2026-12-01' AND executor='B' AND modalidade IS NULL
              AND indicador='DISTRIBUICAO_48H'
        """), [(0,0,2,None)])

    async def test_doze_meses(self):
        await self.carregar(ler_arquivos_v2(Path("dados/demo_v2")))
        self.assertEqual(await self.linhas("""
            SELECT count(DISTINCT mes), count(*), count(DISTINCT mes) FILTER (WHERE parcial)
            FROM gold.processos_mensais
        """), [(12,4351,1)])
        self.assertEqual(await self.linhas("""
            SELECT sum(cadastros), sum(conclusoes), sum(devolucoes),
                   sum(pendentes) FILTER (WHERE mes='2026-12-01') FROM gold.saldos
        """), [(655,601,27,27)])
        self.assertEqual(await self.linhas("""
            SELECT mes FROM gold.situacoes WHERE situacao_setorial='VENCIDO' ORDER BY mes
        """), [(CORTE.date().replace(month=m,day=1),) for m in (8,11)])
        self.assertEqual(await self.db.fetchval("""
            SELECT count(*) FROM gold.afericoes WHERE indicador='ATO_FINAL' AND NOT resultado
        """), 69)

    async def fotografia(self):
        tabelas = ['silver.processos_v2', 'silver.auditoria_v2', 'silver.movimentos',
                   'gold.atos', 'gold.processos_mensais', 'gold.passagens', 'gold.trajetoria']
        return [await self.linhas(f'SELECT t.* FROM {nome} t ORDER BY t') for nome in tabelas]

    async def test_reexecucao_correcao_rollback(self):
        self.assertEqual(await self.linhas("SELECT executor, tema, conclusoes FROM gold.conclusoes_tema"),
                         [('G','LICITACOES',1)])
        antes = await self.fotografia()
        await self.carregar(FONTES)
        self.assertEqual(await self.fotografia(), antes)
        p, a, m = FONTES
        corrigidas = (p.replace(b'P05,LICITACOES', b'P05,LGPD'), a, m)
        # Força uma falha após a gravação dos processos e antes de completar as passagens.
        await self.db.execute("""
            ALTER TABLE gold.passagens ADD CONSTRAINT falha_teste
            CHECK (NOT (processo_id='P05' AND tema='LGPD'))
        """)
        with self.assertRaises(asyncpg.CheckViolationError):
            await self.carregar(corrigidas)
        self.assertEqual(await self.fotografia(), antes)
        await self.db.execute("ALTER TABLE gold.passagens DROP CONSTRAINT falha_teste")
        await self.carregar(corrigidas)
        self.assertEqual(await self.linhas("SELECT executor, tema, conclusoes FROM gold.conclusoes_tema"),
                         [('G','LGPD',1)])
