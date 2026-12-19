CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.processos (
    id text PRIMARY KEY,
    tema text NOT NULL,
    fotografia_id bigint NOT NULL REFERENCES bronze.fotografias
);

CREATE TABLE IF NOT EXISTS silver.eventos_auditoria (
    id bigint PRIMARY KEY,
    processo_consultivo_id text NOT NULL REFERENCES silver.processos,
    setor_id text NOT NULL,
    ocorrido_em timestamptz NOT NULL,
    acao text NOT NULL,
    resultado text NOT NULL CHECK (resultado = 'SUCESSO')
);

CREATE OR REPLACE VIEW silver.atos_mensais AS
SELECT date_trunc('month', ocorrido_em AT TIME ZONE 'America/Campo_Grande')::date AS mes,
       setor_id, processo_consultivo_id, acao
FROM silver.eventos_auditoria;

CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS gold.produtividade_setor_mensal (
    mes date NOT NULL,
    setor_id text NOT NULL,
    cadastrados bigint NOT NULL,
    distribuidos bigint NOT NULL,
    concluidos bigint NOT NULL,
    com_conflito bigint NOT NULL,
    PRIMARY KEY (mes, setor_id)
);

CREATE TABLE IF NOT EXISTS gold.concluidos_tema_mensal (
    mes date NOT NULL,
    setor_id text NOT NULL,
    tema text NOT NULL,
    concluidos bigint NOT NULL,
    PRIMARY KEY (mes, setor_id, tema)
);

-- Um processo por mês, do cadastro até o mês da conclusão inclusive.
CREATE TABLE IF NOT EXISTS gold.acompanhamento_mensal (
    corte date NOT NULL,
    processo_id text NOT NULL,
    origem text NOT NULL,
    tema text NOT NULL,
    cadastro date NOT NULL,
    distribuicao date,
    conclusao date,
    PRIMARY KEY (corte, processo_id),
    CHECK (cadastro <= corte AND distribuicao BETWEEN cadastro AND corte
           AND conclusao BETWEEN cadastro AND corte),
    CHECK (distribuicao <= conclusao)
);
