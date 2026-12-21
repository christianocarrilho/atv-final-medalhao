# Tramitação e Prazos — pipeline Medalhão com Prefect

Trabalho final da disciplina **Orquestração de Workflows** (PUC Minas, Pós-graduação em Engenharia de Inteligência Artificial e MLOps). Trabalho individual de Christiano Henrique Carrilho Lopes da Silva.

## Resumo

Este projeto é um pipeline de dados que acompanha consultas jurídicas desde o recebimento até o envio do parecer, para que a chefia de um setor saiba **onde agir hoje para entregar o parecer no prazo**.

A cada 60 segundos, o **Prefect** lê três arquivos CSV exportados de um sistema de tramitação, processa os dados em três camadas no **PostgreSQL** (Bronze, Silver e Gold, conforme a sugestão 4.2 do enunciado, Arquitetura Medalhão) e publica os indicadores consultados por um painel web. Tudo sobe com um único comando do **Docker Compose**. Os dados são inteiramente sintéticos.

| Item do enunciado | Seção deste README |
| --- | --- |
| Problema e contexto | [1. Problema e contexto](#1-problema-e-contexto) |
| Arquitetura da solução | [3. Arquitetura](#3-arquitetura) |
| Ferramentas e justificativas | [4. Ferramentas e justificativas](#4-ferramentas-e-justificativas) |
| Requisitos mínimos do pipeline (seção 5) | [5. Requisitos mínimos do pipeline](#5-requisitos-mínimos-do-pipeline) |
| Decisões técnicas | [6. Decisões técnicas](#6-decisões-técnicas) |
| Instruções de execução do zero | [7. Como executar do zero](#7-como-executar-do-zero) |
| Pitch em vídeo e acesso | [12. Pitch em vídeo](#12-pitch-em-vídeo) |

## 1. Problema e contexto

Além de representar o Estado em juízo, a Procuradoria-Geral do Estado de Mato Grosso do Sul ([PGE/MS](https://www.pge.ms.gov.br/a-procuradoria-geral/)) presta consultoria jurídica ao Poder Executivo. Quando uma secretaria tem uma dúvida jurídica, por exemplo sobre um edital de licitação, ela envia uma consulta à Procuradoria. A área consultiva recebe a consulta, faz a triagem, distribui o trabalho, elabora o parecer, revisa e o envia ao Gabinete, onde a tramitação continua até a conclusão administrativa. O **Consultivo** é o sistema que está sendo desenvolvido para registrar esse percurso.

A dificuldade da chefia é que o número total de pendências não mostra onde o prazo está sendo perdido. Uma consulta pode continuar pendente mesmo depois de o setor ter cumprido o seu prazo, porque o envio ao Gabinete encerra o prazo do setor, mas não a tramitação. Se a chefia olhar só o total de pendências por setor de origem, pode cobrar uma equipe que já entregou o parecer. E a situação atual de um processo não revela quanto tempo restava quando ele entrou em revisão.

O pipeline resolve isso reconstruindo, a partir do histórico de movimentações, a posição de cada processo em cada mês e o cumprimento de três prazos: triagem, distribuição e envio ao Gabinete. Com isso, o painel responde a perguntas como:

- Em qual setor as pendências cresceram, e onde esses processos estão agora?
- Em qual etapa a fila cresceu: na elaboração do setor ou no Gabinete?
- Distribuir em até 48 horas basta para cumprir o prazo das urgências?
- Quais processos ainda podem ser entregues no prazo se a chefia agir hoje?

O problema pede um pipeline orquestrado, e não um script avulso, porque a exportação chega periodicamente, a leitura pode falhar por um arquivo atrasado, e a publicação precisa ser repetível sem duplicar resultados nem deixar o painel com dados pela metade.

**Por que os dados são sintéticos.** Quando o trabalho foi preparado, o Consultivo ainda não estava em produção. O piloto previsto abrangia dois setores. Para que o projeto possa ser reproduzido sem acesso institucional, um [gerador determinístico](dados/gerar_demo.py) simula 12 meses de tramitação de 655 processos em três setores fictícios (Alfa, Beta e Gama) e um Gabinete. Os resultados descrevem apenas esse cenário simulado. Não há dados pessoais, textos jurídicos nem código copiado do sistema institucional.

## 2. Glossário

Alguns termos do domínio aparecem em todo o projeto.

| Termo | Significado |
| --- | --- |
| Processo | Uma consulta jurídica recebida, identificada por um ID (por exemplo, `D0646`). |
| Setor de origem | O setor (Alfa, Beta ou Gama) que recebeu a consulta. Não muda ao longo da tramitação. |
| Responsável no corte | A unidade com quem o processo está em um dado instante, que pode ser o setor ou o Gabinete. |
| Executor | A unidade que praticou um ato específico, segundo a auditoria. |
| Ato final setorial | O envio do parecer ao Gabinete. Encerra o prazo do setor. |
| Corte | O instante de referência da análise. Na demonstração, 21/12/2026 às 12h no horário de Campo Grande. Dezembro é, portanto, um mês parcial. |
| Fotografia | O conjunto formado pelos três arquivos recebidos (identificados pelo hash SHA-256), a versão do contrato e o corte. Os mesmos arquivos com o mesmo corte formam sempre a mesma fotografia. |
| Passagem | O período em que um processo permaneceu em uma etapa, da entrada até a saída. |
| Posição mensal | A situação de um processo no fim de cada mês (ou no corte, para o mês parcial). Um processo aparece em vários meses. |
| Urgente / regular | Modalidades de prazo. O regular é contado em dias civis; o urgente, em minutos exatos a partir do recebimento. |

## 3. Arquitetura

### Fluxo de dados

```mermaid
flowchart LR
    subgraph Fontes["Fontes (CSV)"]
        P[processos.csv<br/>cadastro e prazo]
        A[eventos_auditoria.csv<br/>quem executou cada ato]
        E[eventos_processo.csv<br/>movimentações entre etapas]
    end

    subgraph Prefect["Prefect · flow produtividade-setorial · a cada 60 s"]
        T1[1. Ler arquivos CSV<br/>retry se faltar arquivo]
        T2[2. Registrar Bronze]
        T3[3. Validar e deduplicar]
        T4[4. Publicar Silver e Gold<br/>uma transação]
        T5[5. Resumir carga]
        T1 --> T2 --> T3 --> T4 --> T5
    end

    subgraph PG["PostgreSQL · banco analitico"]
        B[(bronze<br/>arquivos originais<br/>e fotografias)]
        S[(silver<br/>processos, auditoria,<br/>movimentos, prazos)]
        G[(gold<br/>posições mensais, passagens,<br/>atos, trajetória, indicadores)]
    end

    P & A & E --> T1
    T2 --> B
    T4 --> S --> G
    G --> API[FastAPI<br/>somente leitura] --> UI[Painel no navegador]
```

O Prefect coordena cinco tarefas em sequência. A primeira lê os três arquivos e é a única com repetição automática. A segunda guarda os arquivos originais na Bronze e identifica a fotografia. A terceira valida os dados em memória. A quarta grava Silver e Gold na mesma transação, para que as duas camadas sejam publicadas juntas ou não sejam publicadas. A quinta registra um resumo nos logs. Há cinco tarefas para três camadas porque as tarefas separam operações que precisam de acompanhamento ou de repetição, e não camadas de dados.

### Camadas de dados

| Camada | Tabelas principais | Papel |
| --- | --- | --- |
| Bronze | `bronze.arquivos`, `bronze.fotografias` ([bronze.sql](infra/postgres/bronze.sql)) | Guarda o conteúdo bruto de cada arquivo, identificado pelo SHA-256, e registra cada fotografia recebida. Serve de evidência do que chegou, inclusive de lotes rejeitados. |
| Silver | `silver.processos_v2`, `silver.auditoria_v2`, `silver.movimentos`, visão `silver.intervalos`, funções `silver.posicao` e `silver.prazos` ([silver.sql](infra/postgres/silver.sql), [prazos.sql](infra/postgres/prazos.sql)) | Dados validados, tipados e sem duplicatas. Reconstrói os intervalos de cada etapa e calcula os vencimentos dos três prazos. |
| Gold | `gold.processos_mensais`, `gold.passagens`, `gold.atos`, `gold.trajetoria` e visões de indicadores (`saldos`, `fluxo`, `permanencia`, `taxas`, `revisoes`, entre outras) ([gold_v2.sql](infra/postgres/gold_v2.sql), [pipeline/sql/gold_v2.sql](pipeline/sql/gold_v2.sql)) | Tabelas prontas para consulta. Antes de confirmar a publicação, o SQL confere se saldos, entradas, saídas e posições fecham; se não fecharem, a transação é desfeita. |

### Serviços do Docker Compose

| Serviço | Papel |
| --- | --- |
| `postgres` | PostgreSQL 17.7 com dois bancos separados: `prefect` (metadados do orquestrador) e `analitico` (Bronze, Silver e Gold). O volume `dados_postgres` preserva os dados entre reinicializações. A porta fica só na rede interna. |
| `prefect` | Servidor, API e interface web do Prefect, publicados em `127.0.0.1:4201`. |
| `orquestrador` | Executa `pipeline.orquestracao`, que registra o deployment `indicadores-mensais` com `serve` e atende às execuções agendadas. Lê os CSVs montados em modo somente leitura. |
| `painel` | API FastAPI servida pelo Uvicorn, publicada em `127.0.0.1:8501`. Consulta apenas a Gold. |
| `carga` | Serviço manual (perfil `manual`) que reutiliza o mesmo código para carga avulsa e para rodar os testes, sem criar outro agendamento. |

Na inicialização, o Compose espera o PostgreSQL ficar saudável antes de subir o Prefect e o painel, e o orquestrador espera a API do Prefect responder. Por isso o painel pode estar no ar enquanto ainda aguarda a primeira publicação.

O nome técnico do flow, `produtividade-setorial`, e o do deployment, `indicadores-mensais`, vêm da primeira versão do projeto, que contava a produtividade dos setores. Eles foram mantidos para preservar o agendamento já registrado; a finalidade atual é acompanhar tramitação e prazos.

## 4. Ferramentas e justificativas

| Ferramenta | Por que foi escolhida |
| --- | --- |
| Python 3.12 | O mesmo código lê os CSVs, valida as sequências e define as tarefas do Prefect. Isso permite testar as regras sem depender do agendamento. |
| Prefect 3.7.6 | Orquestrador estudado na disciplina. O método `serve` registra o deployment e atende às execuções no próprio contêiner, sem work pool nem worker separado. A interface reúne agendamento, estados, tentativas e logs. |
| PostgreSQL 17.7 | Transações garantem que Silver e Gold sejam publicadas juntas. Funções de janela (`lead`, `first_value`) reconstroem os intervalos entre movimentações. O bloqueio consultivo (`pg_try_advisory_lock`) impede duas cargas simultâneas. |
| asyncpg | Mantém uma única conexão durante toda a carga, o que segura o bloqueio, e copia os registros para a Silver em lote (`copy_records_to_table`). |
| Docker Compose | Define imagens com versões fixas, rede, volume e ordem de inicialização em um arquivo. O clone já traz os dados, e não é preciso instalar Python. |
| FastAPI e Uvicorn | Já vêm na imagem do Prefect. Reutilizá-la evita manter uma segunda imagem só para o painel. |
| HTML, CSS e JavaScript | O painel mostra quatro abas e permite clicar em um número para ver os processos que o compõem, sem instalar uma ferramenta de BI. |
| unittest | Biblioteca padrão do Python, sem dependência extra. A suíte tem 37 testes. |

**Por que Prefect e não Airflow.** Os dois atendem ao agendamento e à repetição de tarefas. Neste fluxo local e pequeno, o Prefect permite chamar funções Python em sequência, compartilhar a mesma conexão com o banco e passar os dados validados em memória entre as tarefas. No Airflow, cada tarefa roda isolada; seria preciso transmitir o ID da fotografia entre elas e reabrir as conexões, além de subir scheduler, webserver e banco de metadados próprios. Uma equipe que já opere Airflow poderia preferir essa alternativa.

**Por que não MLflow.** O projeto calcula indicadores por regras determinísticas. Não há treinamento nem comparação de modelos que justifique o MLflow, que é opcional no enunciado.

## 5. Requisitos mínimos do pipeline

Cada requisito da seção 5 do enunciado tem uma implementação no código e uma forma de comprovar.

| Requisito | Como foi implementado | Como comprovar |
| --- | --- | --- |
| Agendamento | O deployment `indicadores-mensais` roda o flow a cada 60 segundos, com no máximo uma execução por vez: `serve(name="indicadores-mensais", interval=60, limit=1)` em [orquestracao.py](pipeline/orquestracao.py). É registrado automaticamente quando o Compose sobe. | No Prefect, em **Deployments**, ver o intervalo; em **Runs**, ver execuções automáticas sucessivas. |
| Resiliência | A tarefa de leitura tem `retries=2` e `retry_delay_seconds=15`, com uma condição que só repete quando falta um arquivo (`FileNotFoundError`). Erros de conteúdo falham na hora, sem repetição, porque esperar não os corrige. Uma falha na publicação desfaz a transação e mantém a última Gold válida. | Experimento da [seção 8](#8-testes-recuperação-e-conferência): começar com dois arquivos, ver `Retry 1/2`, entregar o terceiro e ver a mesma execução terminar em **Completed** com `tentativa=2/3`. |
| Idempotência | A Bronze não duplica arquivos (chave SHA-256) nem fotografias (índice único). Silver e Gold são reconstruídas por inteiro dentro de uma transação. O mesmo conjunto de arquivos e corte produz sempre o mesmo resultado. | Duas execuções seguidas mostram nos logs a mesma fotografia e os mesmos volumes (655 processos, 1.883 atos, 5.621 movimentos, 4.351 posições mensais). O teste `test_reexecucao_correcao_rollback` compara as linhas publicadas. |
| Modularidade | Cinco tarefas com responsabilidades separadas. Leitura e carga em [carga.py](pipeline/carga.py), validação em [estados.py](pipeline/estados.py), regras de prazo e camadas em SQL ([infra/postgres](infra/postgres), [pipeline/sql](pipeline/sql)), orquestração em [orquestracao.py](pipeline/orquestracao.py). As regras são testadas sem o Prefect. | Ver as cinco tarefas no grafo da execução no Prefect e a suíte de testes. |
| Persistência | PostgreSQL com o volume nomeado `dados_postgres`. Os resultados ficam nos esquemas `bronze`, `silver` e `gold` do banco `analitico`. | `docker compose down` seguido de `docker compose up -d --wait`: o painel volta com os mesmos dados antes da próxima carga. |
| Observabilidade | Interface do Prefect com estados, duração e tentativas de cada tarefa. Com `log_prints=True`, os logs mostram corte, tentativa, linhas lidas, fotografia, volumes publicados, registros excluídos e duração. | Abrir uma execução em **Runs** e ler os logs, ou `docker compose logs --tail 60 orquestrador`. |

## 6. Decisões técnicas

1. **Prefect com `serve`, em vez de work pool e worker.** O fluxo roda em um único contêiner local. O `serve` registra o deployment e executa as corridas no mesmo processo, o que dispensa configurar pool e worker. O custo é que o orquestrador precisa estar no ar para atender às execuções.
2. **Intervalo de 60 segundos com limite de uma execução.** O intervalo curto existe para demonstrar reexecução durante a apresentação; o mês analisado vem do corte configurado, não da data do computador. O `limit=1` impede que o agendamento sobreponha execuções.
3. **Bloqueio consultivo no PostgreSQL.** Uma carga manual (serviço `carga`) não passa pelo limite do deployment. Por isso a Bronze obtém `pg_try_advisory_lock` antes de gravar; se outra sessão já detém o bloqueio, a nova carga falha antes de publicar.
4. **Bronze por hash, mas recálculo sempre.** O hash identifica o conteúdo recebido, mas a carga não pula arquivos já vistos. Se uma carga gravasse a Bronze e falhasse na publicação, pular a próxima tentativa impediria que os dados chegassem ao painel. Por isso a carga reutiliza a fotografia e recalcula Silver e Gold.
5. **Reconstruir Silver e Gold inteiras, em vez de carga incremental.** Com 655 processos, reconstruir é simples e rápido, e remove grupos que deixaram de existir. Se o único processo de um tema mudar de classificação, a contagem antiga precisa sumir; uma estratégia incremental teria de localizar e corrigir esses grupos.
6. **Duas transações.** A primeira confirma a Bronze antes da validação, para que um lote rejeitado fique guardado para investigação. A segunda publica Silver e Gold juntas e só confirma se as conferências de saldo passarem; qualquer falha reverte as duas camadas.
7. **Repetir apenas a leitura, e apenas para arquivo ausente.** Um arquivo atrasado pode chegar durante a espera; uma sequência de estados inválida não se corrige sozinha. A condição de repetição distingue os dois casos.
8. **Dois bancos na mesma instância PostgreSQL.** O banco `prefect` guarda metadados administrados pelo servidor; o `analitico` reúne as três camadas, permitindo consultas e transações entre elas. Os bancos têm donos distintos. A separação é lógica: eles compartilham CPU, memória e disponibilidade.
9. **CSV como fonte, em vez de conexão direta.** Os arquivos permitem repetir a análise com entradas conhecidas e sem credenciais institucionais. Uma integração real exigiria uma visão consistente das três fontes no mesmo instante, porque exportações em momentos diferentes podem trazer uma movimentação sem o ato correspondente.
10. **Validar a trajetória antes de calcular.** Cada processo precisa seguir as [transições permitidas](dados/referencia/transicoes.md), e os marcos de cadastro, distribuição e conclusão do histórico precisam corresponder a atos bem-sucedidos na auditoria (mesmo processo, ação, instante e unidade). Cópias idênticas são descartadas e IDs repetidos com conteúdo diferente rejeitam o lote.

## 7. Como executar do zero

**Pré-requisitos:** Git e Docker com Compose v2 (com suporte a `--wait`). A primeira execução baixa as imagens. Não é preciso instalar Python, criar tabelas nem cadastrar o flow manualmente.

```sh
git clone https://github.com/christianocarrilho/atv-final-medalhao.git
cd atv-final-medalhao
docker compose up -d --wait
docker compose ps
```

O `docker compose ps` deve listar `postgres`, `prefect`, `orquestrador` e `painel`.

1. **Acompanhe a orquestração.** Abra o Prefect em <http://127.0.0.1:4201>. Em **Deployments**, localize `produtividade-setorial / indicadores-mensais`. Em **Runs**, aguarde a primeira execução chegar a **Completed**; ela pode começar cerca de um minuto após a inicialização.
2. **Confira os logs.** Rode `docker compose logs --tail 60 orquestrador`. Uma carga bem-sucedida mostra 655 processos, 1.883 atos de auditoria, 5.621 movimentos e 4.351 posições mensais. Duas execuções com os mesmos arquivos mostram a mesma fotografia.
3. **Abra o painel.** Acesse <http://127.0.0.1:8501>. Ele espera a primeira publicação automaticamente. Em dezembro, a Visão geral deve mostrar 27 pendências. Recarregue a página após novas publicações.
4. **Encerre.** Use `docker compose down`. O volume do PostgreSQL permanece para o próximo início.

Se uma porta estiver ocupada, crie um arquivo `.env` na raiz com `PORTA_PREFECT=14201` e/ou `PORTA_PAINEL=18501`, uma por linha, e repita o `docker compose up -d --wait`. As credenciais do Compose servem apenas para a demonstração local: o banco fica na rede interna e as interfaces são publicadas só em `127.0.0.1`.

| Variável (`.env`) | Padrão | Uso |
| --- | --- | --- |
| `PASTA_DADOS` | `dados/demo_v2` | Pasta com os três CSVs. Use `dados/referencia` para a amostra pequena de 14 processos. |
| `CORTE_DADOS` | `2026-12-21T12:00:00-04:00` | Instante de corte, obrigatoriamente com fuso. |
| `PORTA_PREFECT` / `PORTA_PAINEL` | `4201` / `8501` | Portas locais das interfaces. |

## 8. Testes, recuperação e conferência

### Testes automatizados

A [suíte](tests) tem 37 testes e usa o banco do Compose. Aguarde a execução em curso terminar e pare o agendamento antes, para que os testes não disputem o bloqueio:

```sh
docker compose stop orquestrador
docker compose run --rm carga python -m unittest discover -s tests -v
docker compose up -d orquestrador
```

Os testes cobrem a leitura e a validação das fontes, as transições de estado, os limites de cada prazo, os cálculos mensais, a reexecução sem duplicar, a exclusão mútua entre cargas e a reversão quando a publicação falha no meio. A amostra de [14 processos](dados/referencia) tem um [gabarito calculado à mão](dados/referencia/resultados-esperados.md): em dezembro, 12 pendências e 3 de 7 atos finais pontuais.

### Experimento de resiliência

Este ensaio mostra a repetição automática da leitura. Use dois terminais na raiz do clone. No primeiro, prepare uma pasta com só dois dos três arquivos:

```sh
mkdir -p dados/teste_atraso
cp dados/demo_v2/processos.csv dados/teste_atraso/
cp dados/demo_v2/eventos_auditoria.csv dados/teste_atraso/
docker compose stop orquestrador
docker compose run --rm -e PASTA_DADOS=dados/teste_atraso orquestrador \
  python -c "import asyncio; from pipeline.orquestracao import produtividade_setorial as f; asyncio.run(f())"
```

Quando aparecer `Retry 1/2`, entregue o arquivo que faltava no segundo terminal:

```sh
cp dados/demo_v2/eventos_processo.csv dados/teste_atraso/
```

A mesma execução deve registrar `tentativa=2/3`, o resumo da Gold e terminar em **Completed**. Depois, retome o agendamento com `docker compose up -d orquestrador`. Para repetir o ensaio, use uma pasta nova e vazia.

### Conferência independente no banco

Com a demonstração publicada, este SQL confere a análise das urgências:

```sh
docker compose exec -T postgres psql -U analitico -d analitico <<'SQL'
SELECT modalidade, count(*) AS avaliados,
       count(*) FILTER (WHERE distribuicao_pontual) AS distribuidos_em_48h,
       count(*) FILTER (WHERE NOT ato_final_pontual) AS atrasados,
       count(*) FILTER (WHERE NOT ato_final_pontual AND saldo_na_revisao < interval '0') AS chegaram_vencidos,
       count(*) FILTER (WHERE NOT ato_final_pontual AND estado_no_vencimento = 'EM_REVISAO') AS venceram_em_revisao
FROM gold.processos_mensais
WHERE mes = DATE '2026-12-01' AND ato_final_pontual IS NOT NULL
GROUP BY modalidade;
SQL
```

Para os urgentes, o resultado esperado é 92 avaliados, 92 distribuídos em 48 horas, 42 atrasados, 28 que chegaram vencidos à revisão e 14 que venceram durante a revisão. A Gold tem uma linha por processo e mês; não some posições de meses diferentes. No cenário completo, 655 cadastros − 601 conclusões − 27 devoluções = 27 pendências.

## 9. Fontes de dados e regras de cálculo

| Arquivo | Uma linha por | Uso |
| --- | --- | --- |
| `processos.csv` | processo | Tema, data e hora de recebimento, modalidade (regular ou urgente) e duração do prazo. O ID liga os três arquivos. |
| `eventos_auditoria.csv` | tentativa de ato | Ação, resultado e setor executor. Só ações elegíveis bem-sucedidas contam como atividade. |
| `eventos_processo.csv` | movimentação | Sequência, instante, estado anterior e novo, setores de origem e destino. Determina a etapa e o responsável em cada corte. |

O formato completo está no [contrato](dados/referencia/contrato.md). As regras são simplificações acadêmicas: não há feriados, suspensões, prorrogações nem reaberturas.

- **Triagem:** a decisão de aceitar ou devolver vence no fim do segundo dia civil após o recebimento.
- **Distribuição:** 48 horas exatas desde o recebimento. O aceite não reinicia a contagem.
- **Ato final setorial:** no regular, vence às 23h59min59s do último dia do prazo; no urgente, conta minutos exatos desde o recebimento. O envio ao Gabinete encerra esse prazo. Um ato no instante exato do vencimento é pontual.
- **Taxas mensais:** atos pontuais divididos pelos atos avaliáveis no mês do ato. Sem denominador, o painel mostra "Sem dados".
- **Saldo na revisão:** vencimento menos o instante da primeira submissão à revisão. Saldo negativo significa que o processo chegou à revisão já vencido.
- **Tempos:** a idade conta desde o cadastro; a permanência, desde a entrada na etapa. Mediana e P90 são calculados separadamente para passagens abertas e encerradas. Os tempos são corridos e não medem horas trabalhadas.

## 10. Resultados: como ler o painel

Selecione dezembro de 2026, sem filtros. Os números clicáveis abrem os processos do recorte, e cada ID abre a trajetória até o corte.

| Pergunta | Onde conferir e o que se observa | Decisão que os dados apoiam |
| --- | --- | --- |
| As pendências aumentaram em todos os setores? | **Visão geral.** Havia 24 pendências; entraram 39, foram concluídas 36 e não houve devolução, totalizando 27. O Setor Alfa passou de 8 para 12, o Beta manteve 10 e o Gama caiu de 6 para 5. Dos 12 do Alfa, 5 já estão no Gabinete. | Começar pelo Setor Alfa e verificar onde as demandas estão agora, pois origem e responsável podem ser diferentes. |
| A maior fila é também a que mais cresce? | **Fluxo e gargalos.** Na elaboração setorial, 14 anteriores + 40 entradas − 40 saídas = 14. Na elaboração no Gabinete, 1 + 39 − 35 = 5. | Acompanhar a permanência dos cinco casos no Gabinete. Uma fila grande, por si só, não demonstra lentidão. |
| Distribuir em 48 horas protege as urgências? | **Prazos e urgências → Urgente.** No acumulado, os 92 urgentes avaliados foram distribuídos em até 48 horas, mas 42 atrasaram o envio. Desses, 28 chegaram vencidos à revisão e 14 venceram durante a revisão. | Verificar o saldo antes da submissão à revisão e priorizar urgentes durante a elaboração. |
| Dois atrasos pedem a mesma intervenção? | Na linha mensal de urgentes, abra os **2 atrasados**. D0633 entrou em revisão dois minutos depois de vencer. D0632 entrou com 17 minutos de saldo, a revisão levou 29 e o envio atrasou 12 minutos. | Para D0633, investigar o que aconteceu antes da revisão. Para D0632, examinar a margem deixada para revisar. |
| O que merece atenção agora? | **Processos para acompanhamento.** Filtre Pendentes e Urgente. D0646 está em elaboração no Setor Beta, com 5h15 até o vencimento às 17h15. | Combinar com o Setor Beta uma previsão de envio que deixe tempo para a revisão. |

No mês parcial, houve 35 atos finais pontuais em 39 (31 de 33 regulares e 4 de 6 urgentes). Seis urgências são uma base pequena para generalizar, por isso o painel oferece também o acumulado.

## 11. Limites e evolução

- Os dados são sintéticos, e o gerador produz por construção as diferenças entre setores. O exercício testa se o pipeline recupera essas diferenças, não mede a realidade da PGE/MS nem prova causalidade.
- O projeto não mede produtividade individual, complexidade ou qualidade dos pareceres.
- Não há suspensões nem diligências. Um tempo líquido, como pede a regra de negócio do sistema real, exigiria esses eventos.
- Parte dos recortes do painel, como o acumulado, é montada no navegador sobre a posição do mês selecionado.
- O repositório mantém a primeira versão de duas fontes (`dados/demo`, [validacao.py](pipeline/validacao.py), [pipeline/sql/gold.sql](pipeline/sql/gold.sql)) para testes de regressão, acessível por `docker compose run --rm carga python -m pipeline.carga --legado dados`. O agendamento sempre usa as três fontes.
- Para uso institucional seria preciso validar o contrato com o sistema de origem e definir permissões, periodicidade e critérios de atualização.

## 12. Pitch em vídeo

**Link:** _a preencher após a gravação_.

**Acesso:** _a preencher (por exemplo, YouTube não listado, aberto sem login)_.

O vídeo, de 5 a 10 minutos, apresenta o problema, a arquitetura, as principais decisões técnicas e o pipeline rodando: agendamento, reexecução sem duplicar, painel e recuperação de um arquivo atrasado.

## Estrutura do repositório

```text
compose.yaml              serviços, volume e ordem de inicialização
pipeline/orquestracao.py  flow, tarefas, retry e agendamento do Prefect
pipeline/carga.py         leitura, Bronze, publicação de Silver e Gold
pipeline/estados.py       validação das três fontes e das transições
pipeline/sql/gold_v2.sql  cálculo da Gold e conferências de saldo
infra/postgres/           criação dos bancos e esquemas bronze, silver, gold e prazos
painel/                   API FastAPI e página do painel
dados/demo_v2/            demonstração: 655 processos, 12 meses
dados/referencia/         amostra de 14 processos, contrato, transições e gabarito
dados/gerar_demo.py       gerador determinístico da demonstração
tests/                    37 testes automatizados
docs/documentacao.pdf     versão em PDF da documentação
```
