CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.arquivos (
    sha256 text PRIMARY KEY,
    conteudo bytea NOT NULL
);

CREATE TABLE IF NOT EXISTS bronze.fotografias (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    processos_sha256 text NOT NULL REFERENCES bronze.arquivos,
    eventos_sha256 text NOT NULL REFERENCES bronze.arquivos,
    recebida_em timestamptz NOT NULL DEFAULT now()
);

-- Fotografias anteriores conservam seu ID e não recebem um corte inventado.
ALTER TABLE bronze.fotografias
    ADD COLUMN IF NOT EXISTS versao smallint NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS movimentos_sha256 text REFERENCES bronze.arquivos,
    ADD COLUMN IF NOT EXISTS corte timestamptz,
    DROP CONSTRAINT IF EXISTS fotografias_processos_sha256_eventos_sha256_key;

CREATE UNIQUE INDEX IF NOT EXISTS fotografia_lote
    ON bronze.fotografias (versao, processos_sha256, eventos_sha256, movimentos_sha256, corte)
    NULLS NOT DISTINCT;
