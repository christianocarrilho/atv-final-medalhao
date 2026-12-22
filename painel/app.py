from datetime import date
import os
from pathlib import Path

import asyncpg
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(docs_url=None, redoc_url=None)


def pagina(nome):
    return FileResponse(
        Path(__file__).with_name(nome),
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/")
async def painel():
    return pagina("index.html")


@app.get("/painel.css")
async def estilos():
    return pagina("painel.css")


@app.get("/painel.js")
async def script():
    return pagina("painel.js")


@app.get("/indicadores")
async def indicadores(mes: date | None = None):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        async with db.transaction(isolation="repeatable_read", readonly=True):
            async def consultar(sql, *args):
                return [dict(r) for r in await db.fetch(sql, *args)]

            meses = await consultar("""
                SELECT DISTINCT mes, corte, parcial, fotografia_id
                FROM gold.processos_mensais ORDER BY mes DESC
            """)
            if not meses:
                return JSONResponse({"aguardando": True}, status_code=202)
            if mes not in {m["mes"] for m in meses}:
                mes = meses[0]["mes"]
            return {
                "meses": meses, "mes": mes,
                "processos": await consultar("""
                    SELECT p.*, cadastro_em >= inicio AS novo,
                           entrada >= inicio AND estado='CONCLUIDO' AS concluido,
                           entrada >= inicio AND estado='DEVOLVIDO' AS devolvido,
                           revisao_em >= inicio AS entrou_revisao
                    FROM gold.processos_mensais p
                    CROSS JOIN LATERAL (SELECT mes::timestamp AT TIME ZONE 'America/Campo_Grande' AS inicio) d
                    WHERE mes=$1 ORDER BY processo_id
                """, mes),
                "saldos": await consultar("SELECT * FROM gold.saldos WHERE mes <= $1 ORDER BY mes, origem", mes),
                "fluxo": await consultar("SELECT * FROM gold.fluxo WHERE mes <= $1 ORDER BY mes, estado", mes),
                "passagens": await consultar("SELECT * FROM gold.passagens WHERE mes=$1", mes),
                "permanencia": await consultar("SELECT * FROM gold.permanencia WHERE mes=$1", mes),
                "taxas": await consultar("SELECT * FROM gold.taxas WHERE mes=$1", mes),
                "afericoes": await consultar("SELECT * FROM gold.afericoes WHERE mes=$1", mes),
                "revisoes": await consultar("SELECT * FROM gold.revisoes WHERE mes=$1 ORDER BY modalidade", mes),
            }
    except (asyncpg.InvalidSchemaNameError, asyncpg.UndefinedTableError):
        return JSONResponse({"aguardando": True}, status_code=202)
    finally:
        await db.close()


@app.get("/trajetoria")
async def trajetoria(processo: str, mes: date, foto: int):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        linhas = await db.fetch("""
            SELECT t.* FROM gold.trajetoria t
            JOIN gold.processos_mensais p USING (processo_id)
            WHERE p.mes=$1 AND p.processo_id=$2 AND p.fotografia_id=$3 AND t.instante <= p.corte
            ORDER BY t.sequencia
        """, mes, processo, foto)
        return [dict(r) for r in linhas]
    finally:
        await db.close()
