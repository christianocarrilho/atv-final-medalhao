import argparse
from datetime import datetime
import asyncio
from hashlib import sha256
import os
from pathlib import Path

import asyncpg

from .estados import validar_v2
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


async def registrar_fotografia(db, processos, eventos, movimentos=None, *, corte=None):
    if (movimentos is None) != (corte is None):
        raise ValueError("A versão 2 exige movimentos e corte juntos")
    if corte is not None and corte.utcoffset() is None:
        raise ValueError("Informe o fuso do corte")
    versao = 1 if movimentos is None else 2
    async with db.transaction():
        p = await guardar_arquivo(db, processos)
        e = await guardar_arquivo(db, eventos)
        m = await guardar_arquivo(db, movimentos) if movimentos is not None else None
        lote = (versao, p, e, m, corte)
        await db.execute("""
            INSERT INTO bronze.fotografias
                (versao, processos_sha256, eventos_sha256, movimentos_sha256, corte)
            VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING
        """, *lote)
        return await db.fetchval("""
            SELECT id FROM bronze.fotografias
            WHERE versao = $1 AND processos_sha256 = $2 AND eventos_sha256 = $3
              AND movimentos_sha256 IS NOT DISTINCT FROM $4
              AND corte IS NOT DISTINCT FROM $5
        """, *lote)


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


def ler_arquivos_v2(pasta):
    return (*ler_arquivos(pasta), (pasta / "eventos_processo.csv").read_bytes())


def ler_arquivos(pasta):
    return (pasta / "processos.csv").read_bytes(), (pasta / "eventos_auditoria.csv").read_bytes()


async def ingerir(db, arquivos, *, corte=None):
    # O bloqueio dura até o fechamento da conexão exclusiva desta execução.
    if not await db.fetchval("SELECT pg_try_advisory_lock(hashtext('carga_tramitacao'))"):
        raise RuntimeError("Já existe uma carga em andamento")
    await db.execute(SCHEMA_SQL.with_name("bronze.sql").read_text(encoding="utf-8"))
    if corte is None:
        await db.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
    fotografia = await registrar_fotografia(db, *arquivos, corte=corte)
    print(f"Bronze | fotografia {fotografia}", flush=True)
    arquivos = await db.fetchrow("""
        SELECT p.conteudo, e.conteudo, m.conteudo FROM bronze.fotografias f
        JOIN bronze.arquivos p ON p.sha256 = f.processos_sha256
        JOIN bronze.arquivos e ON e.sha256 = f.eventos_sha256
        LEFT JOIN bronze.arquivos m ON m.sha256 = f.movimentos_sha256
        WHERE f.id = $1
    """, fotografia)
    return fotografia, tuple(valor for valor in arquivos if valor is not None)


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


async def publicar_estados(db, fotografia, dados, *, incluir_gold=False):
    processos, auditoria, movimentos, copias, ignorados = dados
    resumo = None
    async with db.transaction():
        for nome in ("silver.sql", "prazos.sql"):
            await db.execute(SCHEMA_SQL.with_name(nome).read_text(encoding="utf-8"))
        await db.execute("""
            DELETE FROM silver.movimentos;
            DELETE FROM silver.auditoria_v2;
            DELETE FROM silver.processos_v2;
        """)
        await db.copy_records_to_table("processos_v2", schema_name="silver",
                                       records=[(*p, fotografia) for p in processos])
        await db.copy_records_to_table("auditoria_v2", schema_name="silver", records=auditoria)
        await db.copy_records_to_table("movimentos", schema_name="silver", records=movimentos)
        if incluir_gold:
            await db.execute(SCHEMA_SQL.with_name("gold_v2.sql").read_text(encoding="utf-8"))
            await db.execute(GOLD_SQL.with_name("gold_v2.sql").read_text(encoding="utf-8"))
            resumo = dict(await db.fetchrow("""
                SELECT count(*) AS posicoes, count(DISTINCT mes) AS meses,
                       (SELECT count(*) FROM gold.atos) AS atos,
                       (SELECT count(*) FROM gold.trajetoria) AS movimentos,
                       (SELECT count(*) FROM gold.passagens) AS passagens,
                       (SELECT count(*) FROM gold.afericoes WHERE resultado IS NULL) AS afericoes_excluidas,
                       count(*) FILTER (WHERE motivo_exclusao_setorial IS NOT NULL
                           AND mes=(SELECT max(mes) FROM gold.processos_mensais)) AS excluidos_calculo_setorial
                FROM gold.processos_mensais
            """))
    print(f"Silver | processos={len(processos)} | auditoria={len(auditoria)}"
          f" | movimentos={len(movimentos)} | cópias={copias} | ignorados={ignorados}")
    return resumo


def corte_configurado():
    corte = datetime.fromisoformat(os.environ["CORTE_DADOS"])
    if corte.utcoffset() is None:
        raise ValueError("CORTE_DADOS exige um instante com fuso horário")
    return corte


async def main():
    parser = argparse.ArgumentParser()
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--legado", type=Path, metavar="PASTA")
    modo.add_argument("--bronze-v2", type=Path, metavar="PASTA")
    modo.add_argument("--silver-v2", type=Path, metavar="PASTA")
    modo.add_argument("--gold-v2", type=Path, metavar="PASTA")
    parser.add_argument("--corte", type=datetime.fromisoformat)
    args = parser.parse_args()
    pasta = args.bronze_v2 or args.silver_v2 or args.gold_v2
    if not pasta and not args.legado and args.corte is None:
        pasta = args.gold_v2 = Path(os.environ["PASTA_DADOS"])
        args.corte = corte_configurado()
    if bool(pasta) != bool(args.corte):
        parser.error("Informe a pasta v2 e --corte INSTANTE juntos")
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        if pasta:
            fotografia, arquivos = await ingerir(db, ler_arquivos_v2(pasta), corte=args.corte)
            if args.silver_v2 or args.gold_v2:
                dados = validar_v2(*arquivos, corte=args.corte)
                resumo = await publicar_estados(db, fotografia, dados, incluir_gold=bool(args.gold_v2))
                if resumo:
                    print("Gold |", resumo)
            return
        await carregar(db, args.legado)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
