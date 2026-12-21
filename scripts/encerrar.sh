#!/usr/bin/env bash
# Seção 8, passo 5: para os serviços. O volume do PostgreSQL é preservado.
# Uso: bash scripts/encerrar.sh
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose down
echo "Serviços parados. Os dados continuam no volume e voltam com bash scripts/subir.sh."
