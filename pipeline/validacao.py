import csv
from datetime import datetime
from io import StringIO

TEMAS = {
    "AMBIENTAL", "BENS_PUBLICOS", "CONVENIOS", "ELEITORAL", "LICITACOES",
    "LGPD", "SERVIDORES", "DISCIPLINARES", "OUTROS",
}
ACOES = {
    "REGISTRAR_PROCESSO", "DISTRIBUIR_PROCESSO",
    "CONCLUIR_PROCESSO", "REGISTRAR_CONFLITO_COMPETENCIA",
}
CAMPOS_EVENTO = ["id", "processo_consultivo_id", "setor_id", "ocorrido_em", "acao", "resultado"]


def linhas(conteudo, nome, campos):
    leitor = csv.reader(StringIO(conteudo.decode("utf-8-sig"), newline=""), strict=True)
    if next(leitor, None) != campos:
        raise ValueError(f"{nome}: cabeçalho inválido, esperado {','.join(campos)}")
    for linha in leitor:
        local = f"{nome}, linha {leitor.line_num}"
        if len(linha) != len(campos):
            raise ValueError(f"{local}: quantidade de campos inválida")
        yield local, linha
    if leitor.line_num == 1:
        raise ValueError(f"{nome}: arquivo sem registros")


def validar(processos_csv, eventos_csv):
    processos = {}
    for local, (codigo, tema) in linhas(processos_csv, "processos.csv", ["id", "tema"]):
        if not codigo or codigo.strip() != codigo or codigo in processos:
            raise ValueError(f"{local}: ID de processo inválido ou repetido")
        if tema not in TEMAS:
            raise ValueError(f"{local}: tema inválido")
        processos[codigo] = tema

    return processos, *validar_auditoria(eventos_csv, processos, {"A", "B", "C"})


def validar_auditoria(eventos_csv, processos, setores):
    vistos = {}
    eventos = []
    duplicados = ignorados = 0
    for local, linha in linhas(eventos_csv, "eventos_auditoria.csv", CAMPOS_EVENTO):
        chave, processo, setor, data, acao, resultado = linha
        if not chave.isascii() or not chave.isdigit() or not 0 < int(chave) < 2**63:
            raise ValueError(f"{local}: ID de evento inválido")
        evento_id = int(chave)
        if evento_id in vistos:
            if vistos[evento_id] != linha:
                raise ValueError(f"{local}: conteúdo conflitante para o evento {evento_id}")
            duplicados += 1
            continue
        vistos[evento_id] = linha

        if not acao.strip() or not resultado.strip():
            raise ValueError(f"{local}: ação ou resultado ausente")
        if acao not in ACOES or resultado != "SUCESSO":
            ignorados += 1
            continue
        if processo not in processos:
            raise ValueError(f"{local}: processo inexistente")
        if setor not in setores:
            raise ValueError(f"{local}: setor desconhecido ou ausente")
        try:
            instante = datetime.fromisoformat(data)
        except ValueError as erro:
            raise ValueError(f"{local}: data inválida") from erro
        if instante.tzinfo is None:
            raise ValueError(f"{local}: data sem fuso horário")
        eventos.append((evento_id, processo, setor, instante, acao, resultado))
    return eventos, duplicados, ignorados
