DELETE FROM gold.passagens;
DELETE FROM gold.processos_mensais;
DELETE FROM gold.atos;
DELETE FROM gold.trajetoria;

INSERT INTO gold.trajetoria
SELECT processo_id, sequencia, instante, ato, estado_anterior, estado_novo,
       setor_origem_id, setor_destino_id
FROM silver.movimentos;

INSERT INTO gold.atos
SELECT a.id, date_trunc('month', a.ocorrido_em AT TIME ZONE 'America/Campo_Grande')::date,
       p.id, a.setor_id, p.tema, a.acao, a.ocorrido_em
FROM silver.auditoria_v2 a JOIN silver.processos_v2 p ON p.id = a.processo_id;

INSERT INTO gold.processos_mensais
WITH periodo AS (
    SELECT date_trunc('month', min(a.ocorrido_em) AT TIME ZONE 'America/Campo_Grande') AS inicio,
           f.corte AS limite
    FROM silver.auditoria_v2 a
    JOIN silver.processos_v2 p ON p.id = a.processo_id
    JOIN bronze.fotografias f ON f.id = p.fotografia_id
    WHERE a.acao = 'REGISTRAR_PROCESSO' GROUP BY f.corte
), meses AS (
    SELECT m::date AS mes, limite,
           (m + interval '1 month' - interval '1 second') AT TIME ZONE 'America/Campo_Grande' AS fim
    FROM periodo, generate_series(inicio, limite AT TIME ZONE 'America/Campo_Grande', interval '1 month') m
), cortes AS (
    SELECT mes, least(limite, fim) AS corte, limite < fim AS parcial FROM meses
)
SELECT c.mes, c.corte, c.parcial, p.fotografia_id, p.tema, p.recebimento_data, p.recebido_em,
       s.pendente, s.entrada, s.permanencia, s.ultima_movimentacao, idade,
       CASE WHEN idade IS NULL THEN NULL WHEN idade <= 7 THEN '0-7'
            WHEN idade <= 15 THEN '8-15' WHEN idade <= 30 THEN '16-30'
            WHEN idade <= 60 THEN '31-60' ELSE '61+' END, r.*
FROM cortes c
CROSS JOIN LATERAL silver.prazos(c.corte) r
JOIN LATERAL silver.posicao(c.corte) s ON s.processo_id = r.processo_id
JOIN silver.processos_v2 p ON p.id = r.processo_id
CROSS JOIN LATERAL (SELECT CASE WHEN s.pendente THEN
    (c.corte AT TIME ZONE 'America/Campo_Grande')::date -
    (r.cadastro_em AT TIME ZONE 'America/Campo_Grande')::date END AS idade) d;

INSERT INTO gold.passagens
SELECT p.mes, p.processo_id, i.sequencia, i.setor, i.estado, p.tema, i.entrada,
       CASE WHEN i.saida <= p.corte THEN i.saida END,
       i.entrada >= (p.mes::timestamp AT TIME ZONE 'America/Campo_Grande'),
       least(i.saida, p.corte) - i.entrada
FROM gold.processos_mensais p JOIN silver.intervalos i USING (processo_id)
WHERE i.pendente AND i.entrada <= p.corte
  AND (i.saida IS NULL OR i.saida >= (p.mes::timestamp AT TIME ZONE 'America/Campo_Grande'));

CREATE OR REPLACE VIEW gold.atividade AS
SELECT mes, executor,
       count(DISTINCT processo_id) FILTER (WHERE acao='REGISTRAR_PROCESSO') AS cadastros,
       count(DISTINCT processo_id) FILTER (WHERE acao='DISTRIBUIR_PROCESSO') AS distribuicoes,
       count(DISTINCT processo_id) FILTER (WHERE acao='CONCLUIR_PROCESSO') AS conclusoes,
       count(DISTINCT processo_id) FILTER (WHERE acao='REGISTRAR_CONFLITO_COMPETENCIA') AS conflitos
FROM gold.atos GROUP BY mes, executor;

CREATE OR REPLACE VIEW gold.conclusoes_tema AS
SELECT mes, executor, tema, count(DISTINCT processo_id) AS conclusoes
FROM gold.atos WHERE acao='CONCLUIR_PROCESSO' GROUP BY mes, executor, tema;

CREATE OR REPLACE VIEW gold.saldos AS
WITH totais AS (
    SELECT mes, origem,
           count(*) FILTER (WHERE cadastro_em >= inicio) AS cadastros,
           count(*) FILTER (WHERE estado='CONCLUIDO' AND entrada >= inicio) AS conclusoes,
           count(*) FILTER (WHERE estado='DEVOLVIDO' AND entrada >= inicio) AS devolucoes,
           count(*) FILTER (WHERE pendente) AS pendentes
    FROM gold.processos_mensais
    CROSS JOIN LATERAL (SELECT mes::timestamp AT TIME ZONE 'America/Campo_Grande' AS inicio) d
    GROUP BY mes, origem
)
SELECT *, lag(pendentes, 1, 0) OVER (PARTITION BY origem ORDER BY mes) AS saldo_anterior
FROM totais;

