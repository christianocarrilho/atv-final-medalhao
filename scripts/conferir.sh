#!/usr/bin/env bash
# Seção 9: conferência independente dos urgentes direto na Gold.
# Uso: bash scripts/conferir.sh   (com a demonstração publicada)
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose exec -T postgres psql -U analitico -d analitico <<'SQL'
SELECT modalidade, count(*) AS avaliados,
       count(*) FILTER (WHERE distribuicao_pontual) AS distribuidos_em_48h,
       count(*) FILTER (WHERE NOT ato_final_pontual) AS atrasados,
       count(*) FILTER (WHERE NOT ato_final_pontual
                        AND saldo_na_revisao < interval '0') AS chegaram_vencidos,
       count(*) FILTER (WHERE NOT ato_final_pontual
                        AND estado_no_vencimento = 'EM_REVISAO') AS venceram_em_revisao
FROM gold.processos_mensais
WHERE mes = DATE '2026-12-01' AND ato_final_pontual IS NOT NULL
GROUP BY modalidade
ORDER BY modalidade;

SELECT count(DISTINCT fotografia_id) AS fotografias_publicadas,
       count(*) FILTER (WHERE mes = DATE '2026-12-01' AND pendente) AS pendentes_em_dezembro
FROM gold.processos_mensais;
SQL
echo "Esperado para URGENTE: 92 avaliados, 92 distribuídos em 48 h, 42 atrasados, 28 chegaram vencidos, 14 venceram em revisão."
echo "Esperado: 27 pendentes em dezembro."
