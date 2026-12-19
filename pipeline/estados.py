from collections import Counter
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from .validacao import TEMAS, linhas, validar_auditoria

FUSO = ZoneInfo("America/Campo_Grande")
SETORES = {"A", "B", "C"}
PROCESSOS = "id tema subtipo recebimento_data recebimento_hora hora_conhecida modalidade servico duracao unidade prazo_simples".split()
MOVIMENTOS = "id processo_consultivo_id sequencia instante estado_anterior estado_novo setor_origem_id setor_destino_id ato ato_final".split()
MARCOS = {"REGISTRAR_PROCESSO", "DISTRIBUIR_PROCESSO", "CONCLUIR_PROCESSO"}
TRANSICOES = {
    (None, "REGISTRAR_PROCESSO"): "RECEBIDO",
    ("RECEBIDO", "ACEITAR"): "ACEITO",
    ("RECEBIDO", "DEVOLVER"): "DEVOLVIDO",
    ("ACEITO", "DISTRIBUIR_PROCESSO"): "EM_ELABORACAO",
    ("EM_ELABORACAO", "SUBMETER"): "EM_REVISAO",
    ("EM_REVISAO", "REENVIAR"): "EM_REVISAO",
    ("EM_REVISAO", "ATO_FINAL"): "ENCAMINHADO_AO_GABINETE",
    ("ENCAMINHADO_AO_GABINETE", "DISTRIBUIR_GABINETE"): "EM_ELABORACAO_GABINETE",
    ("EM_ELABORACAO_GABINETE", "SUBMETER_GABINETE"): "EM_REVISAO_GABINETE",
    ("EM_REVISAO_GABINETE", "ASSINAR"): "ASSINADO_GABINETE",
    ("ASSINADO_GABINETE", "CONCLUIR_PROCESSO"): "CONCLUIDO",
}


def positivo(valor, local):
    if not valor.isascii() or not valor.isdigit() or not 0 < int(valor) < 2**63:
        raise ValueError(f"{local}: inteiro positivo inválido")
    return int(valor)


def ler_processos(conteudo):
    processos = {}
    for local, campos in linhas(conteudo, "processos.csv", PROCESSOS):
        codigo, tema, tipo, dia, hora, conhecida, modalidade, servico, duracao, unidade, simples = campos
        if not codigo or codigo.strip() != codigo or codigo in processos:
            raise ValueError(f"{local}: ID inválido ou repetido")
        if tema not in TEMAS or tipo != "NORMAL" or simples not in ("0", "1"):
            raise ValueError(f"{local}: classificação inválida")
        regular = (modalidade == "REGULAR" and unidade == "DIA"
                   and servico in {"MANIFESTACAO_GERAL", "ANALISE_EDITAL"})
        urgente = modalidade == "URGENTE" and unidade == "MINUTO" and not servico
        if not (regular or urgente):
            raise ValueError(f"{local}: modalidade, serviço ou unidade incompatíveis")
        if conhecida != ("1" if hora else "0"):
            raise ValueError(f"{local}: indicador de hora incompatível")
        try:
            data = date.fromisoformat(dia)
            recebido = datetime.combine(data, time.fromisoformat(hora)) if hora else None
        except ValueError as erro:
            raise ValueError(f"{local}: recebimento inválido") from erro
        if recebido and recebido.utcoffset() != recebido.replace(tzinfo=FUSO).utcoffset():
            raise ValueError(f"{local}: hora sem fuso local")
        processos[codigo] = (codigo, tema, tipo, data, recebido, modalidade, servico or None,
                             positivo(duracao, local), unidade, simples == "1")
    return processos


def validar_v2(processos_csv, auditoria_csv, movimentos_csv, corte):
    processos = ler_processos(processos_csv)
    auditoria, copias, ignorados = validar_auditoria(auditoria_csv, processos, SETORES | {"G"})
    marcos = Counter()
    for _, codigo, setor, instante, acao, _ in auditoria:
        if instante > corte:
            raise ValueError(f"{codigo}: auditoria posterior ao corte")
        if acao in MARCOS:
            marcos[codigo, setor, instante, acao] += 1

    vistos = {}
    movimentos = []
    for local, campos in linhas(movimentos_csv, "eventos_processo.csv", MOVIMENTOS):
        chave, codigo, seq, data, anterior, novo, origem, destino, ato, final = campos
        chave = positivo(chave, local)
        if chave in vistos:
            if vistos[chave] != campos:
                raise ValueError(f"{local}: movimento {chave} conflitante")
            copias += 1
            continue
        vistos[chave] = campos
        if codigo not in processos or final != ("1" if ato == "ATO_FINAL" else "0"):
            raise ValueError(f"{local}: processo inexistente ou marco final incorreto")
        try:
            instante = datetime.fromisoformat(data)
        except ValueError as erro:
            raise ValueError(f"{local}: instante inválido") from erro
        if instante.tzinfo is None or instante > corte:
            raise ValueError(f"{local}: instante sem fuso ou posterior ao corte")
        movimentos.append((chave, codigo, positivo(seq, local), instante, anterior or None, novo,
                           origem or None, destino, ato, final == "1"))

    movimentos.sort(key=lambda m: (m[1], m[2]))
    ultimos = {}
    for chave, codigo, seq, instante, anterior, novo, origem, destino, ato, final in movimentos:
        local = f"{codigo}, movimento {chave}"
        numero, data, estado, setor = ultimos.get(codigo, (0, instante, None, None))
        if seq != numero + 1 or instante < data:
            raise ValueError(f"{local}: sequência ou ordem temporal inválida")
        if anterior != estado or TRANSICOES.get((estado, ato)) != novo:
            raise ValueError(f"{local}: transição inválida")
        if not numero:
            dia, recebido = processos[codigo][3:5]
            if instante.astimezone(FUSO).date() < dia or (recebido and instante < recebido):
                raise ValueError(f"{local}: cadastro anterior ao recebimento")
            permitidos = SETORES
        else:
            permitidos = {"G" if final else setor}
        if origem != setor or destino not in permitidos:
            raise ValueError(f"{local}: setor incompatível")
        if ato in MARCOS:
            marcos[codigo, destino, instante, ato] -= 1
        ultimos[codigo] = seq, instante, novo, destino

    if processos.keys() != ultimos.keys():
        raise ValueError("Processo sem movimento inicial")
    for marco, saldo in marcos.items():
        if saldo:
            raise ValueError(f"Marco divergente da auditoria: {marco}")
    return list(processos.values()), auditoria, movimentos, copias, ignorados
