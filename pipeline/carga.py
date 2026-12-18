import asyncio
from hashlib import sha256
import os
from pathlib import Path

import asyncpg

from .validacao import validar

RAIZ = Path(__file__).resolve().parent.parent
SCHEMA_SQL = RAIZ / "infra" / "postgres" / "schema.sql"
GOLD_SQL = RAIZ / "pipeline" / "sql" / "gold.sql"


async def guardar_arquivo(db, conteudo):
    chave = sha256(conteudo).hexdigest()
    await db.execute(
        "INSERT INTO bronze.arquivos VALUES ($1, $2) ON CONFLICT DO NOTHING",
        chave, conteudo,
    )
    return chave


async def registrar_fotografia(db, processos, eventos):
    async with db.transaction():
        p = await guardar_arquivo(db, processos)
        e = await guardar_arquivo(db, eventos)
        await db.execute("""
            INSERT INTO bronze.fotografias (processos_sha256, eventos_sha256)
            VALUES ($1, $2) ON CONFLICT DO NOTHING
        """, p, e)
        return await db.fetchval("""
            SELECT id FROM bronze.fotografias
            WHERE processos_sha256 = $1 AND eventos_sha256 = $2
        """, p, e)


async def publicar_silver(db, fotografia, processos, eventos):
    await db.execute("DELETE FROM silver.eventos_auditoria; DELETE FROM silver.processos")
    await db.executemany(
        "INSERT INTO silver.processos (id, tema, fotografia_id) VALUES ($1, $2, $3)",
        [(codigo, tema, fotografia) for codigo, tema in processos.items()],
    )
    await db.executemany("""
        INSERT INTO silver.eventos_auditoria
            (id, processo_consultivo_id, setor_id, ocorrido_em, acao, resultado)
        VALUES ($1, $2, $3, $4, $5, $6)
    """, eventos)


def ler_arquivos(pasta):
    return (pasta / "processos.csv").read_bytes(), (pasta / "eventos_auditoria.csv").read_bytes()


async def ingerir(db, arquivos):
    # O bloqueio dura até o fechamento da conexão exclusiva desta execução.
    if not await db.fetchval("SELECT pg_try_advisory_lock(hashtext('carga_setorial'))"):
        raise RuntimeError("Já existe uma carga em andamento")
    await db.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
    fotografia = await registrar_fotografia(db, *arquivos)
    print(f"Bronze | fotografia {fotografia}", flush=True)
    arquivos = await db.fetchrow("""
        SELECT p.conteudo, e.conteudo FROM bronze.fotografias f
        JOIN bronze.arquivos p ON p.sha256 = f.processos_sha256
        JOIN bronze.arquivos e ON e.sha256 = f.eventos_sha256
        WHERE f.id = $1
    """, fotografia)
    return fotografia, tuple(arquivos)


async def publicar(db, fotografia, dados):
    processos, eventos, duplicados, ignorados = dados
    async with db.transaction():
        await publicar_silver(db, fotografia, processos, eventos)
        await db.execute(GOLD_SQL.read_text(encoding="utf-8"))
        resumos, temas = await db.fetchrow("""
            SELECT (SELECT count(*) FROM gold.produtividade_setor_mensal),
                   (SELECT count(*) FROM gold.concluidos_tema_mensal)
        """)
    return len(processos), len(eventos), duplicados, ignorados, resumos, temas


def resumir(contagens):
    processos, eventos, duplicados, ignorados, resumos, temas = contagens
    print(f"Silver | {processos} processos | {eventos+duplicados+ignorados} eventos lidos"
          f" | duplicados={duplicados} | ignorados={ignorados} | publicados={eventos}")
    print(f"Gold | {resumos} linhas por setor | {temas} linhas por tema")


async def carregar(db, pasta):
    fotografia, arquivos = await ingerir(db, ler_arquivos(pasta))
    resumir(await publicar(db, fotografia, validar(*arquivos)))


async def main():
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        await carregar(db, Path("dados"))
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
