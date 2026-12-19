"""Demonstração v2. Sem atos modificadores de prazo ou conflitos."""
import csv
from calendar import monthrange
from datetime import datetime, timedelta
from pathlib import Path
from random import Random

PASTA = Path(__file__).parent / "demo_v2"
CORTE = datetime.fromisoformat("2026-12-21T12:00:00-04:00")
TEMAS = ["LICITACOES", "SERVIDORES", "CONVENIOS", "LGPD", "AMBIENTAL", "BENS_PUBLICOS"]


def percurso(rng, inicio, setor, urgente, mes):
    yield inicio, "REGISTRAR_PROCESSO", "RECEBIDO", setor
    triagem = rng.randint(5, 40) if urgente else rng.randint(30, 24 * 60)
    instante = inicio + timedelta(minutes=triagem)
    if rng.random() < 0.05:
        yield instante, "DEVOLVER", "DEVOLVIDO", setor
        return
    yield instante, "ACEITAR", "ACEITO", setor

    # A acumula espera na distribuição, C melhora e B mantém o ritmo.
    espera = {"A": 3 * mes, "B": 12, "C": 3 * (13 - mes)}[setor]
    if urgente:
        instante += timedelta(minutes=rng.randint(10, 120))
        elaboracao = timedelta(minutes=rng.randint(60, 390))
        revisao = timedelta(minutes=rng.randint(20, 150))
    else:
        instante += timedelta(hours=espera + rng.randint(0, 12))
        elaboracao = timedelta(hours=rng.randint(48, 360))
        revisao = timedelta(hours=rng.randint(6, 96))
    yield instante, "DISTRIBUIR_PROCESSO", "EM_ELABORACAO", setor
    instante += elaboracao
    yield instante, "SUBMETER", "EM_REVISAO", setor
    if rng.random() < 0.10:
        yield instante + revisao / 2, "REENVIAR", "EM_REVISAO", setor
    instante += revisao
    yield instante, "ATO_FINAL", "ENCAMINHADO_AO_GABINETE", "G"
    for ato, estado in [
        ("DISTRIBUIR_GABINETE", "EM_ELABORACAO_GABINETE"),
        ("SUBMETER_GABINETE", "EM_REVISAO_GABINETE"),
        ("ASSINAR", "ASSINADO_GABINETE"),
        ("CONCLUIR_PROCESSO", "CONCLUIDO"),
    ]:
        instante += timedelta(hours=rng.randint(2, 36))
        yield instante, ato, estado, "G"


def gerar(pasta=PASTA):
    rng = Random(20261221)
    processos, auditoria, movimentos = [], [], []
    for mes in range(1, 13):
        dias = monthrange(CORTE.year, mes)[1]
        for setor, volume in [("A", 13 + mes), ("B", 18), ("C", 25 - mes)]:
            for i in range(volume):
                dia = 1 + i * dias // volume
                recebido = CORTE.replace(month=mes, day=dia, hour=rng.randint(8, 16),
                                         minute=rng.randrange(60))
                cadastro = recebido + timedelta(minutes=rng.randint(0, 30))
                if cadastro > CORTE:
                    continue
                codigo = f"D{len(processos)+1:04}"
                tema = rng.choice(TEMAS)
                urgente = rng.random() < 0.15
                if urgente:
                    servico, duracao, unidade = "", rng.choice([320, 360, 480, 720]), "MINUTO"
                elif tema == "LICITACOES":
                    servico, duracao, unidade = "ANALISE_EDITAL", 15, "DIA"
                else:
                    servico, duracao, unidade = "MANIFESTACAO_GERAL", 30, "DIA"
                processos.append((codigo, tema, "NORMAL", recebido.date(), recebido.timetz(), 1,
                                  "URGENTE" if urgente else "REGULAR", servico, duracao, unidade, 1))
                anterior = origem = ""
                fluxo = percurso(rng, cadastro, setor, urgente, mes)
                for seq, (instante, ato, estado, destino) in enumerate(fluxo, 1):
                    if instante > CORTE:
                        break
                    data = instante.isoformat()
                    movimentos.append((len(movimentos)+1, codigo, seq, data, anterior, estado,
                                       origem, destino, ato, int(ato == "ATO_FINAL")))
                    if ato in ("REGISTRAR_PROCESSO", "DISTRIBUIR_PROCESSO", "CONCLUIR_PROCESSO"):
                        auditoria.append((len(auditoria)+1, codigo, destino, data, ato, "SUCESSO"))
                    anterior, origem = estado, destino

    pasta.mkdir(exist_ok=True)
    for nome, linhas in [("processos", processos), ("eventos_auditoria", auditoria),
                         ("eventos_processo", movimentos)]:
        with (PASTA.parent / "referencia" / f"{nome}.csv").open(encoding="utf-8") as fonte:
            cabecalho = next(csv.reader(fonte))
        with (pasta / f"{nome}.csv").open("w", newline="", encoding="utf-8") as arquivo:
            gravar = csv.writer(arquivo, lineterminator="\n")
            gravar.writerow(cabecalho)
            gravar.writerows(linhas)


if __name__ == "__main__":
    gerar()
