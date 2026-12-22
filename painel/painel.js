'use strict'
const $ = (id) => document.getElementById(id)
const tabs = [...document.querySelectorAll('nav button')]
const meses = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const nomes = {
  EM_ELABORACAO: 'Em elaboração',
  EM_REVISAO: 'Em revisão',
  ENCAMINHADO_AO_GABINETE: 'Encaminhado ao Gabinete',
  EM_ELABORACAO_GABINETE: 'Em elaboração no Gabinete',
  EM_REVISAO_GABINETE: 'Em revisão no Gabinete',
  ASSINADO_GABINETE: 'Assinado pelo Gabinete',
  CONCLUIDO: 'Concluído',
  NAO_APLICAVEL: 'Não aplicável',
  NAO_AVALIAVEL: 'Não avaliável',
  CRITICO_A_VENCER: 'Crítico a vencer',
  URGENTE_A_VENCER: 'Urgente a vencer',
  SEM_HISTORICO: 'Sem histórico',
  LICITACOES: 'Licitações',
  CONVENIOS: 'Convênios',
  BENS_PUBLICOS: 'Bens públicos',
  LGPD: 'LGPD',
  PRAZO_NAO_SIMPLES: 'Prazo não simples',
  HORA_DESCONHECIDA: 'Hora desconhecida',
  A: 'Setor Alfa',
  B: 'Setor Beta',
  C: 'Setor Gama',
  G: 'Gabinete',
  TRIAGEM: 'Triagem',
  DISTRIBUICAO_48H: 'Distribuição em 48h',
  ATO_FINAL: 'Ato final setorial',
  DISTRIBUIDO_VENCIDO: 'Distribuição após vencimento',
  DEVOLUCAO: 'Devolução',
}
const etapas = [
  'RECEBIDO',
  'ACEITO',
  'EM_ELABORACAO',
  'EM_REVISAO',
  'ENCAMINHADO_AO_GABINETE',
  'EM_ELABORACAO_GABINETE',
  'EM_REVISAO_GABINETE',
  'ASSINADO_GABINETE',
]
const esc = (s) =>
  String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
const nome = (s) => (!s ? '—' : nomes[s] || esc(s[0] + s.slice(1).toLowerCase().replaceAll('_', ' ')))
const data = (s) => (s ? new Date(s).toLocaleString('pt-BR', { timeZone: 'America/Campo_Grande' }) : '—')
const mesNome = (m) => meses[Number(m.slice(5, 7)) - 1]
const pct = (n) => (n == null ? 'Sem dados' : n.toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + '%')
function tempo(n) {
  if (n == null) return '—'
  const v = Math.round(Math.abs(n))
  return (
    (n < 0 ? '−' : '') +
    Math.floor(v / 3600) +
    'h ' +
    String(Math.floor(v / 60) % 60).padStart(2, '0') +
    'min' +
    (v % 60 ? ' ' + (v % 60) + 's' : '')
  )
}
const soma = (rows, key) => rows.reduce((a, r) => a + r[key], 0)
const unicos = (rows, key) => [...new Set(rows.map((r) => r[key]))].sort()
const tabela = (cols, rows) =>
  rows.length
    ? '<div class="scroll"><table><thead><tr>' +
      cols.map((c) => '<th>' + c + '</th>').join('') +
      '</tr></thead><tbody>' +
      rows.map((r) => '<tr>' + r.map((c) => '<td>' + c + '</td>').join('') + '</tr>').join('') +
      '</tbody></table></div>'
    : '<p class="note">Sem dados para estes filtros.</p>'
const bloco = (titulo, sub, html) =>
  '<section><h2>' + titulo + '</h2><p>' + sub + '</p>' + html + '</section>'
