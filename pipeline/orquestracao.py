import os
from pathlib import Path
from time import monotonic

import asyncpg
from prefect import flow, task
from prefect.cache_policies import NO_CACHE
from prefect.runtime import task_run

from pipeline.carga import corte_configurado, ingerir, ler_arquivos_v2, publicar_estados
from pipeline.estados import validar_v2


def arquivo_indisponivel(task, task_run, state):
    return isinstance(state.result(raise_on_failure=False), FileNotFoundError)


@task(name="Ler arquivos CSV", cache_policy=NO_CACHE, retries=2,
      retry_delay_seconds=15, retry_condition_fn=arquivo_indisponivel)
def ler_csv(pasta):
    print(f"Leitura | pasta={pasta} | tentativa={task_run.run_count}/3")
    arquivos = ler_arquivos_v2(pasta)
    # O contrato das três fontes usa uma linha física por registro.
    volumes = [len(a.splitlines()) - 1 for a in arquivos]
    print(f"Linhas lidas | processos={volumes[0]} | auditoria={volumes[1]} | movimentos={volumes[2]}")
    return arquivos


bronze = task(ingerir, name="Registrar Bronze", cache_policy=NO_CACHE)
validacao = task(validar_v2, name="Validar e deduplicar", cache_policy=NO_CACHE)
publicacao = task(publicar_estados, name="Publicar Silver e Gold", cache_policy=NO_CACHE)


@task(name="Resumir carga", cache_policy=NO_CACHE)
def resumo(fotografia, corte, totais):
    print(f"Gold | fotografia={fotografia} | corte={corte.isoformat()} | " +
          " | ".join(f"{nome}={valor}" for nome, valor in totais.items()))


@flow(name="produtividade-setorial", log_prints=True, persist_result=False)
async def produtividade_setorial():
    inicio = monotonic()
    try:
        corte = corte_configurado()
        print(f"Corte | {corte.isoformat()}")
        arquivos = ler_csv(Path(os.environ["PASTA_DADOS"]))
        db = await asyncpg.connect(os.environ["DATABASE_URL"])
        try:
            fotografia, fontes = await bronze(db, arquivos, corte=corte)
            dados = validacao(*fontes, corte=corte)
            totais = await publicacao(db, fotografia, dados, incluir_gold=True)
            resumo(fotografia, corte, totais)
        finally:
            await db.close()
    finally:
        print(f"Duração da carga | {monotonic() - inicio:.2f}s")


if __name__ == "__main__":
    produtividade_setorial.serve(name="indicadores-mensais", interval=60, limit=1)
