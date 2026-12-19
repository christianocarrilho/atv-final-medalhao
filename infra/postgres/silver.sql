CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.processos_v2 (
    id text PRIMARY KEY,
    tema text NOT NULL,
    subtipo text NOT NULL,
    recebimento_data date NOT NULL,
    recebido_em timestamptz,
    modalidade text NOT NULL,
    servico text,
    duracao bigint NOT NULL,
    unidade text NOT NULL,
    prazo_simples boolean NOT NULL,
    fotografia_id bigint NOT NULL REFERENCES bronze.fotografias
);

CREATE TABLE IF NOT EXISTS silver.auditoria_v2 (
    id bigint PRIMARY KEY,
    processo_id text NOT NULL REFERENCES silver.processos_v2,
    setor_id text NOT NULL,
    ocorrido_em timestamptz NOT NULL,
    acao text NOT NULL,
    resultado text NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.movimentos (
    id bigint PRIMARY KEY,
    processo_id text NOT NULL REFERENCES silver.processos_v2,
    sequencia bigint NOT NULL,
    instante timestamptz NOT NULL,
    estado_anterior text,
    estado_novo text NOT NULL,
    setor_origem_id text,
    setor_destino_id text NOT NULL,
    ato text NOT NULL,
    ato_final boolean NOT NULL,
    UNIQUE (processo_id, sequencia)
);

-- O reenvio fica no histórico, mas não abre nem fecha uma permanência.
CREATE OR REPLACE VIEW silver.intervalos AS
SELECT processo_id, sequencia, estado_novo AS estado,
       first_value(setor_destino_id) OVER percurso AS origem,
       setor_destino_id AS setor, instante AS entrada,
       lead(instante) OVER percurso AS saida,
       estado_novo NOT IN ('DEVOLVIDO', 'CONCLUIDO') AS pendente
FROM silver.movimentos
WHERE ato <> 'REENVIAR'
WINDOW percurso AS (PARTITION BY processo_id ORDER BY sequencia);

CREATE OR REPLACE FUNCTION silver.posicao(no_instante timestamptz)
RETURNS TABLE (processo_id text, origem text, setor text, estado text, pendente boolean,
               entrada timestamptz, permanencia interval, ultima_movimentacao timestamptz)
LANGUAGE sql STABLE AS $$
    SELECT i.processo_id, i.origem, i.setor, i.estado, i.pendente, i.entrada,
           CASE WHEN i.pendente THEN no_instante - i.entrada END,
           (SELECT max(m.instante) FROM silver.movimentos m
            WHERE m.processo_id = i.processo_id AND m.instante <= no_instante)
    FROM silver.intervalos i
    JOIN silver.processos_v2 p ON p.id = i.processo_id
    JOIN bronze.fotografias f ON f.id = p.fotografia_id
    WHERE i.entrada <= no_instante AND (i.saida IS NULL OR no_instante < i.saida)
      AND no_instante <= f.corte
$$;
