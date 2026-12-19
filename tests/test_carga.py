import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import asyncpg

from pipeline.carga import carregar, publicar_silver
from pipeline.validacao import validar

DADOS = Path("dados")
PROCESSOS = (DADOS / "processos.csv").read_bytes()
EVENTOS = (DADOS / "eventos_auditoria.csv").read_bytes()


class Validacao(unittest.TestCase):
    def test_amostra(self):
        processos, eventos, duplicados, ignorados = validar(PROCESSOS, EVENTOS)
        self.assertEqual((len(processos), len(eventos), duplicados, ignorados), (10, 26, 1, 8))
        ids = [e[0] for e in eventos]
        self.assertEqual(ids.count(116), 1)
        self.assertNotIn(129, ids)
        local = eventos[ids.index(117)][3].astimezone(ZoneInfo("America/Campo_Grande"))
        self.assertEqual(local.isoformat(), "2026-11-30T22:00:00-04:00")

    def test_processos_invalidos(self):
        for dados in [b"id,tema\n", b"codigo,tema\nP01,LGPD", b"id,tema\n,LGPD",
                      b"id,tema\nP01,INVALIDO", PROCESSOS + b"P01,LGPD\n"]:
            with self.subTest(dados=dados), self.assertRaises(ValueError):
                validar(dados, EVENTOS)

    def test_eventos_invalidos(self):
        for antes, depois in [
            (b"setor_id", b"setor"), (b"101,", b"x,"), (b"101,", b"102,"),
            (b"P01,A", b"P99,A"), (b"P01,A", b"P01,"), (b"P01,A", b"P01,X"),
            (b"2026-11", b"2026-13"), (b"-04:00", b""), (b"SUCESSO", b""),
        ]:
            with self.subTest(depois=depois), self.assertRaises(ValueError):
                validar(PROCESSOS, EVENTOS.replace(antes, depois, 1))

    def test_resultado_e_ids_distintos(self):
        dados = EVENTOS.replace(b"SUCESSO", b"NEGADO", 1)
        dados += b"135,P01,A,2026-11-16T10:00:00-04:00,DISTRIBUIR_PROCESSO,SUCESSO\n"
        _, eventos, _, ignorados = validar(PROCESSOS, dados)
        ids = {e[0] for e in eventos}
        self.assertNotIn(101, ids)
        self.assertTrue({103, 135} <= ids)
        self.assertEqual(ignorados, 9)


