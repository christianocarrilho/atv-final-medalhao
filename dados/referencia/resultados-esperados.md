# Gabarito manual · estados e prazos

Referência para revisar os [três CSVs](contrato.md) antes de implementar a carga. Aplicar a [tabela de transições](transicoes.md). Datas de 2026, salvo indicação. Horário local de Campo Grande. **Corte em 21/12/2026 às 12h**, inclusive. Dezembro é parcial.

## 1. Conferência das fontes

| Fonte | Linhas sem cabeçalho | Cópias | Ignoradas | Utilizadas |
| --- | ---: | ---: | ---: | ---: |
| Processos | 14 | 0 | 0 | 14 |
| Auditoria | 28 | 1 | 2 | 25 |
| Movimentos | 57 | 1 | 0 | 56 |

A auditoria contém 14 cadastros, 10 distribuições e 1 conclusão. A cópia 10509 não dobra a conclusão. As tentativas 19001 e 19002 estão negadas. O evento 305 é um reenvio duplicado. Após remover a cópia, há 56 movimentos, dos quais 55 iniciam um estado, incluindo os dois terminais. O reenvio restante não cria um segundo intervalo de revisão.

## 2. Posição individual no corte

Tempo em etapa em horas, minutos e segundos, sem arredondamento. Nas baixas a unidade indica quem encerrou. O prazo civil da coluna de vencimento termina às 23:59:59. O resultado setorial considera o ato final quando existente e o corte nos demais casos.

| ID | Origem | Unidade | Estado | Tempo na etapa | Vencimento setorial | Resultado setorial |
| --- | --- | --- | --- | ---: | --- | --- |
| P01 | A | A | Em elaboração | 287:45:00 | 06/01/2027 | No prazo |
| P02 | A | G | Encaminhado ao Gabinete | 330:00:00 | 07/12 15:35 | Encerrado com 2h25 de atraso |
| P03 | A | G | Encaminhado ao Gabinete | 36:00:01 | 19/12 | Encerrado no limite exato |
| P04 | A | G | Encaminhado ao Gabinete | 36:00:00 | 19/12 | Encerrado 1 segundo depois |
| P05 | B | G | Concluído | — | 16/12 | Encerrado no prazo em 15/12 |
| P06 | B | G | Encaminhado ao Gabinete | 96:00:00 | 16/12 | Encerrado com 12h00min01s de atraso |
| P07 | B | B | Devolvido | — | Não aplicável após devolução | Fora da taxa de entrega |
| P08 | B | B | Aceito | 02:00:00 | 21/12 15:00 | Urgente, restam 3h |
| P09 | C | C | Recebido | 76:00:00 | 02/01/2027 | No prazo setorial, triagem vencida |
| P10 | C | C | Em revisão | 72:00:00 | 22/12 | Crítico a vencer, resta 1 dia civil |
| P11 | C | G | Encaminhado ao Gabinete | 02:00:00 | 19/12 | Encerrado com 34h00min01s de atraso |
| P12 | C | C | Recebido | 01:00:00 | 21/12 10:30 | Urgente vencido há 1h30 |
| P13 | C | C | Em elaboração | 484:00:00 | Não avaliável | Fonte não garante prazo simples |
| P14 | B | G | Encaminhado ao Gabinete | 00:00:00 | 21/12 12:00 | Encerrado no limite exato |

**Conferência de saldos.** Dos 14 processos, 12 permanecem abertos. Seis aguardam no Gabinete com o prazo setorial já encerrado. Nos outros seis, P01 e P09 estão no prazo regular, P10 é crítico a vencer, P08 é urgente a vencer, P12 é urgente vencido e P13 é não avaliável. P09 tem atraso de triagem e P12 tem atraso do processo. São indicadores distintos.

## 3. Visão geral e atividade

Em 30/11, apenas P05 e P13 existem no histórico. P05 está em elaboração em B desde 17/11. P13 está aceito em C desde 30/11 às 09h, sem distribuição naquele corte. Não antecipar sua distribuição em 01/12.

| Origem | Saldo 30/11 | Cadastros dez. | Conclusões por origem | Devoluções | Pendentes 21/12 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 0 | 4 | 0 | 0 | 4 |
| B | 1 | 4 | 1 | 1 | 3 |
| C | 1 | 4 | 0 | 0 | 5 |
| Total | 2 | 12 | 1 | 1 | 12 |

