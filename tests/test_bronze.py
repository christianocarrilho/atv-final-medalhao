import csv
import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import asyncpg

from dados.gerar_demo import CORTE, gerar
from pipeline.carga import ingerir, ler_arquivos_v2

DEMO = Path("dados/demo_v2")


class Gerador(unittest.TestCase):
    def test_reproduzir(self):
        with TemporaryDirectory() as pasta:
            destino = Path(pasta)
            gerar(destino)
            self.assertEqual(ler_arquivos_v2(destino), ler_arquivos_v2(DEMO))
            (destino / "eventos_processo.csv").unlink()
            with self.assertRaises(FileNotFoundError):
                ler_arquivos_v2(destino)

    def test_historico(self):
        processos, auditoria, movimentos = [
            list(csv.DictReader(arquivo.decode().splitlines())) for arquivo in ler_arquivos_v2(DEMO)
        ]
        self.assertEqual({p["recebimento_data"][:7] for p in processos},
                         {f"2026-{m:02}" for m in range(1, 13)})
        ultimos = {}
        marcos = []
        for e in movimentos:
            codigo = e["processo_consultivo_id"]
            instante = datetime.fromisoformat(e["instante"])
            seq, estado, setor, anterior = ultimos.get(codigo, (0, "", "", instante))
            self.assertEqual((int(e["sequencia"]), e["estado_anterior"], e["setor_origem_id"]),
                             (seq + 1, estado, setor))
            self.assertLessEqual(anterior, instante)
            self.assertLessEqual(instante, CORTE)
            ultimos[codigo] = int(e["sequencia"]), e["estado_novo"], e["setor_destino_id"], instante
            if e["ato"] in ("REGISTRAR_PROCESSO", "DISTRIBUIR_PROCESSO", "CONCLUIR_PROCESSO"):
                marcos.append((codigo, e["ato"], e["instante"], e["setor_destino_id"]))
        self.assertEqual(set(ultimos), {p["id"] for p in processos})
        self.assertCountEqual(marcos, [(a["processo_consultivo_id"], a["acao"],
                                        a["ocorrido_em"], a["setor_id"]) for a in auditoria])


class Bronze(unittest.IsolatedAsyncioTestCase):
    async def test_identidade(self):
        db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(db.close)
        tx = db.transaction()
        await tx.start()

        async def reverter():
            await tx.rollback()

        self.addAsyncCleanup(reverter)
        fontes = ler_arquivos_v2(DEMO)
        original, copia = await ingerir(db, fontes, corte=CORTE)
        self.assertEqual(copia, fontes)
        repetida, _ = await ingerir(db, fontes, corte=CORTE)
        self.assertEqual(original, repetida)
        alteradas = (*fontes[:2], fontes[2].replace(b"\n", b"\r\n"))
        outra, copia = await ingerir(db, alteradas, corte=CORTE)
        self.assertEqual(copia, alteradas)
        posterior, _ = await ingerir(db, fontes, corte=CORTE + timedelta(seconds=1))
        self.assertEqual(len({original, outra, posterior}), 3)
        with self.assertRaises(ValueError):
            await ingerir(db, fontes, corte=CORTE.replace(tzinfo=None))