const grade = (...partes) => '<div class="grid">' + partes.join('') + '</div>'
const cards = (...partes) => '<div class="cards">' + partes.join('') + '</div>'
const controle = (id, titulo, valores, todos = 'Todos') =>
  '<label>' +
  titulo +
  '<select id="' +
  id +
  '"><option value="">' +
  todos +
  '</option>' +
  valores
    .map(
      (v) =>
        '<option value="' + esc(v) + '" ' + (f[id] === v ? 'selected' : '') + '>' + nome(v) + '</option>',
    )
    .join('') +
  '</select></label>'
let d,
  aba = 0,
  f = {},
  recorte = null,
  acoes = []
const acao = (fn) => 'data-acao="' + (acoes.push(fn) - 1) + '"'
const link = (texto, fn) => '<button class="link" ' + acao(fn) + '>' + texto + '</button>'
const detalhar = (titulo, rows) => () => {
  const contexto = Object.values(f).filter(Boolean).map(nome).join(' · ')
  recorte = {
    titulo: contexto ? titulo + ' · ' + contexto : titulo,
    ids: new Set(rows.map((r) => r.processo_id)),
    aba,
    f,
  }
  aba = 3
  f = {}
  render()
}
const numero = (titulo, rows) => (rows.length ? link(rows.length, detalhar(titulo, rows)) : '0')
const card = (titulo, rows, sub, valor = rows.length) =>
  '<button class="card" ' +
  acao(detalhar(titulo, rows)) +
  '><span>' +
  titulo +
  ' ↗</span><strong>' +
  valor +
  '</strong><small>' +
  sub +
  '</small></button>'
function barras(grupos) {
  const max = Math.max(1, ...grupos.map((g) => g[1].length))
  return (
    '<div class="bars">' +
    grupos
      .map(
        ([titulo, rows]) =>
          '<div class="bar"><span>' +
          titulo +
          '</span><div class="track"><b style="width:' +
          (100 * rows.length) / max +
          '%"></b></div><span>' +
          numero(titulo, rows) +
          '</span></div>',
      )
      .join('') +
    '</div>'
  )
}
function evolucao(rows) {
  const serie = d.meses
    .filter((m) => m.mes <= d.mes)
    .reverse()
    .map((m) => [
      mesNome(m.mes),
      soma(
        rows.filter((r) => r.mes === m.mes),
        'pendentes',
      ),
    ])
  const max = Math.max(1, ...serie.map((g) => g[1]))
  return (
    '<div class="plot">' +
    serie
      .map(
        ([m, n]) =>
          '<div class="col">' + n + '<b style="height:' + (70 * n) / max + '%"></b><em>' + m + '</em></div>',
      )
      .join('') +
    '</div>'
  )
}
function filtros(...itens) {
  $('filtros').innerHTML =
    '<div class="tools">' +
    itens.join('') +
    '</div>' +
    link('Limpar filtros', () => {
      f = {}
      recorte = null
      render()
    })
}
const leitura = (titulo, texto) => '<aside class="note"><strong>' + titulo + '</strong> ' + texto + '</aside>'

function balanco(linhas) {
  if (!linhas.length) return leitura('Sem movimentação registrada.', 'Confira o mês e a origem.')
  const delta = soma(linhas, 'pendentes') - soma(linhas, 'saldo_anterior')
  const variacoes = linhas.map((r) => {
    const n = r.pendentes - r.saldo_anterior
    return nome(r.origem) + ' (' + (n > 0 ? '+' : '') + n + ')'
  })
  const titulo =
    delta === 0 ? 'Saldo estável.' : 'Variação de ' + (delta > 0 ? '+' : '') + delta + ' no período.'
  return leitura(
    titulo,
    'Variação por origem — ' +
      variacoes.join(' · ') +
      '. Confira em Fluxo e gargalos onde os processos estão agora.',
  )
}