CREATE OR REPLACE VIEW gold.filas AS
SELECT mes, setor, estado, tema, faixa_idade, count(*) AS pendentes
FROM gold.processos_mensais WHERE pendente GROUP BY mes, setor, estado, tema, faixa_idade;

CREATE OR REPLACE VIEW gold.fluxo AS
SELECT mes, setor, estado, count(*) FILTER (WHERE NOT entrou) AS saldo_anterior,
       count(*) FILTER (WHERE entrou) AS entradas, count(saida) AS saidas,
       count(*) FILTER (WHERE saida IS NULL) AS pendentes
FROM gold.passagens GROUP BY mes, setor, estado;

-- Cada duração é integral desde a entrada na etapa, mesmo quando atravessa meses.
CREATE OR REPLACE VIEW gold.permanencia AS
SELECT mes, setor, estado, saida IS NULL AS aberta, count(*) AS quantidade,
       avg(extract(epoch FROM duracao)) * interval '1 second' AS media,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY duracao) AS mediana,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY duracao) AS p90
FROM gold.passagens GROUP BY mes, estado, saida IS NULL, ROLLUP(setor);

-- O ato final é executado pelo setor de origem antes da transferência para G.
CREATE OR REPLACE VIEW gold.afericoes AS
SELECT p.mes, p.processo_id, p.origem AS executor, p.modalidade, p.tema,
       a.indicador, a.instante, a.resultado
FROM gold.processos_mensais p
CROSS JOIN LATERAL (VALUES
    ('TRIAGEM', p.triagem_em, p.triagem_pontual),
    ('DISTRIBUICAO_48H', p.distribuicao_em, p.distribuicao_pontual),
    ('ATO_FINAL', p.ato_final_em, p.ato_final_pontual),
    ('DISTRIBUIDO_VENCIDO', p.distribuicao_em, p.distribuido_vencido)
) a(indicador, instante, resultado)
WHERE a.instante >= (p.mes::timestamp AT TIME ZONE 'America/Campo_Grande');

CREATE OR REPLACE VIEW gold.taxas AS
SELECT mes, indicador, executor, modalidade,
       count(*) FILTER (WHERE resultado) AS numerador, count(resultado) AS denominador,
       count(*) - count(resultado) AS excluidos,
       round(100.0 * count(*) FILTER (WHERE resultado) / nullif(count(resultado),0), 2) AS percentual
FROM gold.afericoes
GROUP BY mes, indicador, CUBE(executor, modalidade);

CREATE OR REPLACE VIEW gold.revisoes AS
SELECT mes, modalidade, count(*) AS entradas, count(saldo_na_revisao) AS avaliaveis,
       count(*) FILTER (WHERE saldo_na_revisao < interval '0') AS ja_vencidos,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY saldo_na_revisao) AS mediana_saldo
FROM gold.processos_mensais
WHERE revisao_em >= (mes::timestamp AT TIME ZONE 'America/Campo_Grande')
GROUP BY mes, modalidade;

CREATE OR REPLACE VIEW gold.situacoes AS
SELECT mes, setor, estado, modalidade, situacao_setorial, estado_no_vencimento,
       ato_final_pontual, count(*) AS quantidade
FROM gold.processos_mensais
GROUP BY mes, setor, estado, modalidade, situacao_setorial, estado_no_vencimento, ato_final_pontual;

DO $$
BEGIN
    IF (SELECT count(*) FROM gold.processos_mensais WHERE mes=(SELECT max(mes) FROM gold.processos_mensais))
       <> (SELECT count(*) FROM silver.processos_v2)
       OR EXISTS (SELECT FROM gold.saldos WHERE saldo_anterior + cadastros - conclusoes - devolucoes <> pendentes)
       OR EXISTS (SELECT FROM gold.fluxo WHERE saldo_anterior + entradas - saidas <> pendentes)
       OR EXISTS (
           SELECT FROM gold.processos_mensais p
           LEFT JOIN gold.passagens i ON i.mes=p.mes AND i.processo_id=p.processo_id AND i.saida IS NULL
           GROUP BY p.mes, p.processo_id
           HAVING count(i.sequencia) <> p.pendente::int
               OR bool_or(i.setor <> p.setor OR i.estado <> p.estado)
       ) THEN
        RAISE EXCEPTION 'Divergência entre saldos, etapas e posições mensais';
    END IF;
END $$;
