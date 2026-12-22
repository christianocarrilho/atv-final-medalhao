# Tramitação e Prazos — pipeline Medalhão com Prefect

Trabalho final da disciplina **Orquestração de Workflows** (PUC Minas). Trabalho individual de Christiano Henrique Carrilho Lopes da Silva.

Pipeline de dados que acompanha consultas jurídicas da área consultiva da PGE/MS, do recebimento no setor de origem até o ato final que encaminha o parecer ao Gabinete, para que a chefia de um setor saiba **onde agir hoje para entregar o parecer no prazo**. A cada 60 segundos, o **Prefect** lê três arquivos CSV, processa os dados nas camadas Bronze, Silver e Gold de um **PostgreSQL** (Arquitetura Medalhão, sugestão 4.2 do enunciado) e publica indicadores consultados por um painel web. Tudo sobe com **Docker Compose**. Os dados são inteiramente sintéticos.

## Vídeo da apresentação e documentação

O vídeo está **neste repositório do GitHub**, junto com o código do projeto.

**[Abrir o vídeo da apresentação no GitHub](docs/pitch/video-final/pitch.mp4)** (MP4, 9min48s, 77 MB)

Se o GitHub não exibir o vídeo, clique em **Download raw file** para baixar o MP4 e assistir no computador.

- **[Documentação completa (PDF)](docs/documentacao.pdf)**: problema e contexto, arquitetura, ferramentas e justificativas, requisitos mínimos do pipeline, decisões técnicas, execução do zero, testes e interpretação dos resultados.

## Executar do zero

Pré-requisitos: Git e Docker com Compose v2 (com suporte a `--wait`). Não é preciso instalar Python, criar tabelas nem cadastrar o flow. No Windows, use o Docker Desktop e rode os scripts no **Git Bash**.

```sh
git clone https://github.com/christianocarrilho/atv-final-medalhao.git
cd atv-final-medalhao
bash scripts/subir.sh
```

1. **Prefect:** abra <http://127.0.0.1:4201>. Em **Deployments**, localize `tramitacao-prazos / carga-agendada` (agendado a cada 60 s). Em **Runs**, aguarde a primeira execução chegar a **Completed**.
2. **Logs:** `bash scripts/logs.sh` deve mostrar 655 processos, 1.883 atos, 5.621 movimentos e 4.351 posições mensais, com a mesma fotografia a cada execução (a fotografia é o número que identifica o lote de entrada: os hashes dos três arquivos mais o corte; mesmos arquivos e mesmo corte geram sempre o mesmo número).
3. **Painel:** abra <http://127.0.0.1:8501>, clique em **Acompanhamento setorial** e selecione dezembro de 2026. A aba **Visão geral** deve mostrar 27 pendências.
4. **Encerrar:** `bash scripts/encerrar.sh`. O volume do PostgreSQL é preservado.

Se uma porta estiver ocupada, copie `.env.example` para `.env`, ajuste `PORTA_PREFECT` e/ou `PORTA_PAINEL` e rode `bash scripts/subir.sh` de novo. No PowerShell: `Copy-Item .env.example .env`.

## Estrutura do projeto

| Pasta | Conteúdo |
| --- | --- |
| `dados/` | CSVs sintéticos e gerador da demonstração. A execução padrão usa `demo_v2/`. Os testes também usam os arquivos da raiz, de `demo/` e de `referencia/`. |
| `infra/postgres/` | Inicialização do banco e definição das tabelas |
| `pipeline/` | Fluxo do Prefect, tarefas, validações e consultas SQL |
| `painel/` | API FastAPI e interface web |
| `scripts/` | Comandos para executar e verificar o projeto |
| `tests/` | Testes automatizados |
| `docs/` | Documentação em PDF e vídeo final |

## Scripts

| Script | O que faz |
| --- | --- |
| `scripts/subir.sh` | Sobe os serviços e mostra os endereços |
| `scripts/logs.sh` | Resumo das últimas cargas (`-f` acompanha em tempo real) |
| `scripts/encerrar.sh` | Para os serviços, preservando o banco |
| `scripts/testes.sh` | Pausa o agendamento, roda os 37 testes e retoma |
| `scripts/resiliencia.sh` | Ensaio do arquivo atrasado: falha, retry em 15 s e conclusão da mesma execução |
| `scripts/conferir.sh` | Conferência independente da Gold, com os números esperados |

Os comandos `docker compose` equivalentes a cada script estão nas seções 8 e 9 da [documentação](docs/documentacao.pdf).

## Arquitetura em uma linha

```text
3 CSVs → Prefect (ler → Bronze → validar → Silver + Gold em uma transação → resumo) → PostgreSQL → FastAPI → painel
```

| Requisito mínimo | Onde está |
| --- | --- |
| Agendamento | `serve(name="carga-agendada", interval=60, limit=1)` em [orquestracao.py](pipeline/orquestracao.py) |
| Resiliência | `retries=2`, 15 s, só para arquivo ausente; publicação transacional |
| Idempotência | Bronze por SHA-256; Silver e Gold reconstruídas em uma transação |
| Modularidade | Cinco tarefas; regras em [carga.py](pipeline/carga.py), [estados.py](pipeline/estados.py) e SQL |
| Persistência | PostgreSQL com volume `dados_postgres` |
| Observabilidade | Interface do Prefect e logs com corte, tentativa, volumes e duração |
