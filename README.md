# Indicadores mensais de produtividade setorial

**Quantos processos cada setor concluiu no mês e quais foram os temas?** Consolidar planilhas manualmente dificulta conferir a origem dos números. Este projeto de Orquestração de Workflow transforma dois CSVs sintéticos em relatórios mensais rastreáveis até os atos de cada processo.

O setor A distribuiu P01 em novembro. O setor B concluiu o processo em dezembro. Atribuir tudo ao setor atual apagaria o trabalho de A. Por isso, cada ação conta para o setor que a executou. O resultado mede volume de atividade. Comparar eficiência exigiria conhecer também o tamanho das equipes e a complexidade dos casos.

**Vídeo do pitch** — Gravação pendente.

## Executar do zero

É preciso ter Docker em execução, Docker Compose com suporte a `--wait` e acesso às imagens na primeira execução. Não é necessário instalar Python ou PostgreSQL no computador. Depois de clonar o repositório, abra o terminal na pasta do arquivo `compose.yaml`.

```sh
docker compose up -d --wait
docker compose ps
```

1. Confira os serviços `postgres`, `prefect` e `orquestrador`. O Compose aguarda a infraestrutura. A primeira carga ainda pode levar cerca de um minuto para começar.
2. Abra o [Prefect local](http://127.0.0.1:4201). Em **Deployments**, procure `indicadores-mensais` do fluxo `produtividade-setorial`. O registro é automático.
3. Em **Runs**, abra uma execução concluída. Confira as cinco tarefas, as durações e os logs. Pelo terminal, use `docker compose logs --tail 30 orquestrador`.
4. Após a conclusão, consulte as duas tabelas diretamente do terminal.

```sh
docker compose exec -T postgres psql -U analitico -d analitico -c "SELECT * FROM gold.produtividade_setor_mensal ORDER BY mes, setor_id;"
docker compose exec -T postgres psql -U analitico -d analitico -c "SELECT * FROM gold.concluidos_tema_mensal ORDER BY mes, setor_id, tema;"
```

Se a porta 4201 estiver ocupada, defina `PORTA_PREFECT=14201` em um arquivo `.env` na raiz antes de subir e acesse [a porta alternativa](http://127.0.0.1:14201). O PostgreSQL fica na rede interna. As credenciais do [Compose](compose.yaml) e da [inicialização](infra/postgres/init.sql) destinam-se apenas à demonstração local.

Para encerrar, use `docker compose down`. O volume mantém os dados entre reinícios. A opção `-v` remove os bancos e o histórico. O script de inicialização só roda com um volume novo.

## O que conferir

A [amostra](dados/resultados-esperados.md) tem 10 processos e 35 linhas de auditoria. Uma cópia do evento 116 é removida e oito atos ficam fora do escopo. Sobram 26 eventos. A Gold produz quatro linhas de resumo e seis de detalhamento por tema, com sete conclusões em ambos os relatórios.

| Mês | Setor | Cadastrados | Distribuídos | Concluídos | Com conflito |
| --- | --- | ---: | ---: | ---: | ---: |
| 2026-11 | A | 5 | 4 | 2 | 1 |
| 2026-11 | B | 1 | 0 | 0 | 0 |
| 2026-12 | A | 4 | 3 | 3 | 1 |
| 2026-12 | B | 0 | 0 | 2 | 0 |

Dezembro é parcial. O mês é armazenado como a data do primeiro dia. O setor B não aparece no detalhamento de novembro porque não concluiu processos naquele mês. O tema corresponde à fotografia atual. Um mesmo processo pode aparecer em várias colunas, portanto somá-las não dá o número de processos.

Para conferir as três conclusões de A em dezembro, abra `docker compose exec postgres psql -U analitico -d analitico` e execute a consulta abaixo. Use `\q` para sair.

```sql
SELECT DISTINCT p.tema, p.id
FROM silver.atos_mensais a
JOIN silver.processos p ON p.id = a.processo_consultivo_id
WHERE a.mes = DATE '2026-12-01' AND a.setor_id = 'A'
  AND a.acao = 'CONCLUIR_PROCESSO'
ORDER BY p.tema, p.id;
```

O resultado é P10 (LGPD) e P05 e P07 (SERVIDORES).

## Arquitetura e decisões

```text
processos.csv + eventos_auditoria.csv
                 ↓
          Bronze (originais)
                 ↓
          Silver (atos válidos)
                 ↓
           Gold (indicadores)
             ↙          ↘
     setor e mês     setor, mês e tema
```

O [fluxo Prefect](pipeline/orquestracao.py) usa cinco tarefas Python. A função `serve` registra e executa o agendamento sem um serviço de workers separado. O intervalo de 60 segundos permite observar duas execuções durante a demonstração. A frequência de atualização independe do agrupamento mensal.

| Tarefa | Decisão técnica |
| --- | --- |
| Ler arquivos CSV | A pasta de dados é montada para leitura. Se faltar um arquivo, o Prefect faz até duas novas tentativas com 15 segundos de intervalo. |
| Registrar Bronze | A [carga](pipeline/carga.py) preserva os bytes pelo SHA-256. O par de hashes identifica uma fotografia completa. Repetir a entrada reutiliza os arquivos e a fotografia. |
| Validar e deduplicar | A [validação](pipeline/validacao.py) confere cabeçalhos, IDs e temas. Cópias idênticas são eliminadas. IDs conflitantes interrompem a carga. Para os quatro atos de interesse com sucesso, exige processo existente, setor A ou B e instante com fuso. |
| Publicar Silver e Gold | O [PostgreSQL](infra/postgres/schema.sql) converte o instante para America/Campo_Grande antes de determinar o mês. A [agregação](pipeline/sql/gold.sql) conta processos distintos por ação, mês e setor executor e confere os totais por tema. |
| Resumir carga | Os logs identificam a fotografia e registram volumes lidos, duplicados, ignorados e publicados. |

O Compose fixa Prefect 3.7.6 com Python 3.12 e PostgreSQL 17.7. Uma instância do PostgreSQL mantém dois bancos separados, `prefect` para os metadados e `analitico` para os três schemas. Python e asyncpg já vêm na imagem utilizada.

Como os arquivos são pequenos e completos, reconstruir Silver e Gold remove grupos obsoletos após correções. Uma transação publica as duas tabelas da Silver e as duas da Gold em conjunto. Uma falha preserva a publicação anterior. A Bronze pode guardar a entrada rejeitada para diagnóstico. Corrija os dados antes do próximo ciclo, pois erros de conteúdo encerram a execução sem retry. Mantenha os dois CSVs estáveis durante a leitura.

### Onde ficam os arquivos SQL

- [infra/postgres/init.sql](infra/postgres/init.sql) cria os bancos e usuários na primeira inicialização de um volume vazio.
- [infra/postgres/schema.sql](infra/postgres/schema.sql) define os schemas, tabelas e a visão mensal. A carga executa esse arquivo antes da ingestão, inclusive em volumes existentes.
- [pipeline/sql/gold.sql](pipeline/sql/gold.sql) calcula os indicadores e confere os totais dentro da transação de publicação.

## Testar e reproduzir a carga

Aguarde o fim da execução atual. Pare o orquestrador para evitar concorrência e mantenha os CSVs originais. O comando de carga manual usa a mesma lógica e não aparece no histórico do Prefect.

```sh
docker compose stop orquestrador
docker compose run --rm carga
docker compose run --rm carga python -m unittest discover -s tests -v
docker compose up -d orquestrador
```

Os [nove testes](tests/test_carga.py) usam a biblioteca padrão do Python e o PostgreSQL real do projeto. Cobrem a referência manual, duplicatas, virada do mês, reexecução, correções e rollback. As transações de teste são revertidas. A sequência de IDs pode apresentar lacunas.
