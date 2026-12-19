import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import asyncpg
from prefect.states import Failed

from pipeline.carga import corte_configurado, ingerir, ler_arquivos_v2
from pipeline.orquestracao import arquivo_indisponivel, ler_csv, publicacao, validacao


class Orquestracao(unittest.TestCase):
    def test_politica_de_repeticao(self):
        self.assertEqual(ler_csv.retries, 2)
        self.assertEqual(ler_csv.retry_delay_seconds, 15)
        self.assertIs(ler_csv.retry_condition_fn, arquivo_indisponivel)
        for erro in (FileNotFoundError(), PermissionError(), ValueError()):
            self.assertEqual(arquivo_indisponivel(None, None, Failed(data=erro)),
                             isinstance(erro, FileNotFoundError))
        self.assertEqual(validacao.retries, 0)
        self.assertEqual(publicacao.retries, 0)

    def test_terceira_fonte_obrigatoria(self):
        referencia = Path("dados/referencia")
        with TemporaryDirectory() as pasta:
            destino = Path(pasta)
            for nome in ("processos.csv", "eventos_auditoria.csv"):
                (destino / nome).write_bytes((referencia / nome).read_bytes())
            with self.assertRaises(FileNotFoundError):
                ler_csv.fn(destino)
            nome = "eventos_processo.csv"
            (destino / nome).write_bytes((referencia / nome).read_bytes())
            self.assertEqual(ler_csv.fn(destino), ler_arquivos_v2(referencia))

    @patch.dict(os.environ, CORTE_DADOS="2026-12-21T12:00:00")
    def test_corte_sem_fuso(self):
        with self.assertRaisesRegex(ValueError, "fuso"):
            corte_configurado()


class Publicacao(unittest.IsolatedAsyncioTestCase):
    async def test_exclusao_mutua_e_resumo(self):
        db = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(db.close)
        outra = await asyncpg.connect(os.environ["DATABASE_URL"])
        self.addAsyncCleanup(outra.close)
        tx = db.transaction()
        await tx.start()

        async def reverter():
            await tx.rollback()

        self.addAsyncCleanup(reverter)
        corte = corte_configurado()
        fontes = ler_arquivos_v2(Path("dados/referencia"))
        foto, arquivos = await ingerir(db, fontes, corte=corte)
        with self.assertRaisesRegex(RuntimeError, "em andamento"):
            await ingerir(outra, fontes, corte=corte)
        dados = validacao.fn(*arquivos, corte=corte)
        totais = await publicacao.fn(db, foto, dados, incluir_gold=True)
        self.assertEqual(totais, dict(posicoes=16, meses=2, atos=25, movimentos=56,
                                      passagens=55, afericoes_excluidas=2,
                                      excluidos_calculo_setorial=2))
