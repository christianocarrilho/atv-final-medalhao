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