function geral() {
  filtros(controle('origem', 'Setor de origem', ['A', 'B', 'C']))
  const linhas = d.saldos.filter((r) => !f.origem || r.origem === f.origem)
  const atual = linhas.filter((r) => r.mes === d.mes)
  const processos = d.processos.filter((p) => !f.origem || p.origem === f.origem)
  const por = (k) => processos.filter((p) => p[k])
  const pend = por('pendente')
  const anterior = soma(atual, 'saldo_anterior')
  return (
    cards(
      card('Pendentes', pend, anterior + ' no corte anterior'),
      card('Cadastros', por('novo'), 'Entradas no mês'),
      card('Conclusões', por('concluido'), 'Baixas por conclusão'),
      card('Devoluções', por('devolvido'), 'Baixas na triagem'),
    ) +
    balanco(atual) +
    grade(
      bloco('Evolução das pendências', 'Saldo no fim de cada período', evolucao(linhas)),
      bloco(
        'Idade das pendências',
        'Dias corridos desde o cadastro',
        barras(
          ['0-7', '8-15', '16-30', '31-60', '61+'].map((v) => [
            v + ' dias',
            pend.filter((p) => p.faixa_idade === v),
          ]),
        ),
      ),
    ) +
    grade(
      bloco(
        'Balanço por origem',
        'Saldo anterior + cadastros − conclusões − devoluções',
        tabela(
          ['Origem', 'Anterior', 'Cadastros', 'Conclusões', 'Devoluções', 'Saldo'],
          atual.map((r) => [
            nome(r.origem),
            r.saldo_anterior,
            r.cadastros,
            r.conclusoes,
            r.devolucoes,
            numero(
              'Origem ' + nome(r.origem),
              pend.filter((p) => p.origem === r.origem),
            ),
          ]),
        ),
      ),
      bloco(
        'Temas pendentes',
        'Processos em andamento',
        pend.length
          ? barras(
              unicos(pend, 'tema')
                .map((t) => [nome(t), pend.filter((p) => p.tema === t)])
                .sort((a, b) => b[1].length - a[1].length),
            )
          : '<p>Sem dados</p>',
      ),
    )
  )
}
function render() {
  acoes = []
  tabs.forEach((el, i) => el.setAttribute('aria-current', aba === i ? 'page' : 'false'))
  $('conteudo').innerHTML = [geral, fluxo, prazos, processos][aba]()
}
function leituraFluxo(estados, linhas) {
  const grupos = estados.map((estado) => {
    const grupo = linhas.filter((r) => r.estado === estado && r.mes === d.mes)
    return { estado, total: soma(grupo, 'pendentes'), anterior: soma(grupo, 'saldo_anterior') }
  })
  const maior = Math.max(...grupos.map((g) => g.total))
  if (!maior)
    return leitura('Sem pendências no corte.', 'Confira as saídas e as permanências encerradas no mês.')
  const maiores = grupos
    .filter((g) => g.total === maior)
    .map((g) => nome(g.estado))
    .join(' e ')
  const aumento = Math.max(...grupos.map((g) => g.total - g.anterior))
  const crescentes = grupos
    .filter((g) => g.total - g.anterior === aumento)
    .map((g) => nome(g.estado) + ' (' + g.anterior + ' → ' + g.total + ')')
  return leitura(
    'Volume no corte — ' + maiores + ' · ' + maior + '.',
    (aumento > 0
      ? 'Maior aumento de fila — ' + crescentes.join(' e ') + '.'
      : 'Nenhuma fila cresceu neste recorte.') +
      ' Confira a permanência dos casos abertos antes de avaliar a necessidade de reforço.',
  )
}

