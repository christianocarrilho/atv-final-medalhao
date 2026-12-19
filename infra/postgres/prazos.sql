-- Um registro por processo já cadastrado. Todos os marcos respeitam o corte consultado.
CREATE OR REPLACE FUNCTION silver.prazos(corte_em timestamptz)
RETURNS TABLE (
    processo_id text, origem text, setor text, estado text, modalidade text,
    cadastro_em timestamptz, triagem_em timestamptz, distribuicao_em timestamptz,
    revisao_em timestamptz, ato_final_em timestamptz,
    vence_triagem timestamptz, vence_distribuicao timestamptz, vence_setorial timestamptz,
    saldo_triagem interval, saldo_distribuicao interval, saldo_setorial interval,
    situacao_triagem text, situacao_distribuicao text, situacao_setorial text,
    motivo_exclusao_setorial text,
    triagem_pontual boolean, distribuicao_pontual boolean, ato_final_pontual boolean,
    distribuido_vencido boolean, consumo_percentual numeric, saldo_na_revisao interval,
    estado_no_vencimento text
)
LANGUAGE sql STABLE AS $$
WITH marcos AS (
    SELECT processo_id,
           min(instante) FILTER (WHERE ato = 'REGISTRAR_PROCESSO') AS cadastro_em,
           min(instante) FILTER (WHERE ato IN ('ACEITAR','DEVOLVER')) AS triagem_em,
           min(instante) FILTER (WHERE ato = 'DISTRIBUIR_PROCESSO') AS distribuicao_em,
           min(instante) FILTER (WHERE ato = 'SUBMETER') AS revisao_em,
           min(instante) FILTER (WHERE ato_final) AS ato_final_em
    FROM silver.movimentos
    WHERE instante <= corte_em
    GROUP BY processo_id
), limites AS (
    SELECT m.*, s.origem, s.setor, s.estado, p.modalidade, p.recebido_em,
           ((p.recebimento_data + 2) + time '23:59:59')
               AT TIME ZONE 'America/Campo_Grande' AS vence_triagem,
           CASE WHEN s.estado <> 'DEVOLVIDO'
                THEN p.recebido_em + interval '48 hours' END AS vence_distribuicao,
           CASE WHEN s.estado = 'DEVOLVIDO' OR NOT p.prazo_simples THEN NULL
                WHEN p.modalidade = 'URGENTE' THEN p.recebido_em + p.duracao * interval '1 minute'
                ELSE ((p.recebimento_data + p.duracao::int) + time '23:59:59')
                     AT TIME ZONE 'America/Campo_Grande' END AS vence_setorial,
           CASE WHEN s.estado = 'DEVOLVIDO' THEN 'DEVOLUCAO'
                WHEN NOT p.prazo_simples THEN 'PRAZO_NAO_SIMPLES'
                WHEN p.modalidade = 'URGENTE' AND p.recebido_em IS NULL THEN 'HORA_DESCONHECIDA'
           END AS motivo
    FROM marcos m
    JOIN silver.posicao(corte_em) s USING (processo_id)
    JOIN silver.processos_v2 p ON p.id = m.processo_id
), saldos AS (
    -- O saldo congela no ato correspondente. O aceite não reinicia as 48 horas.
    SELECT l.*,
           vence_triagem - coalesce(triagem_em, corte_em) AS saldo_triagem,
           vence_distribuicao - coalesce(distribuicao_em, corte_em) AS saldo_distribuicao,
           vence_setorial - coalesce(ato_final_em, corte_em) AS saldo_setorial
    FROM limites l
)
SELECT s.processo_id, s.origem, s.setor, s.estado, s.modalidade,
       s.cadastro_em, s.triagem_em, s.distribuicao_em, s.revisao_em, s.ato_final_em,
       s.vence_triagem, s.vence_distribuicao, s.vence_setorial,
       s.saldo_triagem, s.saldo_distribuicao, s.saldo_setorial,
       CASE WHEN s.triagem_em IS NOT NULL THEN 'ENCERRADO'
            WHEN s.saldo_triagem < interval '0' THEN 'VENCIDO'
            ELSE 'NO_PRAZO' END,
       CASE WHEN s.estado = 'DEVOLVIDO' THEN 'NAO_APLICAVEL'
            WHEN s.vence_distribuicao IS NULL THEN 'NAO_AVALIAVEL'
            WHEN s.distribuicao_em IS NOT NULL THEN 'ENCERRADO'
            WHEN s.saldo_distribuicao < interval '0' THEN 'VENCIDO'
            ELSE 'NO_PRAZO' END,
       CASE WHEN s.estado = 'DEVOLVIDO' THEN 'NAO_APLICAVEL'
            WHEN s.vence_setorial IS NULL THEN 'NAO_AVALIAVEL'
            WHEN s.ato_final_em IS NOT NULL THEN 'ENCERRADO'
            WHEN s.saldo_setorial < interval '0' THEN 'VENCIDO'
            WHEN s.modalidade = 'URGENTE' THEN 'URGENTE_A_VENCER'
            WHEN (s.vence_setorial AT TIME ZONE 'America/Campo_Grande')::date
               - (corte_em AT TIME ZONE 'America/Campo_Grande')::date <= 5 THEN 'CRITICO_A_VENCER'
            ELSE 'NO_PRAZO' END,
       s.motivo,
       s.triagem_em <= s.vence_triagem,
       s.distribuicao_em <= s.vence_distribuicao,
       s.ato_final_em <= s.vence_setorial,
       s.distribuicao_em > s.vence_setorial,
       CASE WHEN s.vence_setorial > s.recebido_em
            THEN 100 * extract(epoch FROM s.distribuicao_em - s.recebido_em)
                     / extract(epoch FROM s.vence_setorial - s.recebido_em) END,
       s.vence_setorial - s.revisao_em,
       CASE WHEN s.saldo_setorial < interval '0' THEN coalesce(i.estado, 'SEM_HISTORICO') END
FROM saldos s
LEFT JOIN silver.intervalos i ON i.processo_id = s.processo_id
    AND s.saldo_setorial < interval '0'
    AND i.entrada <= s.vence_setorial AND (i.saida IS NULL OR s.vence_setorial < i.saida)
$$;
