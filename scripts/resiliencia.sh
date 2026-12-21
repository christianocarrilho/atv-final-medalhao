#!/usr/bin/env bash
# Seção 9: ensaio de resiliência com um arquivo que chega atrasado.
# Executa o mesmo flow agendado, em modo avulso, sobre uma pasta temporária dentro do contêiner
# que começa só com dois dos três CSVs. A primeira leitura falha, o Prefect agenda nova
# tentativa em 15 s, o script entrega o terceiro arquivo após 8 s e a mesma execução termina
# em Completed com tentativa=2/3. Os arquivos do projeto não são alterados.
# Uso: bash scripts/resiliencia.sh   (com o ambiente no ar: bash scripts/subir.sh)
set -euo pipefail
cd "$(dirname "$0")/.."

retomar() {
  echo
  echo "Retomando o agendamento..."
  docker compose up -d orquestrador
}
trap retomar EXIT

echo "Pausando o agendamento para executar o flow isoladamente..."
docker compose stop orquestrador

docker compose run --rm -T orquestrador python - <<'PY'
import asyncio, os, shutil, tempfile, threading
from pathlib import Path
from pipeline.orquestracao import tramitacao_prazos

origem = Path("dados/demo_v2")
with tempfile.TemporaryDirectory() as pasta:
    for nome in ("processos.csv", "eventos_auditoria.csv"):
        shutil.copy(origem / nome, pasta)
    os.environ["PASTA_DADOS"] = pasta
    print("Pasta temporária com 2 de 3 arquivos: falta eventos_processo.csv", flush=True)

    def entregar():
        shutil.copy(origem / "eventos_processo.csv", pasta)
        print(">>> eventos_processo.csv entregue. Aguardando a nova tentativa de leitura.", flush=True)

    threading.Timer(8, entregar).start()
    fluxo = tramitacao_prazos.with_options(flow_run_name="ensaio-resiliencia")
    asyncio.run(fluxo())
PY
echo
echo "Confira na interface do Prefect, em Runs, a execução ensaio-resiliencia: tentativa=2/3 e Completed."