function fluxo() {
  filtros(controle('setor', 'Responsável na etapa', ['A', 'B', 'C', 'G']), controle('etapa', 'Etapa', etapas))
  const estados = f.etapa ? [f.etapa] : etapas
  const aceitar = (r) => estados.includes(r.estado) && (!f.setor || r.setor === f.setor)
  const historico = d.fluxo.filter(aceitar),
    pass = d.passagens.filter(aceitar)
  const abertas = pass.filter((r) => !r.saida),
    temas = unicos(abertas, 'tema')
  const resumo = estados.map((e) => {
    const rs = pass.filter((r) => r.estado === e)
    const grupo = historico.filter((r) => r.estado === e && r.mes === d.mes)
    return [
      nome(e),
      soma(grupo, 'saldo_anterior'),
      numero(
        'Entradas · ' + nome(e),
        rs.filter((r) => r.entrou),
      ),
      numero(
        'Saídas · ' + nome(e),
        rs.filter((r) => r.saida),
      ),
      numero(
        'Em aberto · ' + nome(e),
        rs.filter((r) => !r.saida),
      ),
    ]
  })
  const tempos = d.permanencia.filter((r) => r.setor === (f.setor || null) && estados.includes(r.estado))
  return (
    leituraFluxo(estados, historico) +
    grade(
      bloco(
        'Movimentações por etapa',
        'Entradas e saídas contam passagens. Um processo pode passar por várias etapas.',
        tabela(['Etapa', 'Anterior', 'Entradas', 'Saídas', 'Em aberto'], resumo),
      ),
      bloco('Evolução das filas', 'Processos em aberto no corte de cada mês', evolucao(historico)),
    ) +
    bloco(
      'Permanência por etapa',
      'Tempo desde a entrada na etapa. P90 indica o tempo abaixo do qual estão 90% das durações.',
      tabela(
        ['Etapa', 'Passagens', 'Quantidade', 'Média', 'Mediana', 'P90'],
        tempos
          .sort((a, b) => etapas.indexOf(a.estado) - etapas.indexOf(b.estado))
          .map((r) => {
            const tipo = r.aberta ? 'Abertas' : 'Encerradas'
            return [
              nome(r.estado),
              tipo,
              numero(
                tipo + ' · ' + nome(r.estado),
                pass.filter((x) => x.estado === r.estado && !x.saida === r.aberta),
              ),
              tempo(r.media),
              tempo(r.mediana),
              tempo(r.p90),
            ]
          }),
      ),
    ) +
    bloco(
      'Pendências por tema e etapa',
      'Selecione uma quantidade para consultar os processos.',
      tabela(
        ['Etapa', ...temas.map(nome)],
        estados
          .filter((e) => abertas.some((r) => r.estado === e))
          .map((e) => [
            nome(e),
            ...temas.map((t) =>
              numero(
                nome(t) + ' · ' + nome(e),
                abertas.filter((r) => r.estado === e && r.tema === t),
              ),
            ),
          ]),
      ),
    )
  )
}
const modalidades = ['REGULAR', 'URGENTE']
const resultado = (status, pontual) =>
  pontual == null ? nome(status) : pontual ? 'Encerrado no prazo' : 'Encerrado com atraso'
