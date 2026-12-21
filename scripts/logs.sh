#!/usr/bin/env bash
# Seção 8, passo 3: mostra o resumo das últimas cargas agendadas.
# Uso: bash scripts/logs.sh        (últimas linhas)
#      bash scripts/logs.sh -f     (acompanha em tempo real; Ctrl+C para sair)
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "-f" ]; then
  docker compose logs -f --tail 30 orquestrador
else
  docker compose logs --tail 200 orquestrador \
    | grep -E "Beginning flow run|Corte \||tentativa=|Linhas lidas|Bronze \||Gold \||Duração|Finished in state" \
    | tail -40
  echo
  echo "Esperado em cada carga: posicoes=4351, atos=1883, movimentos=5621 e a mesma fotografia."
fi
