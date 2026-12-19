# Conferência da amostra pequena de testes

Referência calculada à mão para [processos.csv](processos.csv) e [eventos_auditoria.csv](eventos_auditoria.csv). Os dois arquivos formam uma única fotografia sintética de novembro e dezembro de 2026, com corte em 16/12 às 10h de Campo Grande. Dezembro é parcial.

## 1. Resumo mensal por setor

Resultado esperado de `gold.produtividade_setor_mensal`. Cada célula conta processos distintos para uma ação no mês local e no setor executor.

| Mês | Setor | Cadastrados | Distribuídos | Concluídos | Com conflito |
| --- | --- | ---: | ---: | ---: | ---: |
| 2026-11 | A | 5 | 4 | 2 | 1 |
| 2026-11 | B | 1 | 0 | 0 | 0 |
| 2026-12 | A | 4 | 3 | 3 | 1 |
| 2026-12 | B | 0 | 0 | 2 | 0 |

## 2. Conclusões por tema

Resultado esperado de `gold.concluidos_tema_mensal`. O setor B em novembro não tem linha nesta tabela, pois não concluiu processos.

| Mês | Setor | Tema | Concluídos |
| --- | --- | --- | ---: |
| 2026-11 | A | CONVENIOS | 1 |
| 2026-11 | A | SERVIDORES | 1 |
| 2026-12 | A | LGPD | 1 |
| 2026-12 | A | SERVIDORES | 2 |
| 2026-12 | B | CONVENIOS | 1 |
| 2026-12 | B | LICITACOES | 1 |

## Como conferir os números

| Mês e setor | Cadastros | Distribuições | Conclusões | Conflitos |
| --- | --- | --- | --- | --- |
| Nov · A | P01, P02, P03, P04, P05 | P01, P02, P03, P05 | P02, P03 | P04 |
| Nov · B | P06 | — | — | — |
| Dez · A | P07, P08, P09, P10 | P07, P08, P10 | P05, P07, P10 | P09 |
| Dez · B | — | — | P01, P08 | — |

Nesta amostra há 10 cadastros, 7 distribuições, 7 conclusões e 2 registros de conflito. As 7 conclusões se repartem em 2 em novembro e 5 em dezembro. Em dezembro, A conclui dois processos de SERVIDORES (P05 e P07) e um de LGPD (P10). O total de cada mês e setor deve fechar com o detalhamento por tema.

## Exemplos para conferir a contagem

Os setores A e B, os processos e os eventos são fictícios.

- **P01 e P08** — A distribuiu os dois processos e B os concluiu. A mudança de setor não gera um novo cadastro.
- **P02, P03, P05, P07 e P10** — A distribuiu e concluiu esses processos. P05 foi distribuído em novembro e concluído em dezembro.
- **P04 e P09** — A registrou um conflito de competência em cada processo. Não há distribuição nem conclusão desses processos na amostra.
- **P06** — O evento 117 registra o cadastro em B em 01/12 às 02h UTC, equivalente a 30/11 às 22h em Campo Grande. Ele conta em novembro.

## Controles de qualidade

Das 35 linhas de eventos, 34 têm IDs distintos. A segunda ocorrência do ID 116 é uma cópia de exportação. Entre os 34 atos únicos, sete triagens e uma recusa de acesso ficam fora dos indicadores. Restam 26 atos dos quatro tipos medidos.

O evento 129 representa um acesso negado sem processo associado. O filtro de ações e resultados deve descartá-lo antes de validar a referência ao processo. Os [testes](../tests/test_carga.py) também verificam o descarte de um cadastro sem sucesso e a contagem de uma distribuição repetida com outro ID.