const situacao = (p) => resultado(p.situacao_setorial, p.ato_final_pontual)
const saldo = (v) => (v < 0 ? '<span class="warn">' + tempo(v) + '</span>' : tempo(v))
// Manter os mesmos processos nas comparações, mesmo que a distribuição tenha ocorrido em outro mês.
function entregas(ps) {
  const noMes = new Set(d.afericoes.filter((a) => a.indicador === 'ATO_FINAL').map((a) => a.processo_id))
  const finais = ps.filter((p) => p.ato_final_em)
  const linhas = []
  for (const modalidade of modalidades) {
    if (f.modalidade && modalidade !== f.modalidade) continue
    const grupo = finais.filter((p) => p.modalidade === modalidade)
    for (const periodo of ['Mês', 'Acumulado']) {
      const atos = periodo === 'Mês' ? grupo.filter((p) => noMes.has(p.processo_id)) : grupo
      if (!atos.length) continue
      const validos = atos.filter((p) => p.ato_final_pontual != null)
      const atrasados = validos.filter((p) => !p.ato_final_pontual)
      const celula = (titulo, casos) => numero(nome(modalidade) + ' · ' + periodo + ' · ' + titulo, casos)
      linhas.push([
        nome(modalidade) + ' · ' + periodo,
        celula('Avaliados', validos),
        celula(
          'Excluídos',
          atos.filter((p) => p.ato_final_pontual == null),
        ),
        celula('Atos finais atrasados', atrasados),
        celula(
          'Atrasos com distribuição em 48h',
          atrasados.filter((p) => p.distribuicao_pontual === true),
        ),
        celula(
          'Atrasos herdados pela revisão',
          atrasados.filter((p) => p.saldo_na_revisao < 0),
        ),
        celula(
          'Prazo vencido em revisão',
          atrasados.filter((p) => p.estado_no_vencimento === 'EM_REVISAO'),
        ),
      ])
    }
  }
  return bloco(
    'Em que ponto investigar o atraso?',
    'Por data do ato final. As três últimas colunas detalham os atrasos e podem se sobrepor. Acumulado desde o início da série.',
    tabela(
      [
        'Grupo',
        'Avaliados',
        'Excluídos',
        'Atrasados',
        'Distribuídos em 48h',
        'Chegaram vencidos à revisão',
        'Venceram em revisão',
      ],
      linhas,
    ) +
      (linhas.length
        ? '<p class="note">Se o prazo já tinha vencido na entrada, confira a distribuição e a elaboração. Se venceu em revisão, verifique quanto tempo ainda restava na submissão. Selecione um número para abrir os casos.</p>'
        : ''),
  )
}

