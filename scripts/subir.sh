#!/usr/bin/env bash
# Seção 8, passo 1: sobe todo o ambiente e mostra os endereços.
# Uso, na raiz do projeto: bash scripts/subir.sh
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose up -d --wait
docker compose ps

PORTA_PREFECT="${PORTA_PREFECT:-$(grep -s '^PORTA_PREFECT=' .env | cut -d= -f2 || true)}"
PORTA_PAINEL="${PORTA_PAINEL:-$(grep -s '^PORTA_PAINEL=' .env | cut -d= -f2 || true)}"
echo
echo "Prefect: http://127.0.0.1:${PORTA_PREFECT:-4201}  (Deployments > tramitacao-prazos / carga-agendada)"
echo "Painel:  http://127.0.0.1:${PORTA_PAINEL:-8501}"
echo "A primeira carga agendada começa em até um minuto. Acompanhe com: bash scripts/logs.sh"