O saldo institucional fecha em 2 + 12 − 1 − 1 = 12. Por **responsável atual**, A tem 1, B tem 1, C tem 4 e G tem 6. Por idade desde o cadastro, 0–7 dias tem 4 (P08, P09, P12, P14), 8–15 tem 5 (P01, P02, P03, P04, P10), 16–30 tem 3 (P06, P11, P13). Acima de 30 não há pendências.

| Mês | Executor | Cadastros | Distribuições setoriais | Conclusões | Conflitos |
| --- | --- | ---: | ---: | ---: | ---: |
| Nov | B | 1 | 1 | 0 | 0 |
| Nov | C | 1 | 0 | 0 | 0 |
| Dez | A | 4 | 4 | 0 | 0 |
| Dez | B | 4 | 2 | 0 | 0 |
| Dez | C | 4 | 3 | 0 | 0 |
| Dez | G | 0 | 0 | 1 | 0 |

A única conclusão por tema é LICITACOES, executor G em dezembro, P05 de origem B. O envio setorial aconteceu em 15/12 às 09h. A conclusão de 21/12 não altera a pontualidade do envio.

## 4. Fluxo e permanência

| Etapa | Saldo 30/11 | Entradas dez. | Saídas dez. | Em aberto | IDs ativos |
| --- | ---: | ---: | ---: | ---: | --- |
| Recebido | 0 | 12 | 10 | 2 | P09, P12 |
| Aceito | 1 | 9 | 9 | 1 | P08 |
| Em elaboração | 1 | 9 | 8 | 2 | P01, P13 |
| Em revisão | 0 | 8 | 7 | 1 | P10 |
| Encaminhado ao Gabinete | 0 | 7 | 1 | 6 | P02, P03, P04, P06, P11, P14 |
| Em elaboração no Gabinete | 0 | 1 | 1 | 0 | — |
| Em revisão no Gabinete | 0 | 1 | 1 | 0 | — |
| Assinado pelo Gabinete | 0 | 1 | 1 | 0 | — |

Cada linha satisfaz saldo anterior + entradas − saídas = saldo atual. Não somar entradas de etapas como processos únicos. A devolução de P07 integra as saídas de Recebido. O ato final de P14 já aparece em G no corte.

**Revisão setorial encerrada em dezembro.** Durações ordenadas em horas, minutos e segundos. P02 01:00:00, P14 04:00:00, P11 22:00:00, P06 48:00:00, P03 61:44:59, P04 61:45:00, P05 120:00:00. Total 318:29:59. Média de 45:29:59,857, mediana de 48h. P90 contínuo por interpolação linear na posição 1 + 0,9 × (7 − 1) = 6,4. Resultado 61h45 + 0,4 × (120h − 61h45) = 85h03. A revisão aberta de P10 tem 72h e fica fora desses cálculos. O reenvio do P03 não reinicia a etapa.

**Matriz tema × etapa.** Das seis pendências em Encaminhado ao Gabinete, três são SERVIDORES (P03, P04, P14), duas LICITACOES (P06, P11) e uma CONVENIOS (P02). A lista de ativos acima permite conferir os demais cruzamentos.

## 5. Pontualidade por ato realizado em dezembro

| Relógio | No prazo / avaliáveis | Taxa | Evidência |
| --- | --- | ---: | --- |
| Triagem | 9/10 | 90% | Nove aceites pontuais. P07 devolvido fora do prazo. P09 e P12 aguardam decisão |
| Distribuição em 48h | 7/8 | 87,5% | Nove distribuições setoriais. P06 sem hora é excluído. P01 atrasado 2h |
| Ato final setorial | 3/7 | 42,86% | P03, P05 e P14 tempestivos. P02, P04, P06 e P11 atrasados |
| Ato final regular | 2/5 | 40% | P03 e P05 tempestivos |
| Ato final urgente | 1/2 | 50% | P14 tempestivo, P02 atrasado |
| Distribuídos com prazo do processo já vencido | 1/8 | 12,5% | P02. Excluir somente P13 porque o prazo setorial não é avaliável |

**Atenção ao denominador da última linha.** A falta da hora de recebimento de P06 impede medir o consumo exato, mas seu vencimento civil é conhecido. Logo, a comparação da distribuição com o vencimento civil deve incluí-lo. Para esse indicador, usar P01, P02, P03, P04, P06, P10, P11 e P14. Apenas o consumo percentual exige a hora real.