function prazos() {
  filtros(
    controle('executor', 'Setor executor dos atos', ['A', 'B', 'C', 'G']),
    controle('modalidade', 'Modalidade', modalidades),
  )
  const ps = d.processos.filter(
    (p) => (!f.executor || p.origem === f.executor) && (!f.modalidade || p.modalidade === f.modalidade),
  )
  const por = (s) => ps.filter((p) => p.situacao_setorial === s)
  const taxas = d.taxas.filter(
    (r) => r.executor === (f.executor || null) && r.modalidade === (f.modalidade || null),
  )
  const ids = new Set(ps.map((p) => p.processo_id))
  const indicadores = ['TRIAGEM', 'DISTRIBUICAO_48H', 'ATO_FINAL', 'DISTRIBUIDO_VENCIDO'].map((i) => {
    const r = taxas.find((r) => r.indicador === i)
    const atos = d.afericoes.filter((a) => a.indicador === i && ids.has(a.processo_id))
    const grupo = (rotulo, valor) =>
      numero(
        nome(i) + ' · ' + rotulo,
        atos.filter((a) => a.resultado === valor),
      )
    return [
      nome(i),
      pct(r?.percentual),
      grupo('Sim', true),
      numero(
        'Avaliados · ' + nome(i),
        atos.filter((a) => a.resultado != null),
      ),
      grupo('Não', false),
      grupo('Excluídos', null),
    ]
  })
  const atrasos = ps.filter((p) => p.estado_no_vencimento)
  const revisoes = ps.filter((p) => p.entrou_revisao)
  const vencidos = revisoes.filter((p) => p.saldo_na_revisao < 0)
  const distribuidos = new Set(
    d.afericoes.filter((a) => a.indicador === 'DISTRIBUICAO_48H').map((a) => a.processo_id),
  )
  const dist = ps.filter((p) => distribuidos.has(p.processo_id))
  const resumo = d.revisoes.filter((r) => !f.modalidade || r.modalidade === f.modalidade)
  const alertas = ps.filter(
    (p) =>
      p.pendente &&
      (p.situacao_triagem === 'VENCIDO' ||
        p.situacao_distribuicao === 'VENCIDO' ||
        ['VENCIDO', 'URGENTE_A_VENCER', 'CRITICO_A_VENCER'].includes(p.situacao_setorial)),
  )
  return (
    cards(
      card('Vencidos em aberto', por('VENCIDO'), 'Prazo setorial'),
      card('Críticos a vencer', por('CRITICO_A_VENCER'), 'Regulares · até 5 dias civis'),
      card('Urgentes a vencer', por('URGENTE_A_VENCER'), 'Ainda dentro do prazo'),
      card(
        'Encerrados com atraso',
        ps.filter((p) => p.ato_final_pontual === false),
        'Acumulado até o corte',
      ),
    ) +
    bloco(
      'Pontualidade no mês',
      'Três primeiras linhas medem cumprimento. A última mede atraso na distribuição frente ao prazo setorial. O Gabinete não executa esses atos.',
      tabela(['Indicador', 'Taxa', 'Sim', 'Avaliados', 'Não', 'Excluídos'], indicadores),
    ) +
    entregas(ps) +
    bloco(
      'Prazos que pedem atenção',
      'A fila e o prazo setorial têm contagens independentes. Saldos negativos indicam atraso.',
      tabela(
        ['Processo', 'Etapa', 'Triagem', 'Distribuição', 'Prazo setorial', 'Saldo setorial'],
        alertas
          .sort((a, b) => a.saldo_setorial - b.saldo_setorial)
          .map((p) => [
            abrir(p),
            nome(p.estado),
            p.triagem_em ? 'Encerrada' : saldo(p.saldo_triagem),
            p.distribuicao_em ? 'Encerrada' : saldo(p.saldo_distribuicao),
            situacao(p),
            saldo(p.saldo_setorial),
          ]),
      ),
    ) +
    grade(
      bloco(
        'Onde o prazo venceu',
        'Atrasos observados até o corte, inclusive encerrados. A etapa indica localização, sem atribuir causa.',
        tabela(
          ['Estado no vencimento', 'Estado no corte', 'Casos'],
          unicos(atrasos, 'estado_no_vencimento').flatMap((e) => {
            const rs = atrasos.filter((p) => p.estado_no_vencimento === e)
            return unicos(rs, 'estado').map((a) => [
              nome(e),
              nome(a),
              numero(
                nome(e) + ' → ' + nome(a),
                rs.filter((p) => p.estado === a),
              ),
            ])
          }),
        ),
      ),
      bloco(
        'Saldo na revisão',
        'Primeira submissão no mês',
        '<p class="note">' +
          numero('Chegaram vencidos à revisão', vencidos) +
          ' já vencidos em ' +
          numero('Submissões à revisão', revisoes) +
          ' entradas</p>' +
          (!f.executor
            ? tabela(
                ['Modalidade', 'Avaliáveis', 'Mediana'],
                resumo.map((r) => [nome(r.modalidade), r.avaliaveis, tempo(r.mediana_saldo)]),
              )
            : tabela(
                ['Processo', 'Saldo na entrada'],
                revisoes.map((p) => [abrir(p), saldo(p.saldo_na_revisao)]),
              )),
      ),
    ) +
    bloco(
      'Prazo consumido até a distribuição',
      'Distribuições do mês, em ordem de consumo. Valores acima de 100% indicam prazo setorial ultrapassado.',
      tabela(
        ['Processo', 'Modalidade', 'Distribuição', 'Dentro das 48h', 'Consumo', 'Saldo na revisão'],
        dist
          .sort((a, b) => (b.consumo_percentual ?? -1) - (a.consumo_percentual ?? -1))
          .map((p) => [
            abrir(p),
            nome(p.modalidade),
            data(p.distribuicao_em),
            p.distribuicao_pontual == null ? 'Sem dados' : p.distribuicao_pontual ? 'Sim' : 'Não',
            pct(p.consumo_percentual),
            saldo(p.saldo_na_revisao),
          ]),
      ),
    )
  )
}
const abrir = (p) => link(esc(p.processo_id), () => ficha(p))
function processos() {
  const base = d.processos.filter((p) => !recorte || recorte.ids.has(p.processo_id))
  filtros(
    controle('setor', 'Setor no corte', ['A', 'B', 'C', 'G']),
    controle('estado', 'Estado', [...etapas, 'DEVOLVIDO', 'CONCLUIDO']),
    controle('tema', 'Tema', unicos(base, 'tema')),
    controle('modalidade', 'Modalidade', modalidades),
    controle('grupo', 'Situação', ['PENDENTES', 'BAIXADOS']),
  )
  const lista = base.filter(
    (p) =>
      ['setor', 'estado', 'tema', 'modalidade'].every((k) => !f[k] || p[k] === f[k]) &&
      (!f.grupo || (f.grupo === 'PENDENTES') === p.pendente),
  )
  const voltar = () => {
    aba = recorte.aba
    f = recorte.f
    recorte = null
    render()
  }
  return (
    (recorte
      ? '<div class="row note">' +
        link('← Voltar ao indicador', voltar) +
        '<b>' +
        recorte.titulo +
        '</b></div>'
      : '') +
    bloco(
      'Processos para acompanhamento · ' + lista.length,
      'Selecione um ID para ver a trajetória. Nos baixados, o setor indica quem encerrou o processo.',
      tabela(
        [
          'ID',
          'Origem',
          'Setor',
          'Estado',
          'Tema',
          'Prazo setorial',
          'Saldo',
          'Idade (dias)',
          'Tempo na etapa',
          'Recebimento',
          'Última movimentação',
          'Vencimento',
        ],
        lista
          .sort(
            (a, b) =>
              Number(b.pendente) - Number(a.pendente) ||
              (a.saldo_setorial ?? Infinity) - (b.saldo_setorial ?? Infinity),
          )
          .map((p) => [
            abrir(p),
            nome(p.origem),
            nome(p.setor),
            nome(p.estado),
            nome(p.tema),
            situacao(p),
            saldo(p.saldo_setorial),
            p.idade_dias ?? '—',
            tempo(p.permanencia),
            recebido(p),
            data(p.ultima_movimentacao),
            data(p.vence_setorial),
          ]),
      ),
    )
  )
}
const recebido = (p) =>
  p.recebido_em ? data(p.recebido_em) : p.recebimento_data.split('-').reverse().join('/') + ' · sem hora'