class Persistencia(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(self.db.close)
        transacao = self.db.transaction()
        await transacao.start()

        async def reverter():
            await transacao.rollback()

        self.addAsyncCleanup(reverter)
        await carregar(self.db, DADOS)

    async def estado(self):
        return [await self.db.fetch(f"SELECT t.* FROM {tabela} t ORDER BY t") for tabela in (
            "bronze.arquivos", "bronze.fotografias", "silver.processos", "silver.eventos_auditoria",
            "gold.produtividade_setor_mensal", "gold.concluidos_tema_mensal"
        )]

    async def test_reexecucao_e_correcao(self):
        antes = await self.estado()
        await carregar(self.db, DADOS)
        self.assertEqual(antes, await self.estado())
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "eventos_auditoria.csv").write_bytes(EVENTOS)
            arquivo = raiz / "processos.csv"
            arquivo.write_bytes(PROCESSOS.replace(b"LICITACOES", b"LGPD"))
            await carregar(self.db, raiz)
            corrigido = await self.estado()
            self.assertEqual(corrigido[3:5], antes[3:5])
            self.assertEqual([r["tema"] for r in corrigido[5] if r["setor_id"] == "B"],
                             ["CONVENIOS", "LGPD"])
            self.assertNotEqual(corrigido[2][0]["fotografia_id"], antes[2][0]["fotografia_id"])
            self.assertEqual(
                sum(a["conteudo"] == EVENTOS for a in corrigido[0]), 1
            )
            self.assertEqual(corrigido[2][0]["tema"], "LGPD")
            arquivo.write_bytes(PROCESSOS.replace(b"LICITACOES", b"INVALIDO"))
            with self.assertRaisesRegex(ValueError, "tema"):
                await carregar(self.db, raiz)
            self.assertEqual((await self.estado())[2:], corrigido[2:])

    async def test_falha_durante_publicacao(self):
        antes = await self.estado()
        fotografia = antes[2][0]["fotografia_id"]
        _, eventos, _, _ = validar(PROCESSOS, EVENTOS)
        with self.assertRaises(asyncpg.ForeignKeyViolationError):
            async with self.db.transaction():
                await publicar_silver(self.db, fotografia, {}, eventos)
        self.assertEqual(await self.estado(), antes)

    async def test_gold_etapa_1(self):
        # Referência manual de dados/resultados-esperados.md.
        resumo, temas = (await self.estado())[4:]
        self.assertEqual([(r[0].isoformat(), *r[1:]) for r in resumo], [
            ("2026-11-01", "A", 5, 4, 2, 1),
            ("2026-11-01", "B", 1, 0, 0, 0),
            ("2026-12-01", "A", 4, 3, 3, 1),
            ("2026-12-01", "B", 0, 0, 2, 0),
        ])
        self.assertEqual([(r[0].isoformat(), *r[1:]) for r in temas], [
            ("2026-11-01", "A", "CONVENIOS", 1),
            ("2026-11-01", "A", "SERVIDORES", 1),
            ("2026-12-01", "A", "LGPD", 1),
            ("2026-12-01", "A", "SERVIDORES", 2),
            ("2026-12-01", "B", "CONVENIOS", 1),
            ("2026-12-01", "B", "LICITACOES", 1),
        ])

    async def test_mesma_acao_com_ids_distintos(self):
        antes = await self.estado()
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "processos.csv").write_bytes(PROCESSOS)
            (raiz / "eventos_auditoria.csv").write_bytes(
                EVENTOS + b"135,P01,A,2026-11-16T11:00:00-04:00,DISTRIBUIR_PROCESSO,SUCESSO\n"
            )
            await carregar(self.db, raiz)
        depois = await self.estado()
        self.assertEqual(len(depois[3]), len(antes[3]) + 1)
        self.assertEqual(depois[4:], antes[4:])

    async def test_falha_na_segunda_tabela_gold(self):
        antes = await self.estado()
        # Restrição temporária da transação de teste para provocar falha no segundo INSERT.
        await self.db.execute("""
            ALTER TABLE gold.concluidos_tema_mensal
            ADD CONSTRAINT teste_falha CHECK (tema <> 'OUTROS')
        """)
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "processos.csv").write_bytes(PROCESSOS.replace(b"LICITACOES", b"OUTROS"))
            (raiz / "eventos_auditoria.csv").write_bytes(EVENTOS.replace(b"101,P01,A", b"101,P01,B"))
            with self.assertRaises(asyncpg.CheckViolationError):
                await carregar(self.db, raiz)
        self.assertEqual((await self.estado())[2:], antes[2:])

    async def test_corte_preserva_origem_sem_antecipar_conclusao(self):
        linhas = await self.db.fetch("""
            SELECT corte, origem, conclusao IS NULL AS pendente
            FROM gold.acompanhamento_mensal WHERE processo_id='P01' ORDER BY corte
        """)
        self.assertEqual([(str(r[0]), r[1], r[2]) for r in linhas], [
            ("2026-11-30", "A", True), ("2026-12-16", "A", False)
        ])

    async def test_demo_temporal(self):
        await carregar(self.db, DADOS / "demo")
        linhas = await self.db.fetch("""
            SELECT corte, origem, count(*) FILTER (WHERE conclusao IS NULL) AS pendentes,
                   count(*) FILTER (WHERE conclusao IS NOT NULL) AS concluidos,
                   count(*) FILTER (WHERE conclusao IS NULL AND corte-cadastro > 30
                                    AND distribuicao IS NULL) AS revisar,
                   count(*) FILTER (WHERE cadastro >= date_trunc('month', corte::timestamp)) AS novos
            FROM gold.acompanhamento_mensal GROUP BY corte, origem ORDER BY corte, origem
        """)
        self.assertEqual(len(linhas), 36)
        anterior = {}
        for corte, origem, pendentes, concluidos, revisar, novos in linhas:
            self.assertEqual(pendentes, anterior.get(origem, 0) + novos - concluidos)
            anterior[origem] = pendentes
        self.assertEqual([tuple(r[1:]) for r in linhas[-3:]], [
            ("A", 56, 17, 16, 25), ("B", 18, 17, 0, 18), ("C", 15, 18, 0, 13)
        ])
        # D0561 só recebe distribuição em novembro.
        self.assertTrue(await self.db.fetchval("""
            SELECT distribuicao IS NULL FROM gold.acompanhamento_mensal
            WHERE processo_id='D0561' AND corte='2026-10-31'
        """))
