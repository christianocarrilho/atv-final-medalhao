import os
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

import asyncpg

from pipeline.carga import ingerir, ler_arquivos_v2, publicar_estados
from pipeline.estados import validar_v2


def local(data):
    return datetime.fromisoformat(f"2026-{data}-04:00")


CORTE = local("12-21T12:00:00")
FONTES = ler_arquivos_v2(Path("dados/referencia"))


class Prazos(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(self.db.close)
        tx = self.db.transaction()
        await tx.start()

        async def reverter():
            await tx.rollback()

        self.addAsyncCleanup(reverter)
        await self.carregar(FONTES)
        self.p = await self.consultar(CORTE)

    async def carregar(self, fontes):
        foto, arquivos = await ingerir(self.db, fontes, corte=CORTE)
        await publicar_estados(self.db, foto, validar_v2(*arquivos, CORTE))

    async def consultar(self, corte):
        linhas = await self.db.fetch("SELECT * FROM silver.prazos($1)", corte)
        processos = {r["processo_id"]: r for r in linhas}
        self.assertEqual(len(processos), len(linhas))
        return processos

    async def test_situacao_individual(self):
        self.assertEqual(len(self.p), 14)
        for codigo, situacao in {
            "P01": "NO_PRAZO", "P07": "NAO_APLICAVEL", "P08": "URGENTE_A_VENCER",
            "P09": "NO_PRAZO", "P10": "CRITICO_A_VENCER", "P12": "VENCIDO",
            "P13": "NAO_AVALIAVEL",
        }.items():
            self.assertEqual(self.p[codigo]["situacao_setorial"], situacao)
        self.assertEqual({k for k, r in self.p.items() if r["situacao_setorial"] == "ENCERRADO"},
                         {"P02", "P03", "P04", "P05", "P06", "P11", "P14"})
        self.assertEqual(self.p["P09"]["situacao_triagem"], "VENCIDO")
        self.assertEqual(self.p["P07"]["situacao_distribuicao"], "NAO_APLICAVEL")
        self.assertEqual(self.p["P13"]["motivo_exclusao_setorial"], "PRAZO_NAO_SIMPLES")
        self.assertIsNone(self.p["P13"]["distribuido_vencido"])
        self.assertEqual(self.p["P12"]["saldo_setorial"], timedelta(minutes=-90))
        self.assertEqual(self.p["P08"]["saldo_setorial"], timedelta(hours=3))
        self.assertEqual(self.p["P08"]["vence_distribuicao"], local("12-23T09:00:00"))

    async def test_denominadores_de_dezembro(self):
        def contar(ato, indicador, modalidade=None):
            valores = [r[indicador] for r in self.p.values()
                       if r[ato] and r[ato] >= local("12-01T00:00:00")
                       and (not modalidade or r["modalidade"] == modalidade)]
            return valores.count(True), len(valores) - valores.count(None)

        self.assertEqual(contar("triagem_em", "triagem_pontual"), (9, 10))
        self.assertEqual(contar("distribuicao_em", "distribuicao_pontual"), (7, 8))
        self.assertEqual(contar("distribuicao_em", "distribuido_vencido"), (1, 8))
        self.assertEqual(contar("ato_final_em", "ato_final_pontual"), (3, 7))
        self.assertEqual(contar("ato_final_em", "ato_final_pontual", "REGULAR"), (2, 5))
        self.assertEqual(contar("ato_final_em", "ato_final_pontual", "URGENTE"), (1, 2))
        self.assertIsNone(self.p["P06"]["distribuicao_pontual"])
        self.assertIsNone(self.p["P06"]["consumo_percentual"])
        self.assertIs(self.p["P06"]["distribuido_vencido"], False)

    async def test_relogios_independentes(self):
        a, b = self.p["P01"], self.p["P02"]
        self.assertEqual(a["vence_triagem"], local("12-09T23:59:59"))
        self.assertEqual(a["vence_distribuicao"], local("12-09T10:15:00"))
        self.assertTrue(a["triagem_pontual"])
        self.assertEqual(a["saldo_distribuicao"], timedelta(hours=-2))
        self.assertEqual(b["vence_setorial"], local("12-07T15:35:00"))
        self.assertTrue(b["distribuicao_pontual"])
        self.assertTrue(b["distribuido_vencido"])
        self.assertEqual(b["consumo_percentual"], Decimal("107.8125"))
        self.assertEqual(self.p["P14"]["saldo_setorial"], timedelta(0))
        self.assertEqual(round(self.p["P14"]["consumo_percentual"], 2), Decimal("16.67"))

    async def test_atraso_e_revisao(self):
        self.assertEqual({k: r["estado_no_vencimento"] for k, r in self.p.items()
                          if r["estado_no_vencimento"]}, {
            "P02": "ACEITO", "P04": "EM_REVISAO", "P06": "EM_REVISAO",
            "P11": "EM_ELABORACAO", "P12": "SEM_HISTORICO",
        })
        self.assertEqual(self.p["P06"]["saldo_na_revisao"], timedelta(hours=36, seconds=-1))
        self.assertEqual(self.p["P11"]["saldo_na_revisao"], timedelta(hours=-12, seconds=-1))
        for modalidade, esperado in [("REGULAR", 222299), ("URGENTE", 4650)]:
            saldos = [r["saldo_na_revisao"].total_seconds() for r in self.p.values()
                      if r["modalidade"] == modalidade and r["saldo_na_revisao"] is not None]
            self.assertEqual(median(saldos), esperado)

    async def test_cortes_sem_antecipar_atos(self):
        novembro = await self.consultar(local("11-30T23:59:59"))
        self.assertEqual(set(novembro), {"P05", "P13"})
        self.assertIsNone(novembro["P13"]["distribuicao_em"])
        self.assertIsNone(novembro["P05"]["saldo_na_revisao"])
        envio = await self.consultar(local("12-15T09:00:00"))
        self.assertEqual(envio["P05"]["saldo_setorial"], self.p["P05"]["saldo_setorial"])
        self.assertTrue(envio["P05"]["ato_final_pontual"])
        for instante, situacao in [("12-16T23:59:59", "NO_PRAZO"),
                                   ("12-17T00:00:00", "CRITICO_A_VENCER")]:
            self.assertEqual((await self.consultar(local(instante)))["P10"]["situacao_setorial"], situacao)
        limite = local("12-07T15:35:00")
        antes = (await self.consultar(limite))["P02"]
        depois = (await self.consultar(limite + timedelta(seconds=1)))["P02"]
        self.assertIsNone(antes["estado_no_vencimento"])
        self.assertIsNone(antes["distribuicao_pontual"])
        self.assertEqual(depois["situacao_setorial"], "VENCIDO")
        self.assertEqual(depois["estado_no_vencimento"], "ACEITO")

    async def test_limites_civis(self):
        self.assertEqual(self.p["P03"]["saldo_setorial"], timedelta(0))
        self.assertEqual(self.p["P04"]["saldo_setorial"], timedelta(seconds=-1))
        # P05 e P06 vencem na mesma data, com durações de 30 e 15 dias.
        for data, pontual in [("16T23:59:59", True), ("17T00:00:00", False)]:
            p, a, m = FONTES
            a = b"\n".join(l for l in a.splitlines() if not l.startswith(b"10509,"))
            m = b"\n".join(l for l in m.splitlines() if not l.startswith(
                (b"506,", b"507,", b"508,", b"509,")))
            for anterior in ("505,P05,5,2026-12-15T09:00:00", "605,P06,5,2026-12-17T12:00:00"):
                m = m.replace(anterior.encode(), (anterior.rsplit("-", 1)[0] + "-" + data).encode())
            await self.carregar((p, a, m))
            registros = await self.consultar(CORTE)
            for codigo in ("P05", "P06"):
                self.assertEqual(registros[codigo]["vence_setorial"], local("12-16T23:59:59"))
                self.assertIs(registros[codigo]["ato_final_pontual"], pontual)

    async def test_urgente_sem_hora(self):
        p, a, m = FONTES
        p = p.replace(b"P08,LGPD,NORMAL,2026-12-21,09:00:00-04:00,1",
                      b"P08,LGPD,NORMAL,2026-12-21,,0")
        await self.carregar((p, a, m))
        r = (await self.consultar(CORTE))["P08"]
        self.assertEqual(r["vence_triagem"], local("12-23T23:59:59"))
        self.assertIsNone(r["vence_distribuicao"])
        self.assertIsNone(r["vence_setorial"])
        self.assertEqual(r["motivo_exclusao_setorial"], "HORA_DESCONHECIDA")