async function ficha(p) {
  const foto = d.meses.find((m) => m.mes === d.mes).fotografia_id
  const campos = [
    ['Tema', nome(p.tema)],
    ['Origem → setor no corte', nome(p.origem) + ' → ' + nome(p.setor)],
    ['Modalidade', nome(p.modalidade)],
    ['Recebimento', recebido(p)],
    ['Cadastro', data(p.cadastro_em)],
    ['Última movimentação', data(p.ultima_movimentacao)],
    ['Tempo na etapa', tempo(p.permanencia)],
    ['Prazo consumido na distribuição', pct(p.consumo_percentual)],
    ['Saldo na revisão', saldo(p.saldo_na_revisao)],
  ]
  $('ficha').innerHTML =
    '<h2>' +
    esc(p.processo_id) +
    ' · ' +
    nome(p.estado) +
    '</h2><p>' +
    esc($('corte').textContent) +
    '</p><dl>' +
    campos.map(([k, v]) => '<div><dt>' + k + '</dt><dd>' + v + '</dd></div>').join('') +
    '</dl>' +
    tabela(
      ['Prazo', 'Vencimento', 'Ato realizado', 'Saldo', 'Situação'],
      [
        [
          'Triagem',
          data(p.vence_triagem),
          data(p.triagem_em),
          saldo(p.saldo_triagem),
          resultado(p.situacao_triagem, p.triagem_pontual),
        ],
        [
          'Distribuição',
          data(p.vence_distribuicao),
          data(p.distribuicao_em),
          saldo(p.saldo_distribuicao),
          resultado(p.situacao_distribuicao, p.distribuicao_pontual),
        ],
        ['Setorial', data(p.vence_setorial), data(p.ato_final_em), saldo(p.saldo_setorial), situacao(p)],
      ],
    ) +
    (p.motivo_exclusao_setorial
      ? '<p>Motivo da exclusão · ' + nome(p.motivo_exclusao_setorial) + '</p>'
      : '') +
    (p.estado_no_vencimento
      ? '<p class="note">Estado no vencimento setorial · ' + nome(p.estado_no_vencimento) + '</p>'
      : '') +
    '<h3>Trajetória até o corte</h3><div id="historico">Carregando…</div>'
  $('detalhe').showModal()
  const el = $('historico')
  try {
    const res = await fetch(
      '/trajetoria?' + new URLSearchParams({ mes: d.mes, processo: p.processo_id, foto }),
    )
    if (!res.ok) throw Error()
    const rows = await res.json()
    el.innerHTML = rows.length
      ? tabela(
          ['Instante', 'Ato', 'Estado resultante', 'Setor'],
          rows.map((r) => [data(r.instante), nome(r.ato), nome(r.estado_novo), nome(r.setor_destino_id)]),
        )
      : 'A fotografia mudou. Recarregue o painel.'
  } catch {
    el.textContent = 'Não foi possível consultar a trajetória.'
  }
}
async function carregar(mes = '') {
  $('mes').disabled = true
  $('corte').textContent = 'Consultando a Gold…'
  $('conteudo').innerHTML = $('filtros').innerHTML = ''
  d = null
  try {
    const res = await fetch('/indicadores' + (mes ? '?mes=' + mes : ''))
    if (res.status === 202) {
      $('corte').textContent = 'Aguardando a primeira publicação da Gold v2.'
      $('conteudo').innerHTML =
        '<section>Execute a carga manual com --gold-v2 conforme o README. A página vai atualizar automaticamente.</section>'
      setTimeout(() => carregar(mes), 5000)
      return
    }
    if (!res.ok) throw Error(res.status)
    d = await res.json()
    $('mes').innerHTML = d.meses
      .map(
        (m) =>
          '<option value="' +
          m.mes +
          '">' +
          mesNome(m.mes) +
          ' / ' +
          m.mes.slice(0, 4) +
          (m.parcial ? ' · parcial' : '') +
          '</option>',
      )
      .join('')
    $('mes').value = d.mes
    const atual = d.meses.find((m) => m.mes === d.mes)
    $('corte').textContent =
      'Corte em ' +
      data(atual.corte) +
      ' · ' +
      (atual.parcial ? 'Mês parcial' : 'Mês completo') +
      ' · Fotografia ' +
      atual.fotografia_id
    $('mes').disabled = false
    recorte = null
    render()
  } catch (e) {
    console.error(e)
    $('corte').textContent = 'Falha ao consultar a Gold. Recarregue a página.'
  }
}
tabs.forEach(
  (el, i) =>
    (el.onclick = () => {
      if (d) {
        aba = i
        f = {}
        recorte = null
        render()
      }
    }),
)
$('mes').onchange = (e) => carregar(e.target.value)
$('filtros').onchange = (e) => {
  f[e.target.id] = e.target.value
  render()
}
document.onclick = (e) => {
  const b = e.target.closest('[data-acao]')
  if (b) acoes[b.dataset.acao]()
}
const cenas = document.querySelectorAll('#abertura [aria-controls]')
for (const cena of cenas) {
  cena.onclick = () => {
    for (const item of cenas) {
      item.setAttribute('aria-pressed', String(item === cena))
      document.getElementById(item.getAttribute('aria-controls')).hidden = item !== cena
    }
  }
}
document.getElementById('entrar').onclick = () => document.body.classList.add('em-painel')
document.getElementById('voltar').onclick = () => document.body.classList.remove('em-painel')
carregar()
