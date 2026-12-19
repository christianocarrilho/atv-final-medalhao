# Contrato das três fontes · referência v2

**Escopo da etapa 1.** Dados sintéticos para revisão. Os comandos v2 de Bronze e Silver leem este formato. A pasta é independente de `dados/demo` e da referência anterior. P01 a P14 são identificadores locais desta amostra.

- [Processos](processos.csv) · [Auditoria](eventos_auditoria.csv) · [Histórico de estados](eventos_processo.csv)
- [Transições permitidas](transicoes.md) · [Memória de cálculo e casos de aceite](resultados-esperados.md)

## Lote e tempo

Os três arquivos formam um histórico completo, desde saldo inicial zero até **2026-12-21T12:00:00-04:00**, inclusive. Este é o parâmetro de corte do lote, sem quarto arquivo. Para novembro, considerar instantes anteriores a 01/12/2026 às 00h locais. Dezembro é parcial. Não consultar a hora do computador. Para uma nova fotografia, considerar os três hashes, o corte e a versão do contrato. Repetir a mesma combinação deve reutilizar a fotografia.

CSV UTF-8 com vírgula, cabeçalho exato na ordem indicada, campos vazios para nulos, sem espaços de preenchimento. IDs de processo são texto. IDs de evento e sequências são inteiros positivos. Indicadores booleanos aceitam apenas 0 e 1. Instantes em ISO 8601 com segundos e fuso explícito. Usar America/Campo_Grande para datas civis. As fontes podem vir fora de ordem.

## 1. processos.csv — uma linha por processo

| Campo | Tipo e regra |
| --- | --- |
| id | Texto obrigatório e único, chave das demais fontes |
| tema | Código da taxonomia sintética já usada no projeto, fixo no lote |
| subtipo | NORMAL. É o subtipo do parecer simulado, independente da urgência |
| recebimento_data | Data civil obrigatória no formato AAAA-MM-DD |
| recebimento_hora | Hora local com deslocamento, por exemplo 10:15:00-04:00. Vazia apenas se hora_conhecida = 0 |
| hora_conhecida | 1 se a hora real foi informada, 0 se existe apenas a data |
| modalidade | REGULAR ou URGENTE |
| servico | REGULAR exige MANIFESTACAO_GERAL ou ANALISE_EDITAL. URGENTE deixa vazio |
| duracao | Inteiro positivo confirmado no cadastro. Os padrões de 30 e 15 dias admitem ajustes |
| unidade | DIA para REGULAR, MINUTO para URGENTE. 5h20 são 320 minutos |
| prazo_simples | 1 se a fonte permite calcular o prazo setorial sem modificadores. 0 exclui esse cálculo e preserva os relógios de entrada e os volumes |

Recebimento não pode ser posterior ao cadastro. Sem hora, comparar apenas datas. Nunca preencher meia-noite para calcular horas. O campo prazo_simples qualifica a confiabilidade do cálculo no lote inteiro. Não afirma a ocorrência de um ato específico. Não há eventos de suspensão, reabertura ou alteração de prazo nesta referência.

## 2. eventos_auditoria.csv — uma linha por tentativa de ato

| Campo | Tipo e regra |
| --- | --- |
| id | Chave do ato, independente do ID de transição |
| processo_consultivo_id | Chave de processos. Obrigatória para atos elegíveis |
| setor_id | Executor do ato. A, B e C são setores de origem. G é a unidade de finalização |
| ocorrido_em | Instante do ato |
| acao | REGISTRAR_PROCESSO, DISTRIBUIR_PROCESSO, CONCLUIR_PROCESSO ou REGISTRAR_CONFLITO_COMPETENCIA para os indicadores existentes. Outras ações são ignoradas |
| resultado | Código obrigatório. Somente SUCESSO participa. NEGADO é um controle sintético negativo |

Deduplicar antes de filtrar. Validar ID, estrutura, ação e resultado antes do filtro. Exigir processo, setor e instante válidos nos atos elegíveis. Uma tentativa negada não movimenta processo. A distribuição interna de G não é a primeira distribuição do setor. A amostra v2 não simula conflitos de competência.

## 3. eventos_processo.csv — uma linha por movimento confirmado

| Campo | Tipo e regra |
| --- | --- |
| id | Chave do evento nesta fonte |
| processo_consultivo_id | Processo obrigatório e existente |
| sequencia | Ordem local do processo, de 1 em diante, sem lacunas após deduplicação |
| instante | Instante do movimento, não decrescente na sequência. Empates são resolvidos pela sequência |
| estado_anterior | Estado imediatamente anterior, vazio apenas no primeiro evento |
| estado_novo | Destino permitido pela tabela de transições |
| setor_origem_id | Responsável antes do movimento, vazio apenas no cadastro |
| setor_destino_id | Responsável após a transição. Em baixa, conserva a unidade que encerrou para rastreabilidade, sem pendência ativa |
| ato | Código do movimento conforme a tabela de transições |
| ato_final | 1 somente no envio ao Gabinete por ATO_FINAL. Não confundir com CONCLUIR_PROCESSO |

A posição histórica vem desta fonte. A auditoria mede o executor. Para cadastro, distribuição setorial e conclusão, exigir correspondência um a um entre movimentos e atos de sucesso por processo, ação, instante e executor. Os IDs das duas fontes não são chaves entre si. Usar o destino no cadastro e a unidade executora nos demais atos. Triagem, revisão e trâmite interno não precisam de uma segunda cópia na auditoria projetada.

## Qualidade e publicação

- Rejeitar cadastro repetido, referências inexistentes, prazo incompatível, sequência ambígua, transição inválida ou marco divergente. Um processo deve ter exatamente um movimento inicial. Não exigir que ele tenha terminado.
- Em cada fonte de eventos, cópia integral do mesmo ID conta uma vez. Conteúdos diferentes sob o mesmo ID invalidam o lote. IDs distintos não autorizam repetir uma transição impossível.
- Hora desconhecida ou prazo não avaliável são situações válidas sinalizadas. Não recebem duração presumida nem entram em denominadores que exijam o dado ausente.
- Falta de arquivo admite novas tentativas. Erro de conteúdo interrompe a publicação. A Bronze pode preservar os originais. A Silver e a Gold devem manter a última versão válida.
- Os testes de fronteira usam um lote completo e cortes de consulta anteriores. Em cada corte, ignorar todo movimento posterior. Não exibir eventos de dezembro na posição de novembro.
