# Processos jurídicos · tramitação e prazos

**Onde agir hoje para encaminhar o parecer no prazo?** Uma das atribuições da [PGE/MS](https://www.pge.ms.gov.br/a-procuradoria-geral/) é prestar consultoria jurídica ao Poder Executivo estadual. O projeto simula o acompanhamento de consultas jurídicas até o envio do parecer ao Gabinete e a conclusão administrativa. O envio encerra o prazo do setor.

O cadastro informa o que chegou e o prazo, a auditoria identifica quem executou o ato e o histórico mostra por quais etapas o processo passou. O painel permite localizar pendências, acompanhar filas por unidade e identificar urgências que ainda podem ser atendidas.

Os dados são **inteiramente sintéticos**. No cenário de 2026, 92 processos urgentes chegaram ao ato final setorial. Todos os 92 foram distribuídos em até 48 horas. Mesmo assim, 42 tiveram entrega tardia e, desses, 28 já chegaram vencidos à revisão. A demonstração permite conferir esses dois prazos nos mesmos processos.

[Documentação em PDF](docs/documentacao.pdf) · Fontes, arquitetura, decisões técnicas, interpretação dos indicadores e execução do zero.

**Pitch em vídeo** — Gravação e link de acesso pendentes.

## Executar do zero

É preciso ter Docker com Compose v2 e suporte a `--wait`, além de acesso às imagens na primeira execução. Os três CSVs estão no repositório. Não é necessário instalar Python, criar tabelas ou cadastrar o fluxo manualmente.

```sh
git clone https://github.com/christianocarrilho/atv-final-medalhao.git
cd atv-final-medalhao
docker compose up -d --wait
docker compose ps
```

1. Abra o [Prefect](http://127.0.0.1:4201). Em **Deployments**, localize `produtividade-setorial / indicadores-mensais`. Em **Runs**, acompanhe a primeira execução até **Completed**. O agendamento roda a cada 60 segundos. O Compose aguarda a infraestrutura e a primeira carga pode começar um minuto depois.
2. Abra o [painel](http://127.0.0.1:8501). Ele aguarda a primeira publicação automaticamente. Após novas publicações, recarregue a página. O corte de demonstração é **21/12/2026 às 12h em Campo Grande**, mesmo que o pipeline rode em outra data. Dezembro é parcial.
3. Confira os registros com `docker compose logs --tail 60 orquestrador`. Duas execuções bem-sucedidas com os mesmos arquivos e corte devem mostrar a mesma fotografia, 655 processos, 1.883 atos, 5.621 movimentos e 4.351 posições mensais. Um processo pode aparecer em vários meses.

Se uma porta estiver ocupada, defina `PORTA_PREFECT=14201` e/ou `PORTA_PAINEL=18501` em linhas separadas de um arquivo `.env` na raiz, execute o Compose novamente e abra a porta escolhida em `127.0.0.1`. Para encerrar, use `docker compose down`. O volume persiste entre reinícios. As credenciais do Compose são exclusivas da demonstração local. O banco fica na rede interna e as interfaces são publicadas apenas no computador local.

## Como investigar um problema no painel

Comece em dezembro, sem filtros. Os números clicáveis abrem os processos do recorte. Selecione um ID para conferir a trajetória até o corte. **Voltar ao indicador** preserva os filtros. **Limpar filtros** restaura os totais do mês.

| Pergunta | Onde conferir e o que se observa | Decisão que os dados apoiam |
| --- | --- | --- |
| O saldo aumentou em todos os setores? | **Visão geral**. Havia 24 pendências. Entraram 39, foram concluídas 36 e não houve devolução. Das 27 restantes, o Setor Alfa tem 12 (+4), o Setor Beta tem 10 (estável) e o Setor Gama tem 5 (−1). | Começar pelo Setor Alfa e verificar a localização atual das demandas. Origem e responsável podem divergir. |
| A maior fila também é a que mais cresce? | **Fluxo e gargalos**. Em elaboração setorial, 14 anteriores + 40 entradas − 40 saídas = 14. Na elaboração no Gabinete, 1 + 39 − 35 = 5. | Conferir a permanência dos cinco casos no Gabinete e acompanhar se o crescimento persiste. Uma fila grande, por si só, não demonstra lentidão. |
| O cumprimento das 48 horas protege as urgências? | **Prazos e urgências → Urgente → Em que ponto investigar o atraso?** Na linha acumulada, 42 dos 92 atos finais avaliáveis atrasaram. Os 42 cumpriram as 48 horas. Desses, 28 chegaram vencidos à revisão e 14 venceram durante a revisão. | Verificar o saldo antes da submissão e a priorização dos urgentes durante a elaboração. O limite de distribuição pode superar toda a duração de uma urgência. |
| Dois atrasos pedem a mesma intervenção? | Na linha mensal de urgentes, abra os **2 atrasados**. D0633 entrou na revisão dois minutos depois de vencer. D0632 entrou com 17 minutos disponíveis e saiu 12 minutos atrasado. Ambos estavam no Gabinete no corte. | Para D0633, reconstruir o tempo anterior à revisão. Para D0632, examinar a margem de envio e a espera por revisão. O local do vencimento não comprova culpa. |
| O que merece atenção agora? | **Processos para acompanhamento**. Filtre Pendentes e Urgente. No corte, D0646 está em elaboração no Setor Beta e tem 5h15 disponíveis. | Conferir a previsão de submissão com o Setor Beta antes do vencimento às 17h15. O exemplo é uma fotografia histórica, sem alertas em tempo real. |

No mês parcial, houve **35 atos finais pontuais em 39**. Foram 31 de 33 regulares e 4 de 6 urgentes. A diferença justifica investigar casos, mas seis urgências são uma base pequena para generalizar. Os 69 atos finais atrasados acumulados até o corte incluem meses anteriores. Nenhum processo tinha prazo setorial ativo vencido naquele instante.

## Arquitetura e decisões

```text
Prefect · uma execução por vez, a cada 60 segundos
  1. Ler processos.csv + eventos_auditoria.csv + eventos_processo.csv
  2. Bronze → preservar os originais e identificar a fotografia
  3. Validar e deduplicar → cruzar auditoria e transições
  4. Publicar Silver e Gold na mesma transação PostgreSQL
  5. Resumir volumes, exclusões e duração nos logs

Gold → FastAPI em modo de leitura → painel no navegador
```

- **Prefect 3.7.6 e Python 3.12** permitem manter as cinco tarefas em Python e acompanhar cada execução na interface. O [fluxo](pipeline/orquestracao.py) usa `serve` com limite de uma execução. Um bloqueio no PostgreSQL protege contra carga manual simultânea. O intervalo curto serve para demonstrar reexecução durante a apresentação.
- **PostgreSQL 17.7** mantém dois bancos separados no mesmo serviço. O Prefect registra execuções em `prefect`. Os três esquemas analíticos ficam em `analitico`. Transações e consultas com funções de janela permitem publicar os resultados em conjunto e reconstruir intervalos.
- **Bronze** preserva os bytes por SHA-256. Os três hashes, a versão do contrato e o instante de corte identificam a [fotografia](infra/postgres/bronze.sql). A [carga](pipeline/carga.py) relê os originais do banco. Reprocessar reutiliza a fotografia. Uma correção em apenas uma fonte cria outra.
- **Silver** [valida as sequências e os setores](pipeline/estados.py), elimina cópias idênticas e rejeita IDs conflitantes. A [posição histórica](infra/postgres/silver.sql) inclui a entrada e exclui a saída. Um reenvio sem mudança de estado preserva o início da revisão. Os [prazos](infra/postgres/prazos.sql) usam o recebimento real e os atos conhecidos em cada corte.
- **Gold** reconstrói a [publicação completa](pipeline/sql/gold_v2.sql) porque o volume é pequeno. Isso remove grupos obsoletos após correções. A publicação confere saldos e posições antes de confirmar a transação. Uma falha mantém a última Silver e Gold válidas. A Bronze pode conservar a entrada rejeitada.
- **Docker Compose** sobe o ambiente com versões fixadas. O [painel](painel/app.py) reutiliza FastAPI e Uvicorn da imagem do Prefect. Consulta a Gold em leitura e apresenta os resultados sem outro banco ou serviço de gráficos.

## Dados e limites de interpretação

O [gerador determinístico](dados/gerar_demo.py) produz [12 meses de dados](dados/demo_v2) com os setores fictícios Alfa (A), Beta (B), Gama (C) e Gabinete (G). Os códigos dos CSVs permanecem nas tabelas. O painel apresenta os nomes. Para reproduzir os CSVs, execute opcionalmente `python3 dados/gerar_demo.py` na raiz com Python 3.12, fora do período de leitura. A espera para distribuição regular aumenta no Setor Alfa, fica aproximadamente estável no Setor Beta e diminui no Setor Gama por construção. O exercício testa se o pipeline recupera essas diferenças. Não há dados de produtividade individual, complexidade, pessoal disponível ou qualidade dos pareceres.

| Fonte | Unidade e uso |
| --- | --- |
| Processos | Um cadastro por ID com tema, recebimento, modalidade e duração confirmada. |
| Auditoria | Uma tentativa de ato. Somente ações elegíveis bem-sucedidas contam para a atividade do executor. |
| Movimentos | Um ato confirmado com sequência local, instante, estados e unidades. Determina a etapa e o responsável em cada corte. |

Consulte o [contrato](dados/referencia/contrato.md), as [transições](dados/referencia/transicoes.md) e o [gabarito manual de 14 casos](dados/referencia/resultados-esperados.md). As regras são simplificações acadêmicas. Não há feriados, suspensões, prorrogações ou reaberturas.

- A triagem vence no fim do segundo dia civil após o recebimento. A distribuição tem 48 horas exatas desde o recebimento. O aceite não reinicia a contagem.
- O prazo setorial regular termina às 23h59min59s do último dia civil confirmado. A urgência usa minutos exatos. Um ato no vencimento é pontual. O envio ao Gabinete encerra esse prazo e a conclusão posterior encerra a pendência administrativa. Devolução também baixa a pendência.
- A taxa mensal usa a data do ato e exclui casos não avaliáveis. Sem denominador, o painel mostra “Sem dados”. Na comparação por ato final, a distribuição do mesmo processo pode ter ocorrido em outro mês. Os recortes de atraso podem se sobrepor.
- A idade conta desde o cadastro. A permanência mede tempo corrido na etapa. A mediana separa a amostra ao meio e o P90 ajuda a examinar as esperas mais longas. Compare separadamente passagens encerradas e ainda abertas. Tempo decorrido não mede horas trabalhadas.

## Conferência independente

Para verificar a análise dos urgentes no último corte, execute na raiz do projeto com a demonstração publicada.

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

A Gold mantém uma linha por processo e mês até o corte, inclusive baixados. Não some posições de meses distintos. No cenário completo, 655 cadastros − 601 conclusões − 27 devoluções = 27 pendências.

### Testes e recuperação

Aguarde a execução atual terminar. Pare apenas o agendamento antes dos testes para não disputar o bloqueio. O comando manual usa a mesma lógica de carga e não gera uma execução no Prefect.

```sh
docker compose stop orquestrador
docker compose run --rm carga
docker compose run --rm carga python -m unittest discover -s tests -v
docker compose up -d orquestrador
```

A [suíte](tests) exercita a leitura, os limites de prazo, as transições, os cálculos mensais, a exclusão mútua e a reversão após falha entre gravações. A referência anterior de duas fontes permanece para regressão em modo explícito com `docker compose run --rm carga python -m pipeline.carga --legado dados`. O agendamento sempre exige as três fontes.

Para testar a amostra pequena, defina `PASTA_DADOS=dados/referencia` no arquivo `.env` e execute `docker compose up -d --wait`. Em dezembro, espere 12 pendências e 3 de 7 atos finais pontuais. Remova essa configuração e repita o comando para voltar a `dados/demo_v2`. O parâmetro `CORTE_DADOS` exige fuso e deve abranger o histórico inteiro. Mantenha as fontes estáveis durante a leitura.

Se faltar um CSV, a leitura tenta novamente até duas vezes com 15 segundos de intervalo. Corrija a disponibilidade do arquivo durante esse período para recuperar a mesma execução. Erros de conteúdo exigem correção da fonte e não geram repetição da validação. O ciclo seguinte faz uma nova leitura. Os logs registram tentativa, corte, fotografia, linhas lidas e publicadas, cópias, registros ignorados, exclusões e duração.
