# Tramitação e Prazos — pipeline Medalhão com Prefect

Trabalho final da disciplina **Orquestração de Workflows** (PUC Minas). Trabalho individual de Christiano Henrique Carrilho Lopes da Silva.

Pipeline de dados que acompanha consultas jurídicas da área consultiva da PGE/MS, do recebimento ao envio do parecer, para que a chefia de um setor saiba **onde agir hoje para entregar o parecer no prazo**. A cada 60 segundos, o **Prefect** lê três arquivos CSV, processa os dados nas camadas Bronze, Silver e Gold de um **PostgreSQL** (Arquitetura Medalhão, sugestão 4.2 do enunciado) e publica indicadores consultados por um painel web. Tudo sobe com **Docker Compose**. Os dados são inteiramente sintéticos.

## Documentação e vídeo

- **[Documentação completa (PDF)](docs/documentacao.pdf)**: problema e contexto, arquitetura, ferramentas e justificativas, requisitos mínimos do pipeline, decisões técnicas, execução do zero, testes e interpretação dos resultados.
- **Pitch em vídeo**: [docs/pitch/video-final/pitch.mp4](docs/pitch/video-final/pitch.mp4). O repositório é público; abra o arquivo no GitHub e use o botão de download para assistir em qualquer player de MP4.

## Executar do zero

Pré-requisitos: Git e Docker com Compose v2 (com suporte a `--wait`). Não é preciso instalar Python, criar tabelas nem cadastrar o flow.

```sh
git clone https://github.com/christianocarrilho/atv-final-medalhao.git
cd atv-final-medalhao
docker compose up -d --wait
docker compose ps
```

1. **Prefect:** abra <http://127.0.0.1:4201>. Em **Deployments**, localize `produtividade-setorial / indicadores-mensais` (agendado a cada 60 s). Em **Runs**, aguarde a primeira execução chegar a **Completed**.
2. **Logs:** `docker compose logs --tail 60 orquestrador` deve mostrar 655 processos, 1.883 atos, 5.621 movimentos e 4.351 posições mensais, com a mesma fotografia a cada execução.
3. **Painel:** abra <http://127.0.0.1:8501> e selecione dezembro de 2026. A Visão geral deve mostrar 27 pendências.
4. **Encerrar:** `docker compose down`. O volume do PostgreSQL é preservado.

Se uma porta estiver ocupada, crie um `.env` na raiz com `PORTA_PREFECT=14201` e/ou `PORTA_PAINEL=18501` e repita o `up`.

## Testes

```sh
docker compose stop orquestrador
docker compose run --rm carga python -m unittest discover -s tests -v
docker compose up -d orquestrador
```

São 37 testes. O ensaio de resiliência (arquivo atrasado com retry) e a conferência SQL independente estão descritos na seção 9 da [documentação](docs/documentacao.pdf).

## Arquitetura em uma linha

```text
3 CSVs → Prefect (ler → Bronze → validar → Silver + Gold em uma transação → resumo) → PostgreSQL → FastAPI → painel
```

| Requisito mínimo | Onde está |
| --- | --- |
| Agendamento | `serve(..., interval=60, limit=1)` em [orquestracao.py](pipeline/orquestracao.py) |
| Resiliência | `retries=2`, 15 s, só para arquivo ausente; publicação transacional |
| Idempotência | Bronze por SHA-256; Silver e Gold reconstruídas em uma transação |
| Modularidade | Cinco tarefas; regras em [carga.py](pipeline/carga.py), [estados.py](pipeline/estados.py) e SQL |
| Persistência | PostgreSQL com volume `dados_postgres` |
| Observabilidade | Interface do Prefect e logs com corte, tentativa, volumes e duração |

Os nomes técnicos `produtividade-setorial` e `indicadores-mensais` vêm da primeira versão do projeto e foram mantidos para preservar o agendamento.
