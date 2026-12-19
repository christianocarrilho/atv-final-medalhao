CREATE SCHEMA IF NOT EXISTS gold;

-- Posição histórica, inclusive processos já baixados. Somente atos conhecidos no corte.
CREATE TABLE IF NOT EXISTS gold.processos_mensais (
    mes date, corte timestamptz NOT NULL, parcial boolean NOT NULL, fotografia_id bigint NOT NULL,
    tema text NOT NULL, recebimento_data date NOT NULL, recebido_em timestamptz,
    pendente boolean NOT NULL, entrada timestamptz NOT NULL, permanencia interval,
    ultima_movimentacao timestamptz NOT NULL, idade_dias int, faixa_idade text,
    processo_id text, origem text NOT NULL, setor text NOT NULL, estado text NOT NULL, modalidade text NOT NULL,
    cadastro_em timestamptz, triagem_em timestamptz, distribuicao_em timestamptz,
    revisao_em timestamptz, ato_final_em timestamptz,
    vence_triagem timestamptz, vence_distribuicao timestamptz, vence_setorial timestamptz,
    saldo_triagem interval, saldo_distribuicao interval, saldo_setorial interval,
    situacao_triagem text, situacao_distribuicao text, situacao_setorial text,
    motivo_exclusao_setorial text,
    triagem_pontual boolean, distribuicao_pontual boolean, ato_final_pontual boolean,
    distribuido_vencido boolean, consumo_percentual numeric, saldo_na_revisao interval,
    estado_no_vencimento text,
    PRIMARY KEY (mes, processo_id)
);

CREATE TABLE IF NOT EXISTS gold.atos (
    id bigint PRIMARY KEY, mes date NOT NULL, processo_id text NOT NULL,
    executor text NOT NULL, tema text NOT NULL, acao text NOT NULL, ocorrido_em timestamptz NOT NULL
);

-- Apenas passagens que começaram, terminaram ou permaneceram abertas no mês.
CREATE TABLE IF NOT EXISTS gold.passagens (
    mes date, processo_id text, sequencia bigint, setor text NOT NULL, estado text NOT NULL,
    tema text NOT NULL, entrada timestamptz NOT NULL, saida timestamptz,
    entrou boolean NOT NULL, duracao interval NOT NULL CHECK (duracao >= interval '0'),
    PRIMARY KEY (mes, processo_id, sequencia),
    FOREIGN KEY (mes, processo_id) REFERENCES gold.processos_mensais
);

-- Trajetória completa para detalhamento, inclusive reenvios sem mudança de etapa.
CREATE TABLE IF NOT EXISTS gold.trajetoria (
    processo_id text, sequencia bigint, instante timestamptz NOT NULL,
    ato text NOT NULL, estado_anterior text, estado_novo text NOT NULL,
    setor_origem_id text, setor_destino_id text NOT NULL,
    PRIMARY KEY (processo_id, sequencia)
);
