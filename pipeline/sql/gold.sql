-- A fotografia é completa. Grupos que desapareceram também precisam sair.
DELETE FROM gold.produtividade_setor_mensal;
DELETE FROM gold.concluidos_tema_mensal;

INSERT INTO gold.produtividade_setor_mensal
    (mes, setor_id, cadastrados, distribuidos, concluidos, com_conflito)
SELECT mes, setor_id,
       count(DISTINCT processo_consultivo_id) FILTER (WHERE acao = 'REGISTRAR_PROCESSO'),
       count(DISTINCT processo_consultivo_id) FILTER (WHERE acao = 'DISTRIBUIR_PROCESSO'),
       count(DISTINCT processo_consultivo_id) FILTER (WHERE acao = 'CONCLUIR_PROCESSO'),
       count(DISTINCT processo_consultivo_id) FILTER (WHERE acao = 'REGISTRAR_CONFLITO_COMPETENCIA')
FROM silver.atos_mensais
GROUP BY mes, setor_id;

INSERT INTO gold.concluidos_tema_mensal (mes, setor_id, tema, concluidos)
SELECT a.mes, a.setor_id, p.tema, count(DISTINCT p.id)
FROM silver.atos_mensais a
JOIN silver.processos p ON p.id = a.processo_consultivo_id
WHERE a.acao = 'CONCLUIR_PROCESSO'
GROUP BY a.mes, a.setor_id, p.tema;

-- Divergências interrompem a publicação antes do commit.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM gold.produtividade_setor_mensal r
        FULL JOIN (
            SELECT mes, setor_id, sum(concluidos) AS total
            FROM gold.concluidos_tema_mensal
            GROUP BY mes, setor_id
        ) t USING (mes, setor_id)
        WHERE r.concluidos IS DISTINCT FROM coalesce(t.total, 0)
    ) THEN
        RAISE EXCEPTION 'Conclusões por tema divergem do resumo mensal';
    END IF;
END $$;

-- Perspectiva da origem. A conclusão pode ter sido praticada por outro setor.
DELETE FROM gold.acompanhamento_mensal;

DO $$
BEGIN
    IF EXISTS (
        SELECT processo_consultivo_id FROM silver.eventos_auditoria
        GROUP BY processo_consultivo_id
        HAVING count(DISTINCT setor_id) FILTER (WHERE acao = 'REGISTRAR_PROCESSO') <> 1
    ) THEN
        RAISE EXCEPTION 'O acompanhamento exige um único setor de cadastro por processo';
    END IF;
END $$;

INSERT INTO gold.acompanhamento_mensal
    (corte, processo_id, origem, tema, cadastro, distribuicao, conclusao)
WITH atos AS (
    SELECT processo_consultivo_id AS id, setor_id, acao,
           (ocorrido_em AT TIME ZONE 'America/Campo_Grande')::date AS dia
    FROM silver.eventos_auditoria
), trajetorias AS (
    SELECT id,
           min(setor_id) FILTER (WHERE acao = 'REGISTRAR_PROCESSO') AS origem,
           min(dia) FILTER (WHERE acao = 'REGISTRAR_PROCESSO') AS cadastro,
           min(dia) FILTER (WHERE acao = 'DISTRIBUIR_PROCESSO') AS distribuicao,
           min(dia) FILTER (WHERE acao = 'CONCLUIR_PROCESSO') AS conclusao
    FROM atos GROUP BY id
), periodo AS (
    SELECT max(dia) AS fim FROM atos
)
SELECT least((m + interval '1 month - 1 day')::date, fim),
       t.id, origem, p.tema, cadastro,
       CASE WHEN distribuicao < m + interval '1 month' THEN distribuicao END,
       CASE WHEN conclusao < m + interval '1 month' THEN conclusao END
FROM trajetorias t JOIN silver.processos p USING (id)
CROSS JOIN periodo
CROSS JOIN LATERAL generate_series(
    date_trunc('month', cadastro::timestamp),
    coalesce(conclusao, fim)::timestamp, interval '1 month'
) AS meses(m);