Por executor do ato final, A tem 1/3, B tem 2/3, C tem 0/1. G não pratica esse ato setorial e deve mostrar “Sem dados”. As taxas são mensais por data de realização. P05 foi distribuído em novembro, mas seu ato final foi em dezembro.

### Exemplos de cálculo

- **P01** — Recebimento em 07/12 às 10h15. Triagem vence em 09/12 às 23h59min59s. Aceite às 12h é tempestivo. Distribuição vence em 09/12 às 10h15 e ocorre às 12h15. Foram 50h desde o recebimento e somente 15 minutos desde o aceite.
- **P02** — 10h15 + 320 minutos = 15h35. Às 16h foram consumidos 345/320 = 107,8125% do prazo. Cumpriu as 48h, mas chegou à elaboração 25 minutos depois do vencimento. Às 17h entrou na revisão com saldo de −85 minutos.
- **P03 e P04** — Duração ajustada para 12 dias a partir de 07/12. P03 enviado em 19/12 às 23h59min59s. P04 enviado em 20/12 às 00h. Um segundo muda a classificação.
- **P06 e P11** — P06 entrou na revisão com 35h59min59s de saldo e venceu nessa etapa. P11 entrou na revisão 12h00min01s depois do vencimento, ocorrido em elaboração. Ambos saíram atrasados.
- **P08** — Recebido às 09h, cadastrado às 09h30. Restam três horas do prazo de seis horas ao meio-dia. A distribuição vence em 23/12 às 09h.
- **P12** — Venceu às 10h30, antes do cadastro às 11h. Estado no vencimento desconhecido. Não atribuir o atraso à fila de recebidos.
- **P14** — 60/360 = 16,67% consumidos até a distribuição. Entrou na revisão com 240 minutos disponíveis. O envio às 12h é pontual.

### Atraso e urgência no corte

Dos quatro urgentes, dois encerraram o prazo setorial (P02, P14) e dois seguem ativos sem distribuição (P08, P12). Um está vencido e um a vencer. Dos cinco processos que ultrapassaram o prazo setorial até o corte, P02 estava Aceito no vencimento, P04 e P06 em revisão, P11 em elaboração e P12 sem histórico. O total inclui encerrados com atraso e o caso aberto vencido, apresentados separadamente no painel.

Saldos na primeira revisão regular de dezembro, em ordem crescente, são −12:00:01, 35:59:59, 61:44:59, 61:44:59, 107:59:59 e 158:59:59. Mediana 61:44:59. Nos urgentes, −85 e +240 minutos, mediana +77min30s. Dois dos oito processos chegaram vencidos à revisão (P02 e P11).

## 6. Testes por variação controlada

Aplicar um caso por vez em cópia descartável. A referência válida permanece intacta.

| Variação | Resultado a exigir |
| --- | --- |
| P06, 15 dias desde 01/12. Mover o ato 605 para 16/12 às 23:59:59 e depois para 17/12 às 00h | Pontual no primeiro teste e atrasado por um segundo no segundo |
| P05, 30 dias desde 16/11. Usar só o histórico até o ato 505 e o cadastro e distribuição na auditoria. Mover 505 para 16/12 às 23:59:59 e depois para 17/12 às 00h | Pontual no primeiro teste e atrasado por um segundo no segundo. Permanece pendente em G nos dois testes |
| Repetir os três arquivos no mesmo corte | Mesma fotografia e mesmas linhas em todas as saídas |
| Consultar P05 em 15/12 às 08:59:59 e às 09:00:00 | Em revisão em B, depois encaminhado a G. O prazo setorial termina na segunda consulta |
| Repetir o ID 305 alterando o instante da cópia | Rejeitar conflito de conteúdo |
| Alterar o destino do evento 103 para EM_REVISAO | Rejeitar salto de ACEITO direto para revisão |
| Excluir apenas o reenvio de P03 e renumerar a sequência posterior | Nova fotografia, mesma duração e contagens da revisão |
| Alterar o tema de P05 para LGPD | Substituir a única linha de conclusões por tema. Não manter o grupo LICITACOES |
| Remover a hora de P08 e marcar hora_conhecida = 0 | Não avaliar as 48h nem a urgência. Manter o prazo civil de triagem |
| Omitir o terceiro arquivo no modo de demonstração | Repetir a leitura conforme configurado. Não usar a amostra legada automaticamente |
| Interromper a publicação entre tabelas Gold | A Silver e todas as tabelas Gold permanecem com a última publicação completa |
