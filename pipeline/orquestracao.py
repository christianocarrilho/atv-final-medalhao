import os
from pathlib import Path

import asyncpg
from prefect import flow, task
from prefect.cache_policies import NO_CACHE

from pipeline.carga import ingerir, ler_arquivos, publicar, resumir
from pipeline.validacao import validar


def arquivo_indisponivel(task, task_run, state):
    return isinstance(state.result(raise_on_failure=False), FileNotFoundError)


ler_csv = task(
    ler_arquivos, name="Ler arquivos CSV", cache_policy=NO_CACHE,
    retries=2, retry_delay_seconds=15, retry_condition_fn=arquivo_indisponivel,
)
bronze = task(ingerir, name="Registrar Bronze", cache_policy=NO_CACHE)
validacao = task(validar, name="Validar e deduplicar", cache_policy=NO_CACHE)
publicacao = task(publicar, name="Publicar Silver e Gold", cache_policy=NO_CACHE)
resumo = task(resumir, name="Resumir carga", cache_policy=NO_CACHE)


@flow(name="produtividade-setorial", log_prints=True, persist_result=False)
async def produtividade_setorial():
    arquivos = ler_csv(Path("dados"))
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        fotografia, (processos, eventos) = await bronze(db, arquivos)
        dados = validacao(processos, eventos)
        contagens = await publicacao(db, fotografia, dados)
        resumo(contagens)
    finally:
        await db.close()


if __name__ == "__main__":
    produtividade_setorial.serve(name="indicadores-mensais", interval=60, limit=1)
