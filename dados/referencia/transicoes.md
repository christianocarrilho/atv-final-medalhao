# Máquina de estados da amostra

Percurso acadêmico de parecer Normal com revisão e conclusão administrativa no Gabinete. S representa o mesmo setor de origem A, B ou C durante toda a fase setorial. G representa o Gabinete. Os códigos são próprios do exercício.

| Anterior | Ato | Novo | Setores | Efeito |
| --- | --- | --- | --- | --- |
| vazio | REGISTRAR_PROCESSO | RECEBIDO | vazio → S | Inclusão. A contagem de prazo tem base no recebimento real |
| RECEBIDO | ACEITAR | ACEITO | S → S | Encerra triagem. Não reinicia a distribuição |
| RECEBIDO | DEVOLVER | DEVOLVIDO | S → S | Encerra triagem e baixa a pendência sem conclusão |
| ACEITO | DISTRIBUIR_PROCESSO | EM_ELABORACAO | S → S | Encerra o relógio de 48 horas. Mede o saldo setorial |
| EM_ELABORACAO | SUBMETER | EM_REVISAO | S → S | Inicia revisão e afere o saldo disponível |
| EM_REVISAO | REENVIAR | EM_REVISAO | S → S | Atualiza a última movimentação, sem entrada ou saída de etapa |
| EM_REVISAO | ATO_FINAL | ENCAMINHADO_AO_GABINETE | S → G | Encerra o prazo setorial e transfere a responsabilidade |
| ENCAMINHADO_AO_GABINETE | DISTRIBUIR_GABINETE | EM_ELABORACAO_GABINETE | G → G | Inicia elaboração interna, sem novo prazo de distribuição setorial |
| EM_ELABORACAO_GABINETE | SUBMETER_GABINETE | EM_REVISAO_GABINETE | G → G | Inicia revisão interna |
| EM_REVISAO_GABINETE | ASSINAR | ASSINADO_GABINETE | G → G | Aguarda juntada e resposta |
| ASSINADO_GABINETE | CONCLUIR_PROCESSO | CONCLUIDO | G → G | Baixa administrativa por conclusão |

DEVOLVIDO e CONCLUIDO são terminais. Qualquer outro par de estado e ato fica fora deste contrato. A ausência de uma regra neste recorte não implica proibição no sistema real.

## Reconstrução e prazos

1. Deduplicar por ID e ordenar por processo e sequência. Conferir continuidade de estado e setor. Cada intervalo inclui sua entrada e exclui sua saída. Se vários atos compartilham o instante, vale o último na sequência. Não criar permanência por reenvio.
2. Medir tempo na etapa desde a entrada no intervalo. Para intervalo encerrado, usar saída menos entrada. Para o ativo, usar corte menos entrada. Separar essas populações. Idade da pendência em dias usa datas locais de cadastro e corte.
3. Contar triagem em dois dias civis e prazo regular pela duração confirmada, excluindo o dia inicial e vencendo às 23:59:59 do último dia. Distribuição em 48 horas exatas e urgência em minutos desde o recebimento. O vencimento é inclusivo. Um segundo depois há atraso.
4. Aferir cada relógio pelo ato que o encerra. Sem ato até o corte, comparar o corte ao vencimento se o relógio for aplicável. Em RECEBIDO, a fila mostra triagem. Em ACEITO, mostra distribuição. A urgência do processo continua visível em ambas. Após a devolução, não cobrar distribuição ou prazo de entrega.
5. Nos processos abertos, contar como crítico a vencer o prazo setorial regular com zero a cinco dias civis restantes. Exibir vencidos separadamente. Para urgentes, usar saldo exato e separar vencidos dos que ainda têm tempo. No Gabinete, mostrar o prazo setorial encerrado.
6. Para processos que ultrapassaram o limite, localizar o estado no instante do vencimento. Se anterior ao cadastro, informar “sem histórico”. O estado atual pode ser outro. Uma transição exatamente no vencimento é tempestiva para o relógio encerrado naquele ato.
