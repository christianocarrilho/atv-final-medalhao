import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import asyncpg

from pipeline.carga import ingerir, ler_arquivos_v2, publicar_estados
from pipeline.estados import validar_v2

CORTE = datetime.fromisoformat("2026-12-21T12:00:00-04:00")
FONTES = ler_arquivos_v2(Path("dados/referencia"))


class ValidacaoEstados(unittest.TestCase):
    def test_rejeitar_inconsistencias(self):
        for indice, antes, depois in [
            (2, b"103,P01,3", b"103,P01,4"),
            (2, b"103,P01,3", b"103,P01,2"),
            (2, b"ACEITO,EM_ELABORACAO", b"ACEITO,EM_REVISAO"),
            (2, b"EM_ELABORACAO,A,A", b"EM_ELABORACAO,A,B"),
            (2, b"ATO_FINAL,1", b"ATO_FINAL,0"),
            (2, b"18T10:15:00", b"16T10:15:00"),
            (2, b"305,P03,5", b"305,P03,7"),
            (1, b"10509,P05,G", b"10509,P05,B"),
            (1, b"10103,P01,A", b"10103,P01,B"),
            (0, b"2026-12-07,10:15", b"2026-12-07,11:15"),
        ]:
            with self.subTest(antes=antes, depois=depois):
                arquivos = list(FONTES)
                self.assertIn(antes, arquivos[indice])
                arquivos[indice] = arquivos[indice].replace(antes, depois, 1)
                with self.assertRaises(ValueError):
                    validar_v2(*arquivos, CORTE)

    def test_ordem_e_terminal(self):
        p, a, m = FONTES
        cabecalho, *linhas = m.splitlines()
        inverso = b"\n".join([cabecalho, *reversed(linhas)])
        self.assertEqual(validar_v2(p, a, inverso, CORTE), validar_v2(*FONTES, CORTE))
        extra = b"703,P07,3,2026-12-21T10:00:00-04:00,DEVOLVIDO,ACEITO,B,B,ACEITAR,0\n"
        with self.assertRaisesRegex(ValueError, "transição"):
            validar_v2(p, a, m + extra, CORTE)


class Estados(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(self.db.close)
        tx = self.db.transaction()
        await tx.start()

        async def reverter():
            await tx.rollback()

        self.addAsyncCleanup(reverter)
        self.foto, arquivos = await ingerir(self.db, FONTES, corte=CORTE)
        self.dados = validar_v2(*arquivos, CORTE)
        await publicar_estados(self.db, self.foto, self.dados)

    async def posicao(self, corte):
        linhas = await self.db.fetch("""
            SELECT processo_id, origem, setor, estado, extract(epoch FROM permanencia)::int
            FROM silver.posicao($1) ORDER BY processo_id
        """, corte)
        return [tuple(l) for l in linhas]

    async def test_gabarito(self):
        self.assertEqual(self.dados[3:], (2, 2))
        contagens = await self.db.fetchrow("""
            SELECT (SELECT count(*) FROM silver.processos_v2),
                   (SELECT count(*) FROM silver.auditoria_v2),
                   (SELECT count(*) FROM silver.movimentos),
                   (SELECT count(*) FROM silver.intervalos)
        """)
        self.assertEqual(tuple(contagens), (14, 25, 56, 55))
        gabinete = "ENCAMINHADO_AO_GABINETE"
        self.assertEqual(await self.posicao(CORTE), [
            ("P01", "A", "A", "EM_ELABORACAO", 287*3600 + 45*60),
            ("P02", "A", "G", gabinete, 330*3600),
            ("P03", "A", "G", gabinete, 36*3600 + 1),
            ("P04", "A", "G", gabinete, 36*3600),
            ("P05", "B", "G", "CONCLUIDO", None),
            ("P06", "B", "G", gabinete, 96*3600),
            ("P07", "B", "B", "DEVOLVIDO", None),
            ("P08", "B", "B", "ACEITO", 2*3600),
            ("P09", "C", "C", "RECEBIDO", 76*3600),
            ("P10", "C", "C", "EM_REVISAO", 72*3600),
            ("P11", "C", "G", gabinete, 2*3600),
            ("P12", "C", "C", "RECEBIDO", 3600),
            ("P13", "C", "C", "EM_ELABORACAO", 484*3600),
            ("P14", "B", "G", gabinete, 0),
        ])
        duracoes = await self.db.fetch("""
            SELECT extract(epoch FROM saida-entrada)::int FROM silver.intervalos
            WHERE estado='EM_REVISAO' AND saida IS NOT NULL ORDER BY 1
        """)
        self.assertEqual([r[0] for r in duracoes],
                         [3600, 14400, 79200, 172800, 222299, 222300, 432000])

    async def test_cortes(self):
        novembro = datetime.fromisoformat("2026-11-30T23:59:59-04:00")
        self.assertEqual([r[:4] for r in await self.posicao(novembro)], [
            ("P05", "B", "B", "EM_ELABORACAO"), ("P13", "C", "C", "ACEITO")])
        envio = CORTE.replace(day=15, hour=9)
        for corte, esperado in [(envio - timedelta(seconds=1), ("B", "EM_REVISAO")),
                                (envio, ("G", "ENCAMINHADO_AO_GABINETE"))]:
            self.assertEqual([r[2:4] for r in await self.posicao(corte) if r[0]=="P05"], [esperado])
        reenvio = CORTE.replace(day=18, hour=10, minute=15)
        linha = await self.db.fetchrow("""
            SELECT permanencia, ultima_movimentacao FROM silver.posicao($1) WHERE processo_id='P03'
        """, reenvio)
        self.assertEqual(tuple(linha), (timedelta(days=1), reenvio))

    async def test_empate_resolvido_por_sequencia(self):
        p, a, m = FONTES
        m = m.replace(b"102,P01,2,2026-12-09T12:00:00", b"102,P01,2,2026-12-09T12:15:00")
        self.assertNotEqual(m, FONTES[2])
        foto, arquivos = await ingerir(self.db, (p, a, m), corte=CORTE)
        await publicar_estados(self.db, foto, validar_v2(*arquivos, CORTE))
        linhas = await self.posicao(CORTE.replace(day=9, minute=15))
        self.assertEqual([r for r in linhas if r[0] == "P01"],
                         [("P01", "A", "A", "EM_ELABORACAO", 0)])

    async def test_rollback(self):
        antes = await self.posicao(CORTE)
        p, a, m, c, i = self.dados
        with self.assertRaises(asyncpg.UniqueViolationError):
            await publicar_estados(self.db, self.foto, (p, a, m + m[:1], c, i))
        self.assertEqual(await self.posicao(CORTE), antes)
