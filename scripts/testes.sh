#!/usr/bin/env bash
# Seção 9: roda os 37 testes automatizados.
# Pausa o agendamento para os testes não disputarem o bloqueio da carga e o retoma no final,
# mesmo que algum teste falhe. Os testes alteram tabelas: depois deles, a próxima carga
# agendada republica a demonstração.
# Uso: bash scripts/testes.sh
set -euo pipefail
cd "$(dirname "$0")/.."

retomar() {
  echo
  echo "Retomando o agendamento..."
  docker compose up -d orquestrador
}
trap retomar EXIT

docker compose up -d --wait postgres
docker compose stop orquestrador
docker compose run --rm carga python -m unittest discover -s tests -v
