/* Futebol em Dados — Assistente de Geração de Prompts para Publicações (Instagram, TikTok e X) */
import { esc, fmtNum, fmtInt, fmtMoney } from './ui.js';

const PLATAFORMAS = [
  { id: 'instagram', label: 'Instagram', desc: 'Feed, Carrossel, Stories ou Reels' },
  { id: 'tiktok', label: 'TikTok', desc: 'Vídeos verticais dinâmicos ou Carrossel' },
  { id: 'x', label: 'X (Twitter)', desc: 'Cards horizontais, posts diretos ou vídeo' },
];

const MIDIAS = [
  { id: 'imagem', label: 'Imagem única', desc: 'Arte estática de impacto imediato' },
  { id: 'carrossel', label: 'Carrossel', desc: 'Sequência de lâminas conectadas' },
  { id: 'video', label: 'Vídeo curto', desc: 'Roteiro visual cena a cena com animações' },
];

const FORMATOS_MAP = {
  instagram: {
    imagem: [
      { id: '4:5', label: 'Feed Retrato · 4:5 (1080×1350px)', rec: true, orientacao: 'vertical retrato (4:5, 1080×1350 pixels)' },
      { id: '1:1', label: 'Feed Quadrado · 1:1 (1080×1080px)', orientacao: 'quadrado (1:1, 1080×1080 pixels)' },
      { id: '9:16', label: 'Stories · 9:16 (1080×1920px)', orientacao: 'vertical tela cheia para Stories (9:16, 1080×1920 pixels)' },
    ],
    carrossel: [
      { id: '4:5', label: 'Carrossel Retrato · 4:5 (1080×1350px)', rec: true, orientacao: 'vertical retrato (4:5, 1080×1350 pixels por lâmina)' },
      { id: '1:1', label: 'Carrossel Quadrado · 1:1 (1080×1080px)', orientacao: 'quadrado (1:1, 1080×1080 pixels por lâmina)' },
    ],
    video: [
      { id: '9:16', label: 'Reels Vertical · 9:16 (1080×1920px)', rec: true, orientacao: 'vertical tela cheia para Reels (9:16, 1080×1920 pixels)' },
    ],
  },
  tiktok: {
    video: [
      { id: '9:16', label: 'Vídeo Vertical · 9:16 (1080×1920px)', rec: true, orientacao: 'vertical tela cheia para TikTok (9:16, 1080×1920 pixels)' },
    ],
    carrossel: [
      { id: '9:16', label: 'Carrossel Vertical · 9:16 (1080×1920px)', rec: true, orientacao: 'vertical tela cheia (9:16, 1080×1920 pixels por lâmina)' },
      { id: '4:5', label: 'Carrossel Retrato · 4:5 (1080×1350px)', orientacao: 'vertical retrato (4:5, 1080×1350 pixels por lâmina)' },
    ],
    imagem: [
      { id: '9:16', label: 'Foto Vertical · 9:16 (1080×1920px)', rec: true, orientacao: 'vertical tela cheia (9:16, 1080×1920 pixels)' },
      { id: '4:5', label: 'Foto Retrato · 4:5 (1080×1350px)', orientacao: 'vertical retrato (4:5, 1080×1350 pixels)' },
    ],
  },
  x: {
    imagem: [
      { id: '16:9', label: 'Card Horizontal · 16:9 (1600×900px)', rec: true, orientacao: 'horizontal widescreen para feed do X (16:9, 1600×900 pixels)' },
      { id: '4:5', label: 'Card Retrato · 4:5 (1080×1350px)', orientacao: 'vertical retrato (4:5, 1080×1350 pixels)' },
      { id: '1:1', label: 'Card Quadrado · 1:1 (1080×1080px)', orientacao: 'quadrado (1:1, 1080×1080 pixels)' },
    ],
    carrossel: [
      { id: '4:5', label: 'Sequência Retrato · 4:5 (1080×1350px)', rec: true, orientacao: 'sequência de imagens verticais (4:5, 1080×1350 pixels)' },
      { id: '16:9', label: 'Sequência Horizontal · 16:9 (1600×900px)', orientacao: 'sequência de cards horizontais (16:9, 1600×900 pixels)' },
    ],
    video: [
      { id: '16:9', label: 'Vídeo Horizontal · 16:9 (1920×1080px)', rec: true, orientacao: 'horizontal Full HD (16:9, 1920×1080 pixels)' },
      { id: '9:16', label: 'Vídeo Vertical · 9:16 (1080×1920px)', orientacao: 'vertical Full HD (9:16, 1080×1920 pixels)' },
    ],
  },
};

function getBlocosFoco(tipo) {
  const ehClube = tipo === 'clube';
  return [
    { id: 'principais', label: 'Principais indicadores', desc: ehClube ? 'Vitórias, gols, posse, índice geral e nota média' : 'Jogos, gols, assistências, nota média e índice geral' },
    { id: 'ataque', label: 'Somente ataque', desc: ehClube ? 'Gols, finalizações, chances criadas e artilheiros' : 'Gols, finalizações, chances criadas, assistências e dribles' },
    { id: 'defesa', label: 'Somente defesa', desc: ehClube ? 'Jogos sem sofrer gol, gols sofridos, desarmes e pressão' : 'Desarmes, interceptações, recuperações, duelos e defesas' },
    { id: 'fisico', label: 'Somente dados físicos', desc: ehClube ? 'Quilômetros por jogo, arrancadas e vitórias correndo mais' : 'Distância por jogo, arrancadas e velocidade máxima' },
    { id: 'criacao', label: 'Posse, passes e criação', desc: ehClube ? 'Posse de bola, passes certos e domínio no ataque' : 'Acerto de passes, lançamentos e jogadas criadas' },
    {
      id: 'potencial',
      label: ehClube ? 'Elenco, jovens e potencial' : 'Potencial, evolução e mercado',
      desc: ehClube ? 'Índice do elenco, idade média, uso de jovens e promessas' : 'Índice atual, potencial máximo, tendência e valor de mercado',
    },
    { id: 'personalizado', label: 'Combinar vários temas', desc: 'Escolha exatamente quais blocos de dados quer juntar' },
  ];
}

const APRESENTACOES = [
  { id: 'misto', label: 'Cards + Gráficos', desc: 'Equilíbrio entre números em destaque e gráficos limpos' },
  { id: 'cards', label: 'Somente Cards', desc: 'Blocos grandes com números diretos e leitura instantânea' },
  { id: 'graficos', label: 'Foco em Gráficos', desc: 'Barras comparativas, evolução e medidores visuais' },
];

const TEMAS = [
  { id: 'escuro', label: 'Escuro esportivo', desc: 'Fundo grafite escuro com destaques em verde esmeralda (#13B27C) e azul ciano' },
  { id: 'claro', label: 'Claro editorial', desc: 'Fundo branco/cinza limpo, estilo revista esportiva moderna' },
  { id: 'clube', label: 'Cores do clube', desc: 'Paleta adaptada às cores tradicionais do escudo, com bom contraste' },
];

const TONS = [
  { id: 'informativo', label: 'Informativo direto', desc: 'Claro, objetivo e confiável' },
  { id: 'impacto', label: 'Destaque / Curiosidade', desc: 'Chamada forte destacando números impressionantes' },
  { id: 'debate', label: 'Debate / Engajamento', desc: 'Pergunta direta para estimular comentários' },
  { id: 'evolucao', label: 'Momento / Evolução', desc: 'Narrativa de crescimento, fase atual ou consistência' },
];

function num(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function pct(parte, total) {
  const p = num(parte);
  const t = num(total);
  if (p == null || !t) return null;
  return (p / t) * 100;
}

function formatPeriodoLabel(periodo, temporadaSelecionada) {
  if (periodo === 'todas' || temporadaSelecionada === 'todas') return 'Todas as temporadas';
  return temporadaSelecionada ? `Temporada ${temporadaSelecionada}` : 'Temporada atual';
}

function descreverPressaoSimples(ppda) {
  const v = num(ppda);
  if (v == null) return null;
  if (v <= 9.5) return 'Pressão muito alta na saída de bola do adversário';
  if (v <= 12.5) return 'Pressão moderada na saída de bola adversária';
  return 'Marcação mais compacta esperando o adversário no próprio campo';
}

function descreverEficienciaFinalizacao(xgDiff, sujeito) {
  const d = num(xgDiff);
  if (d == null) return null;
  if (d >= 1.5) return `Aproveitamento acima da média: ${sujeito} marcou ${fmtNum(d, 1)} gols a mais do que o esperado pelas chances criadas`;
  if (d <= -1.5) return `Desperdício de chances: ${sujeito} marcou ${fmtNum(Math.abs(d), 1)} gols a menos do que o volume de chances criadas indicava`;
  return `Eficiência equilibrada: os gols marcados acompanham de perto o volume de chances criadas`;
}

// ============================================================================
// EXTRATOR DE MÉTRICAS EM LINGUAGEM SIMPLES (SEM JARGÕES TÉCNICOS) — CLUBE
// ============================================================================
function extrairMetricasClube(payload, blocosAtivos) {
  const c = payload.clube || {};
  const r = payload.resumo || {};
  const elenco = payload.elenco || [];
  const jogos = Number(r.jogos || 0);
  const vit = Number(r.vitorias || 0);
  const emp = Number(r.empates || 0);
  const der = Number(r.derrotas || 0);
  const gp = Number(r.gols_pro || 0);
  const gc = Number(r.gols_contra || 0);
  const aprov = jogos > 0 ? ((vit * 3 + emp) / (jogos * 3)) * 100 : null;
  const gpJogo = jogos > 0 ? gp / jogos : null;
  const gcJogo = jogos > 0 ? gc / jogos : null;
  const acertoPasses = pct(r.passes_certos_jogo, r.total_passes_jogo);
  const pctSemSofrer = pct(r.jogos_sem_sofrer_gol, jogos);

  const secoes = [];

  if (blocosAtivos.includes('principais')) {
    const linhas = [];
    if (jogos > 0) {
      linhas.push(`Campanha: ${jogos} jogos — ${vit} vitórias, ${emp} empates e ${der} derrotas${aprov != null ? ` (${fmtNum(aprov, 1)}% de aproveitamento)` : ''}`);
      linhas.push(`Gols: ${gp} marcados (${fmtNum(gpJogo, 2)} por jogo) e ${gc} sofridos (${fmtNum(gcJogo, 2)} por jogo) · Saldo de ${gp - gc >= 0 ? '+' : ''}${gp - gc}`);
    }
    if (r.score_atual != null) {
      linhas.push(`Índice geral do elenco: ${fmtNum(r.score_atual, 1)} de 100 (calculado pela mediana de ${r.qtd_atletas_score || 0} jogadores)`);
    }
    if (r.potencial != null) {
      linhas.push(`Potencial máximo estimado do elenco: ${fmtNum(r.potencial, 1)} de 100`);
    }
    if (r.rating_medio != null) linhas.push(`Nota média da equipe por partida: ${fmtNum(r.rating_medio, 2)} de 10`);
    if (r.posse_media != null) linhas.push(`Posse de bola média: ${fmtNum(r.posse_media, 1)}%`);
    if (r.jogos_sem_sofrer_gol != null && jogos > 0) {
      linhas.push(`Jogos sem sofrer gol: ${r.jogos_sem_sofrer_gol} de ${jogos} partidas (${fmtNum(pctSemSofrer, 0)}%)`);
    }
    if (linhas.length) secoes.push({ titulo: 'Principais números gerais', itens: linhas });
  }

  if (blocosAtivos.includes('ataque')) {
    const linhas = [];
    if (jogos > 0) linhas.push(`Gols marcados: ${gp} gols em ${jogos} jogos (média de ${fmtNum(gpJogo, 2)} por partida)`);
    if (r.finalizacoes_jogo != null) {
      linhas.push(`Finalizações por jogo: ${fmtNum(r.finalizacoes_jogo, 1)}${r.finalizacoes_no_gol_jogo != null ? ` (sendo ${fmtNum(r.finalizacoes_no_gol_jogo, 1)} na direção do gol)` : ''}`);
    }
    if (r.grandes_chances_jogo != null) linhas.push(`Grandes chances de gol criadas por partida: ${fmtNum(r.grandes_chances_jogo, 1)}`);
    if (r.xg_pro != null) {
      linhas.push(`Volume de chances reais de gol criadas no período: equivalente a ${fmtNum(r.xg_pro, 1)} gols${r.xg_pro_jogo != null ? ` (${fmtNum(r.xg_pro_jogo, 2)} por jogo)` : ''}`);
    }
    const ef = descreverEficienciaFinalizacao(r.xg_diff, 'o time');
    if (ef) linhas.push(ef);
    if (r.toques_area_jogo != null) linhas.push(`Presença ofensiva: ${fmtNum(r.toques_area_jogo, 1)} toques dentro da área adversária por jogo`);
    if (r.dribles_certos_jogo != null) linhas.push(`Dribles certos por jogo: ${fmtNum(r.dribles_certos_jogo, 1)}`);
    if (r.escanteios_jogo != null) linhas.push(`Escanteios conquistados por jogo: ${fmtNum(r.escanteios_jogo, 1)}`);

    const artilheiros = [...elenco].filter(e => Number(e.gols || 0) > 0).sort((a, b) => Number(b.gols) - Number(a.gols)).slice(0, 2);
    if (artilheiros.length) {
      linhas.push(`Artilheiros do elenco: ${artilheiros.map(a => `${a.nome_jogador} (${a.gols} gols)`).join(' e ')}`);
    }
    const garcons = [...elenco].filter(e => Number(e.assistencias || 0) > 0).sort((a, b) => Number(b.assistencias) - Number(a.assistencias)).slice(0, 2);
    if (garcons.length) {
      linhas.push(`Líderes em assistências: ${garcons.map(a => `${a.nome_jogador} (${a.assistencias} assistências)`).join(' e ')}`);
    }
    if (linhas.length) secoes.push({ titulo: 'Desempenho ofensivo (ataque)', itens: linhas });
  }

  if (blocosAtivos.includes('defesa')) {
    const linhas = [];
    if (jogos > 0) linhas.push(`Gols sofridos: ${gc} gols em ${jogos} jogos (média de ${fmtNum(gcJogo, 2)} por partida)`);
    if (r.jogos_sem_sofrer_gol != null && jogos > 0) {
      linhas.push(`Partidas sem sofrer gol: ${r.jogos_sem_sofrer_gol} de ${jogos} jogos (${fmtNum(pctSemSofrer, 0)}%)`);
    }
    if (r.xg_contra_jogo != null) {
      linhas.push(`Perigo concedido aos adversários: chances equivalentes a ${fmtNum(r.xg_contra_jogo, 2)} gol sofrido por partida`);
    }
    if (r.desarmes_jogo != null) linhas.push(`Desarmes por jogo: ${fmtNum(r.desarmes_jogo, 1)}`);
    if (r.interceptacoes_jogo != null) linhas.push(`Interceptações de passe por jogo: ${fmtNum(r.interceptacoes_jogo, 1)}`);
    if (r.recuperacoes_jogo != null) linhas.push(`Bolas recuperadas por jogo: ${fmtNum(r.recuperacoes_jogo, 1)}`);
    if (r.cortes_jogo != null) linhas.push(`Cortes defensivos por jogo: ${fmtNum(r.cortes_jogo, 1)}`);
    if (r.defesas_goleiro_jogo != null) linhas.push(`Defesas do goleiro por jogo: ${fmtNum(r.defesas_goleiro_jogo, 1)}`);
    if (r.duelos_ganhos_pct != null) linhas.push(`Duelos individuais vencidos: ${fmtNum(r.duelos_ganhos_pct, 1)}%`);
    const pressao = descreverPressaoSimples(r.ppda);
    if (pressao) linhas.push(`Comportamento sem a bola: ${pressao}`);
    if (linhas.length) secoes.push({ titulo: 'Solidez defensiva (defesa)', itens: linhas });
  }

  if (blocosAtivos.includes('fisico')) {
    const linhas = [];
    if (r.km_jogo != null) linhas.push(`Distância média percorrida pela equipe: ${fmtNum(r.km_jogo, 1)} km por partida`);
    if (r.sprints_jogo != null) linhas.push(`Arrancadas em alta velocidade: cerca de ${fmtInt(r.sprints_jogo)} por partida`);
    if (r.pct_vit_correu_mais != null) {
      linhas.push(`Quando corre mais que o adversário: vence ${fmtNum(r.pct_vit_correu_mais, 1)}% das partidas${r.jogos_correu_mais ? ` (${r.jogos_correu_mais} jogos medidos)` : ''}`);
    }
    if (!linhas.length) linhas.push('Dados físicos coletivos detalhados ainda não disponíveis para este recorte.');
    secoes.push({ titulo: 'Desempenho físico e intensidade', itens: linhas });
  }

  if (blocosAtivos.includes('criacao')) {
    const linhas = [];
    if (r.posse_media != null) linhas.push(`Posse de bola média: ${fmtNum(r.posse_media, 1)}%`);
    if (r.passes_certos_jogo != null) {
      linhas.push(`Passes certos por jogo: ${fmtInt(r.passes_certos_jogo)}${acertoPasses != null ? ` (${fmtNum(acertoPasses, 1)}% de acerto)` : ''}`);
    }
    if (r.passes_campo_adv_jogo != null) linhas.push(`Passes certos no campo de ataque: ${fmtInt(r.passes_campo_adv_jogo)} por jogo`);
    if (r.field_tilt_pct != null) linhas.push(`Domínio no campo de ataque: ${fmtNum(r.field_tilt_pct, 1)}% das ações ofensivas do jogo acontecem no campo do rival`);
    if (r.duelos_ganhos_pct != null) linhas.push(`Aproveitamento em divididas e duelos: ${fmtNum(r.duelos_ganhos_pct, 1)}%`);
    if (linhas.length) secoes.push({ titulo: 'Posse de bola, passes e controle do jogo', itens: linhas });
  }

  if (blocosAtivos.includes('potencial')) {
    const linhas = [];
    if (r.score_atual != null) linhas.push(`Índice atual do elenco: ${fmtNum(r.score_atual, 1)} de 100 (mediana de ${r.qtd_atletas_score || 0} jogadores)`);
    if (r.potencial != null) linhas.push(`Potencial máximo estimado do elenco: ${fmtNum(r.potencial, 1)} de 100`);
    if (r.idade_media_elenco != null) linhas.push(`Idade média do elenco utilizado: ${fmtNum(r.idade_media_elenco, 1)} anos`);
    if (r.pct_min_sub25 != null) linhas.push(`Espaço para jovens (até 25 anos): ${fmtNum(r.pct_min_sub25, 1)}% dos minutos em campo`);
    if (r.pct_min_sub21 != null) linhas.push(`Espaço para garotos (até 21 anos): ${fmtNum(r.pct_min_sub21, 1)}% dos minutos em campo`);
    const topJovens = [...elenco]
      .filter(e => e.idade != null && Number(e.idade) <= 23 && e.potencial != null)
      .sort((a, b) => Number(b.potencial) - Number(a.potencial))
      .slice(0, 3);
    if (topJovens.length) {
      linhas.push(`Principais jovens promessas: ${topJovens.map(j => `${j.nome_jogador} (${Math.floor(j.idade)} anos, potencial ${fmtNum(j.potencial, 1)}/100)`).join(' · ')}`);
    }
    const topValiosos = [...elenco].filter(e => Number(e.valor_mercado || 0) > 0).sort((a, b) => Number(b.valor_mercado) - Number(a.valor_mercado)).slice(0, 2);
    if (topValiosos.length) {
      linhas.push(`Atletas mais valorizados: ${topValiosos.map(j => `${j.nome_jogador} (${fmtMoney(j.valor_mercado)})`).join(' e ')}`);
    }
    if (linhas.length) secoes.push({ titulo: 'Força do elenco, jovens e potencial', itens: linhas });
  }

  return {
    nome: c.clube || 'Clube',
    subtitulo: [r.campeonato ? `${r.campeonato} (${r.divisao || 1}ª divisão)` : null, c.pais].filter(Boolean).join(' · '),
    imagemUrl: c.url_escudo || '',
    imagemTipo: 'escudo oficial do clube',
    secoes,
    destaqueNumerico: jogos > 0
      ? `${vit}V ${emp}E ${der}D · ${gp} gols marcados`
      : (r.score_atual != null ? `Índice geral ${fmtNum(r.score_atual, 1)}/100` : ''),
  };
}

// ============================================================================
// EXTRATOR DE MÉTRICAS EM LINGUAGEM SIMPLES (SEM JARGÕES TÉCNICOS) — JOGADOR
// ============================================================================
function extrairMetricasJogador(payload, blocosAtivos) {
  const a = payload.perfil || {};
  const s = payload.estatisticas_completas || {};
  const res = payload.resumo_filtrado || {};
  const pr = payload.projecao_resumo || {};
  const ehGk = Boolean(res.eh_goleiro);

  const jogos = Number(res.jogos ?? s.jogos ?? a.jogos ?? 0);
  const titular = Number(res.jogos_titular ?? s.jogos_titular ?? 0);
  const mins = Number(res.minutos ?? s.minutos_jogados ?? a.minutos ?? 0);
  const gols = Number(res.gols ?? s.gols ?? 0);
  const assist = Number(res.assistencias ?? s.assistencias ?? 0);
  const golsSofridos = Number(res.gols_sofridos ?? s.gols_sofridos ?? 0);
  const notaMedia = res.rating_medio ?? s.rating_medio ?? a.rating;
  const jogos90 = mins > 0 ? mins / 90 : 0;

  const acertoPasses = pct(s.passes_certos, s.total_passes);
  const acertoDribles = pct(s.dribles_certos, s.dribles_tentados);
  const acertoChutes = pct(s.finalizacoes_no_gol, s.total_finalizacoes);
  const duelosChaoPct = pct(s.duelos_terrestres_ganhos, Number(s.duelos_terrestres_ganhos || 0) + Number(s.duelos_terrestres_perdidos || 0));
  const duelosAereosPct = pct(s.duelos_aereos_ganhos, Number(s.duelos_aereos_ganhos || 0) + Number(s.duelos_aereos_perdidos || 0));
  const bolasLongasPct = pct(s.bolas_longas_certas, s.total_bolas_longas);
  const passesAtaquePct = pct(s.passes_campo_adversario_certos, s.total_passes_campo_adversario);

  const secoes = [];

  if (blocosAtivos.includes('principais')) {
    const linhas = [];
    const ficha = [
      a.posicao,
      a.idade != null ? `${Math.floor(a.idade)} anos` : null,
      a.clube_atual || a.clube ? `Clube: ${a.clube_atual || a.clube}` : null,
      a.nacionalidade ? `País: ${a.nacionalidade}` : null,
    ].filter(Boolean);
    if (ficha.length) linhas.push(`Perfil: ${ficha.join(' · ')}`);
    if (jogos > 0) linhas.push(`Participação: ${jogos} jogos (${titular} como titular) · ${fmtInt(mins)} minutos em campo`);
    if (ehGk) {
      linhas.push(`Atuação no gol: ${fmtInt(s.defesas_goleiro)} defesas realizadas e ${golsSofridos} gols sofridos`);
      if (num(s.gols_evitados) != null && Math.abs(Number(s.gols_evitados)) >= 0.1) {
        const ge = Number(s.gols_evitados);
        linhas.push(ge >= 0
          ? `Impacto nas defesas: evitou ${fmtNum(ge, 1)} gols além do esperado para um goleiro médio`
          : `Impacto nas defesas: sofreu ${fmtNum(Math.abs(ge), 1)} gols a mais do que o esperado pelas finalizações recebidas`);
      }
    } else {
      linhas.push(`Participações diretas em gol: ${gols} gols e ${assist} assistências (${gols + assist} no total)${jogos90 >= 1 ? ` — média de ${fmtNum((gols + assist) / jogos90, 2)} por jogo completo` : ''}`);
    }
    if (notaMedia != null && Number(notaMedia) > 0) linhas.push(`Nota média nas partidas: ${fmtNum(notaMedia, 2)} de 10`);
    if (a.tem_modelo_talento && a.score_atual != null) {
      const potVal = pr.eh_veterano ? (pr.score_3anos_esperado ?? a.potencial) : (pr.score_pico_esperado ?? a.potencial);
      linhas.push(`Índice geral atual: ${fmtNum(a.score_atual, 1)} de 100 · Potencial estimado: ${fmtNum(potVal, 1)} de 100`);
    }
    if (a.jogos_selecao > 0) linhas.push(`Seleção nacional: ${a.jogos_selecao} jogos registrados`);
    if (linhas.length) secoes.push({ titulo: 'Principais números gerais', itens: linhas });
  }

  if (blocosAtivos.includes('ataque')) {
    const linhas = [];
    linhas.push(`Gols marcados: ${gols}${jogos90 >= 1 ? ` (média de ${fmtNum(gols / jogos90, 2)} por jogo completo)` : ''}`);
    linhas.push(`Assistências para gol: ${assist}`);
    if (Number(s.total_finalizacoes || 0) > 0) {
      linhas.push(`Finalizações: ${fmtInt(s.total_finalizacoes)} chutes (${fmtInt(s.finalizacoes_no_gol)} na direção do gol${acertoChutes != null ? `, ${fmtNum(acertoChutes, 0)}% de pontaria` : ''})`);
    }
    if (num(s.xg) != null && Number(s.xg) > 0) {
      linhas.push(`Qualidade das chances finalizadas: volume equivalente a ${fmtNum(s.xg, 1)} gols esperados`);
      const ef = descreverEficienciaFinalizacao(gols - Number(s.xg), 'o jogador');
      if (ef) linhas.push(ef);
    }
    if (Number(s.grandes_chances_criadas || 0) > 0) linhas.push(`Grandes chances criadas para companheiros: ${fmtInt(s.grandes_chances_criadas)}`);
    if (Number(s.passes_decisivos || 0) > 0) linhas.push(`Passes que terminaram em finalização: ${fmtInt(s.passes_decisivos)}`);
    if (Number(s.dribles_certos || 0) > 0) {
      linhas.push(`Dribles certos: ${fmtInt(s.dribles_certos)}${acertoDribles != null ? ` (${fmtNum(acertoDribles, 0)}% de sucesso nos dribles)` : ''}`);
    }
    if (Number(s.bolas_na_trave || 0) > 0) linhas.push(`Bolas na trave: ${fmtInt(s.bolas_na_trave)}`);
    if (linhas.length) secoes.push({ titulo: 'Produção ofensiva (ataque)', itens: linhas });
  }

  if (blocosAtivos.includes('defesa')) {
    const linhas = [];
    if (ehGk) {
      linhas.push(`Defesas realizadas: ${fmtInt(s.defesas_goleiro)} (sendo ${fmtInt(s.defesas_dentro_area)} em chutes de dentro da área)`);
      linhas.push(`Gols sofridos: ${golsSofridos} em ${jogos} jogos`);
      if (Number(s.penaltis_defendidos || 0) > 0) linhas.push(`Pênaltis defendidos: ${fmtInt(s.penaltis_defendidos)}`);
      if (Number(s.saidas_alto_seguras || 0) > 0) linhas.push(`Saídas pelo alto seguras: ${fmtInt(s.saidas_alto_seguras)}`);
    } else {
      if (Number(s.total_desarmes || 0) > 0) {
        linhas.push(`Desarmes: ${fmtInt(s.total_desarmes)}${Number(s.desarmes_ganhos || 0) > 0 ? ` (${fmtInt(s.desarmes_ganhos)} vencidos)` : ''}`);
      }
      if (Number(s.interceptacoes || 0) > 0) linhas.push(`Interceptações de passes adversários: ${fmtInt(s.interceptacoes)}`);
      if (Number(s.recuperacoes_bola || 0) > 0) linhas.push(`Bolas recuperadas: ${fmtInt(s.recuperacoes_bola)}`);
      if (Number(s.cortes || 0) > 0) linhas.push(`Cortes defensivos: ${fmtInt(s.cortes)}`);
      if (Number(s.bloqueios_defensivos || 0) > 0) linhas.push(`Chutes bloqueados: ${fmtInt(s.bloqueios_defensivos)}`);
      if (duelosChaoPct != null) linhas.push(`Duelos vencidos no chão: ${fmtNum(duelosChaoPct, 0)}% (${fmtInt(s.duelos_terrestres_ganhos)} vencidos)`);
      if (duelosAereosPct != null) linhas.push(`Duelos aéreos vencidos: ${fmtNum(duelosAereosPct, 0)}% (${fmtInt(s.duelos_aereos_ganhos)} vencidos)`);
    }
    if (!linhas.length) linhas.push('Ações defensivas registradas são discretas para a posição/recorte selecionado.');
    secoes.push({ titulo: ehGk ? 'Segurança no gol (defesa)' : 'Entrega defensiva e marcação', itens: linhas });
  }

  if (blocosAtivos.includes('fisico')) {
    const linhas = [];
    if (s.distancia_media_km != null) linhas.push(`Distância média percorrida por jogo: ${fmtNum(s.distancia_media_km, 2)} km`);
    if (s.sprints_medio != null) linhas.push(`Arrancadas em velocidade máxima: média de ${fmtNum(s.sprints_medio, 1)} por partida`);
    if (s.velocidade_maxima_kmh != null) linhas.push(`Velocidade máxima atingida em campo: ${fmtNum(s.velocidade_maxima_kmh, 1)} km/h`);
    if (s.velocidade_media_kmh != null) linhas.push(`Velocidade média em jogo: ${fmtNum(s.velocidade_media_kmh, 1)} km/h`);
    if (Number(s.corridas_alta_intensidade || 0) > 0) linhas.push(`Corridas em alta intensidade: ${fmtInt(s.corridas_alta_intensidade)} no período`);
    if (s.maior_progressao_conducao_m != null) linhas.push(`Maior arrancada conduzindo a bola: ${fmtNum(s.maior_progressao_conducao_m, 1)} metros`);
    if (!linhas.length) linhas.push('Medições físicas (GPS/velocidade) ainda não registradas para este recorte.');
    secoes.push({ titulo: 'Desempenho físico e velocidade', itens: linhas });
  }

  if (blocosAtivos.includes('criacao')) {
    const linhas = [];
    if (Number(s.total_passes || 0) > 0) {
      linhas.push(`Passes certos: ${fmtInt(s.passes_certos)} de ${fmtInt(s.total_passes)}${acertoPasses != null ? ` (${fmtNum(acertoPasses, 1)}% de acerto)` : ''}`);
    }
    if (passesAtaquePct != null) linhas.push(`Precisão de passes no campo de ataque: ${fmtNum(passesAtaquePct, 1)}%`);
    if (Number(s.passes_decisivos || 0) > 0) linhas.push(`Passes que geraram finalização: ${fmtInt(s.passes_decisivos)}`);
    if (Number(s.bolas_longas_certas || 0) > 0) {
      linhas.push(`Lançamentos longos certos: ${fmtInt(s.bolas_longas_certas)}${bolasLongasPct != null ? ` (${fmtNum(bolasLongasPct, 0)}% de acerto)` : ''}`);
    }
    if (Number(s.cruzamentos_certos || 0) > 0) linhas.push(`Cruzamentos certos: ${fmtInt(s.cruzamentos_certos)}`);
    if (Number(s.conducoes_progressivas || 0) > 0) linhas.push(`Arrancadas levando o time ao ataque com a bola: ${fmtInt(s.conducoes_progressivas)}`);
    if (Number(s.acoes_com_bola || 0) > 0 && jogos > 0) linhas.push(`Participação no jogo: média de ${fmtNum(Number(s.acoes_com_bola) / jogos, 1)} toques na bola por partida`);
    if (linhas.length) secoes.push({ titulo: 'Qualidade de passe e construção', itens: linhas });
  }

  if (blocosAtivos.includes('potencial')) {
    const linhas = [];
    if (a.tem_modelo_talento && a.score_atual != null) {
      const potVal = pr.eh_veterano ? (pr.score_3anos_esperado ?? a.potencial) : (pr.score_pico_esperado ?? a.potencial);
      linhas.push(`Índice de desempenho atual: ${fmtNum(a.score_atual, 1)} de 100`);
      linhas.push(`${pr.eh_veterano ? 'Projeção para os próximos 3 anos' : 'Potencial máximo estimado'}: ${fmtNum(potVal, 1)} de 100`);
      if (a.tier?.label) linhas.push(`Prateleira estimada: ${a.tier.label}`);
      if (pr.idade_pico_esperado && !pr.eh_veterano) linhas.push(`Pico de carreira previsto por volta dos ${pr.idade_pico_esperado} anos`);
    }
    if (a.valor_mercado) linhas.push(`Valor de mercado estimado: ${fmtMoney(a.valor_mercado, a.moeda_mercado)}`);
    if (a.tendencia) linhas.push(`Momento recente: ${a.tendencia}`);
    if ((a.pontos_fortes || []).length) linhas.push(`Principais virtudes: ${a.pontos_fortes.slice(0, 3).join(', ')}`);
    if (linhas.length) secoes.push({ titulo: 'Potencial, evolução e mercado', itens: linhas });
  }

  return {
    nome: a.nome_jogador || 'Jogador',
    subtitulo: [a.posicao, a.idade != null ? `${Math.floor(a.idade)} anos` : null, a.clube_atual || a.clube].filter(Boolean).join(' · '),
    imagemUrl: a.url_foto || '',
    imagemTipo: 'foto oficial do jogador',
    escudoSecundarioUrl: a.url_escudo_atual || a.url_escudo || '',
    clubeNome: a.clube_atual || a.clube || '',
    secoes,
    destaqueNumerico: ehGk
      ? `${jogos} jogos · ${fmtInt(s.defesas_goleiro)} defesas`
      : `${jogos} jogos · ${gols} gols · ${assist} assistências`,
  };
}

// ============================================================================
// MONTAGEM DO PROMPT FINAL + LEGENDA SUGERIDA
// ============================================================================
function montarPromptFinal(cfg, conjuntos) {
  const platObj = PLATAFORMAS.find(p => p.id === cfg.plataforma) || PLATAFORMAS[0];
  const midiaObj = MIDIAS.find(m => m.id === cfg.midia) || MIDIAS[0];
  const formatos = (FORMATOS_MAP[cfg.plataforma] || FORMATOS_MAP.instagram)[cfg.midia] || [];
  const fmtObj = formatos.find(f => f.id === cfg.formato) || formatos[0];
  const temaObj = TEMAS.find(t => t.id === cfg.tema) || TEMAS[0];
  const aprObj = APRESENTACOES.find(a => a.id === cfg.apresentacao) || APRESENTACOES[0];
  const tomObj = TONS.find(t => t.id === cfg.tom) || TONS[0];

  const ehClube = cfg.tipo === 'clube';
  const principal = conjuntos[0];
  const secundario = conjuntos[1];

  // Sugestão de manchete direta e sem jargão
  let mancheteSugerida = '';
  if (cfg.escopo === 'comparacao' && secundario) {
    mancheteSugerida = cfg.tom === 'debate'
      ? `${principal.nome.toUpperCase()} × ${secundario.nome.toUpperCase()}: QUEM SE SAI MELHOR?`
      : `${principal.nome.toUpperCase()} × ${secundario.nome.toUpperCase()} EM NÚMEROS`;
  } else if (cfg.escopo === 'temporadas') {
    const temps = conjuntos.map(c => c.rotuloPeriodo.replace(/^Temporada\s+/i, '')).join(' × ');
    mancheteSugerida = `${principal.nome.toUpperCase()}: EVOLUÇÃO (${temps})`;
  } else if (cfg.tom === 'impacto') {
    mancheteSugerida = `OS NÚMEROS IMPRESSIONANTES DE ${principal.nome.toUpperCase()}`;
  } else if (cfg.tom === 'debate') {
    mancheteSugerida = `${principal.nome.toUpperCase()} ESTÁ NO MELHOR MOMENTO? VEJA OS DADOS`;
  } else {
    mancheteSugerida = `RAIO-X: ${principal.nome.toUpperCase()}`;
  }

  // Descrição dos elementos visuais obrigatórios
  const blocoIdentidadeVisual = [
    `1. CABEÇALHO OBRIGATÓRIO NO TOPO:`,
    `   - Posicionar no topo central ou topo esquerdo a LOGO OFICIAL e o nome "FUTEBOL EM DADOS" bem legíveis.`,
    `   - Descrição da logo (também fornecida em anexo): emblema circular de uma bola de futebol em azul-marinho escuro com uma rede de pontos conectados em azul ciano na parte superior e barras crescentes de gráfico em verde esmeralda (#13B27C) na base, acompanhado do texto "FUTEBOL" em destaque e "EM DADOS" em verde esmeralda.`,
    `   - Manter área de respiro limpa no topo para que a marca não dispute espaço com a manchete.`,
    ``,
    `2. IMAGEM PRINCIPAL OBRIGATÓRIA:`,
    cfg.escopo === 'comparacao' && secundario
      ? `   - Exibir lado a lado ${ehClube ? 'os escudos oficiais de' : 'as fotos oficiais de'} ${principal.nome} e ${secundario.nome} (use as imagens anexadas como referência fiel), bem centralizados, recortados com acabamento limpo e sem sobrepor textos sobre ${ehClube ? 'os escudos' : 'os rostos'}.`
      : ehClube
        ? `   - Exibir em destaque o escudo oficial do ${principal.nome} (use a imagem anexada como referência fiel), nítido, proporcional e integrado à composição sem distorção.`
        : `   - Exibir em destaque a foto oficial de ${principal.nome}${principal.clubeNome ? ` (junto de um pequeno selo com o escudo do ${principal.clubeNome})` : ''}, usando a imagem anexada como referência fiel, com recorte limpo e rosto 100% visível sem texto por cima.`,
  ].join('\n');

  // Regras de linguagem e formato dos dados
  const estiloDados = cfg.apresentacao === 'cards'
    ? 'Organizar os dados exclusivamente em CARDS limpos e espaçados, com números grandes em destaque e legendas curtas de 2 a 5 palavras.'
    : cfg.apresentacao === 'graficos'
      ? (cfg.escopo === 'comparacao'
        ? 'Apresentar os dados principalmente em GRÁFICOS DE BARRAS COMPARATIVAS lado a lado (duas cores contrastantes) e medidores visuais fáceis de ler num relance.'
        : cfg.escopo === 'temporadas'
          ? 'Apresentar os dados principalmente em GRÁFICOS DE EVOLUÇÃO (barras por temporada ou linha de crescimento) mostrando claramente a diferença entre as temporadas.'
          : 'Apresentar os dados principalmente em GRÁFICOS VISUAIS limpos (barras horizontais, medidor circular de índice geral e pequenos indicadores gráficos).')
      : 'Combinar CARDS limpos para os números principais com GRÁFICOS visuais simples (barras comparativas, medidor de índice ou barras de progresso) para facilitar a leitura rápida.';

  const regraSemJargao = [
    `3. REGRAS OBRIGATÓRIAS DE TEXTO E CLAREZA:`,
    `   - Todos os textos devem estar em PORTUGUÊS DO BRASIL simples, natural e acessível para qualquer torcedor.`,
    `   - PROIBIDO usar termos técnicos, siglas estatísticas ou palavras em inglês (NUNCA escrever xG, xA, xGA, xPTS, PPDA, Field Tilt, Rating, Score, p90, Clean Sheets, Sprints, Key Passes, Tier).`,
    `   - ${estiloDados}`,
    `   - Usar hierarquia tipográfica limpa (título principal grande, subtítulo curto, números grandes e legendas diretas), sem poluição visual e sem blocos longos de texto.`,
    `   - Usar SOMENTE os números reais fornecidos abaixo — não inventar estatísticas extras.`,
  ].join('\n');

  // Estrutura conforme tipo de mídia (Imagem / Carrossel / Vídeo)
  let estruturaMidia = '';
  if (cfg.midia === 'imagem') {
    estruturaMidia = [
      `ESTRUTURA DA IMAGEM ÚNICA (${platObj.label} · ${fmtObj.orientacao}):`,
      `- Topo: Logo oficial + nome "FUTEBOL EM DADOS".`,
      `- Bloco superior: Manchete sugerida "${mancheteSugerida}" + subtítulo do recorte (${conjuntos.map(c => c.rotuloPeriodo).filter((v, i, a) => a.indexOf(v) === i).join(' vs ')}).`,
      `- Centro visual: ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'Escudos oficiais' : 'Fotos oficiais'} de ${principal.nome} e ${secundario.nome} frente a frente.` : `${ehClube ? 'Escudo oficial' : 'Foto oficial'} de ${principal.nome} em destaque.`}`,
      `- Corpo dos dados: Grade limpa com 4 a 6 indicadores-chave extraídos dos dados reais abaixo, em ${aprObj.label.toLowerCase()}.`,
      `- Rodapé discreto: Assinatura "Futebol em Dados" + fonte discreta e chamada curta para curtir/comentar.`,
    ].join('\n');
  } else if (cfg.midia === 'carrossel') {
    const nSlides = Number(cfg.slides || 4);
    const slidesDesc = [
      `  • Lâmina 1 (Capa): Logo e nome "FUTEBOL EM DADOS" no topo, ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'escudos' : 'fotos'} frente a frente` : `${ehClube ? 'escudo' : 'foto'} em grande destaque`}, manchete "${mancheteSugerida}", 1 número chamativo (${principal.destaqueNumerico || 'destaque principal'}) e indicação sutil "Arraste para o lado →".`,
    ];
    for (let i = 2; i < nSlides; i++) {
      slidesDesc.push(`  • Lâmina ${i} (Dados parte ${i - 1}): Manter logo "FUTEBOL EM DADOS" pequena no topo + mini ${ehClube ? 'escudo' : 'foto'} de identificação + 3 a 4 dados reais em ${aprObj.label.toLowerCase()} bem espaçados.`);
    }
    slidesDesc.push(`  • Lâmina ${nSlides} (Conclusão & Engajamento): Resumo visual com o grande destaque final, pergunta direta ao público para estimular comentários e marca "FUTEBOL EM DADOS" em destaque.`);
    estruturaMidia = [
      `ESTRUTURA DO CARROSSEL COM ${nSlides} LÂMINAS (${platObj.label} · ${fmtObj.orientacao}):`,
      `Manter a mesma identidade visual, tipografia, margens e paleta em todas as ${nSlides} lâminas para sensação de continuidade:`,
      ...slidesDesc,
    ].join('\n');
  } else {
    const dur = Number(cfg.duracao || 20);
    estruturaMidia = [
      `ROTEIRO VISUAL DE VÍDEO CURTO / MOTION GRAPHICS (${platObj.label} · ${fmtObj.orientacao} · ~${dur} segundos):`,
      `- Estilo: Motion design esportivo moderno, transições rápidas e limpas, números subindo em contagem animada e barras crescendo suavemente.`,
      `- Marca fixa: Logo oficial + nome "FUTEBOL EM DADOS" sempre visíveis no topo (respeitando a área segura de interface do ${platObj.label}, sem cobrir botões laterais ou legenda inferior).`,
      `- Cena 1 (0s–3s · Gancho): Entrada impactante com ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'os escudos' : 'as fotos'} de ${principal.nome} e ${secundario.nome}` : `${ehClube ? 'o escudo' : 'a foto'} de ${principal.nome}`} + manchete animada "${mancheteSugerida}".`,
      `- Cena 2 (3s–${Math.round(dur * 0.55)}s · Principais números): Cards e gráficos animados surgindo um a um com os primeiros dados reais abaixo, texto grande fácil de ler em tela de celular.`,
      `- Cena 3 (${Math.round(dur * 0.55)}s–${Math.round(dur * 0.85)}s · Aprofundamento): Segundo bloco de gráficos/comparativos com o dado mais surpreendente em destaque verde esmeralda (#13B27C).`,
      `- Cena 4 (${Math.round(dur * 0.85)}s–${dur}s · Fechamento): Tela final limpa com a logo "FUTEBOL EM DADOS", pergunta rápida para comentários e resumo visual.`,
    ].join('\n');
  }

  // Bloco de DADOS REAIS
  const blocosDados = conjuntos.map(item => {
    const cab = `▶ ${item.nome.toUpperCase()} (${item.rotuloPeriodo})${item.subtitulo ? ` — ${item.subtitulo}` : ''}`;
    const corpo = item.secoes.map(sec => {
      return `  [${sec.titulo}]\n` + sec.itens.map(l => `   - ${l}`).join('\n');
    }).join('\n');
    return `${cab}\n${corpo}`;
  }).join('\n\n');

  const promptTexto = [
    `Crie uma ${cfg.midia === 'video' ? 'peça em vídeo curto com gráficos animados' : cfg.midia === 'carrossel' ? `série em carrossel de ${cfg.slides || 4} artes` : 'arte gráfica profissional'} para publicação no ${platObj.label} em formato ${fmtObj.orientacao}, seguindo rigorosamente as diretrizes abaixo:`,
    ``,
    `=== IDENTIDADE E ELEMENTOS OBRIGATÓRIOS ===`,
    blocoIdentidadeVisual,
    ``,
    regraSemJargao,
    ``,
    `=== DIREÇÃO VISUAL E TOM ===`,
    `- Estilo visual: ${temaObj.label} — ${temaObj.desc}.`,
    `- Tom da comunicação: ${tomObj.label} (${tomObj.desc}).`,
    `- Manchete sugerida: "${mancheteSugerida}"`,
    cfg.observacao?.trim() ? `- Orientação especial do criador: ${cfg.observacao.trim()}` : null,
    ``,
    `=== FORMATO E COMPOSIÇÃO ===`,
    estruturaMidia,
    ``,
    `=== DADOS REAIS PARA COLOCAR NA ARTE (USAR EXATAMENTE ESTES NÚMEROS) ===`,
    blocosDados,
    ``,
    `=== ACABAMENTO FINAL ===`,
    `- Alinhamento impecável, alto contraste nos números, zero erros de ortografia em português do Brasil, visual digno de grande perfil esportivo profissional.`,
  ].filter(v => v !== null).join('\n');

  // Legenda pronta para rede social
  const primeiroResumo = principal.secoes[0]?.itens?.slice(0, 3) || [];
  const tags = [
    '#FutebolEmDados',
    `#${principal.nome.replace(/[^a-zA-Z0-9À-ÿ]/g, '')}`,
    secundario ? `#${secundario.nome.replace(/[^a-zA-Z0-9À-ÿ]/g, '')}` : null,
    '#Futebol',
    '#EstatisticasDeFutebol',
  ].filter(Boolean).join(' ');

  let chamadaFinal = cfg.tom === 'debate'
    ? (cfg.escopo === 'comparacao' && secundario
      ? `E aí, qual dos dois você prefere? Conta nos comentários! 👇`
      : `Esses números te surpreenderam? Deixa sua opinião nos comentários! 👇`)
    : `Siga o Futebol em Dados para mais análises simples e diretas! ⚽📊`;

  const legenda = [
    `${mancheteSugerida} ⚽📊`,
    ``,
    ...(cfg.escopo === 'comparacao' && secundario
      ? [
        `Colocamos ${principal.nome} e ${secundario.nome} lado a lado nos números reais:`,
        `• ${principal.nome}: ${principal.destaqueNumerico || primeiroResumo[0] || ''}`,
        `• ${secundario.nome}: ${secundario.destaqueNumerico || secundario.secoes[0]?.itens?.[0] || ''}`,
      ]
      : primeiroResumo.map(l => `• ${l}`)),
    ``,
    chamadaFinal,
    ``,
    tags,
  ].join('\n');

  return { promptTexto, legenda, mancheteSugerida };
}

// ============================================================================
// MODAL INTERATIVO (WIZARD DE 4 ETAPAS)
// ============================================================================
export function abrirGeradorPublicacao({ tipo, data, temporadaAtual = '', clubeFiltroAtual = '' }) {
  const ehClube = tipo === 'clube';
  const idEntidade = ehClube ? data.clube?.id_clube : data.perfil?.id_jogador;
  const nomeEntidade = ehClube ? (data.clube?.clube || 'Clube') : (data.perfil?.nome_jogador || 'Jogador');
  const temporadasDisp = ehClube ? (data.temporadas || []) : (data.opcoes_temporadas || []);
  const clubesDispJogador = ehClube ? [] : (data.opcoes_clubes || []);
  const tempPadrao = temporadaAtual || temporadasDisp[0] || '';

  const state = {
    step: 1,
    tipo,
    plataforma: 'instagram',
    midia: 'imagem',
    formato: '4:5',
    slides: 4,
    duracao: 20,
    escopo: 'individual', // 'individual' | 'temporadas' | 'comparacao'
    periodo: tempPadrao ? 'atual' : 'todas', // 'atual' | 'todas'
    temporadaSelecionada: tempPadrao,
    clubeRecorte: clubeFiltroAtual || '',
    temporadasComparar: temporadasDisp.slice(0, Math.min(2, temporadasDisp.length)),
    comparado: null, // { id, nome, subtitulo, imagemUrl }
    buscaComparado: '',
    resultadosBusca: [],
    buscando: false,
    foco: 'principais',
    blocosCustom: ['principais', 'ataque'],
    apresentacao: 'misto',
    tema: 'escuro',
    tom: 'informativo',
    observacao: '',
    gerando: false,
    erroGeracao: '',
    resultado: null, // { promptTexto, legenda, referencias }
  };

  // Remove modal anterior se houver
  document.getElementById('sm-pub-modal-root')?.remove();
  const overlay = document.createElement('div');
  overlay.id = 'sm-pub-modal-root';
  overlay.className = 'sm-pub-overlay';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  overlay.setAttribute('aria-label', `Gerar publicação — ${nomeEntidade}`);
  document.body.appendChild(overlay);
  document.body.classList.add('sm-modal-open');

  function fechar() {
    overlay.remove();
    document.body.classList.remove('sm-modal-open');
    window.removeEventListener('keydown', onEsc);
  }
  function onEsc(ev) {
    if (ev.key === 'Escape') fechar();
  }
  window.addEventListener('keydown', onEsc);
  overlay.addEventListener('click', ev => {
    if (ev.target === overlay) fechar();
  });

  function sincronizarFormatoPadrao() {
    const lista = ((FORMATOS_MAP[state.plataforma] || FORMATOS_MAP.instagram)[state.midia]) || [];
    if (!lista.some(f => f.id === state.formato)) {
      state.formato = (lista.find(f => f.rec) || lista[0])?.id || '4:5';
    }
  }

  function getBlocosAtivos() {
    if (state.foco === 'personalizado') {
      return state.blocosCustom.length ? state.blocosCustom : ['principais'];
    }
    return [state.foco];
  }

  let searchTimer = null;
  async function buscarEntidadeComparacao(termo) {
    const q = termo.trim();
    if (q.length < 2) {
      state.resultadosBusca = [];
      state.buscando = false;
      renderSearchResultsOnly();
      return;
    }
    state.buscando = true;
    renderSearchResultsOnly();
    try {
      if (ehClube) {
        const res = await fetch(`/api/clubes?busca=${encodeURIComponent(q)}`);
        const json = await res.json();
        state.resultadosBusca = (json.clubes || [])
          .filter(c => Number(c.id_clube) !== Number(idEntidade))
          .slice(0, 8)
          .map(c => ({
            id: c.id_clube,
            nome: c.clube,
            subtitulo: [c.campeonato, c.pais].filter(Boolean).join(' · '),
            imagemUrl: c.url_escudo || `/api/img/team/${c.id_clube}`,
          }));
      } else {
        const res = await fetch(`/api/jogadores?nome=${encodeURIComponent(q)}&por_pagina=10&incluir_filtros=false`);
        const json = await res.json();
        state.resultadosBusca = (json.itens || [])
          .filter(j => Number(j.id_jogador) !== Number(idEntidade))
          .slice(0, 8)
          .map(j => ({
            id: j.id_jogador,
            nome: j.nome_jogador,
            subtitulo: [j.clube_atual || j.clube, j.posicao, j.idade != null ? `${Math.floor(j.idade)}a` : null].filter(Boolean).join(' · '),
            imagemUrl: j.url_foto || `/api/img/player/${j.id_jogador}`,
          }));
      }
    } catch {
      state.resultadosBusca = [];
    } finally {
      state.buscando = false;
      renderSearchResultsOnly();
    }
  }

  function renderSearchResultsOnly() {
    const box = overlay.querySelector('#sm-pub-search-results');
    if (!box) return;
    if (state.buscando) {
      box.innerHTML = `<div class="sm-pub-search-msg">Buscando ${ehClube ? 'clubes' : 'jogadores'}…</div>`;
      return;
    }
    if (!state.buscaComparado.trim() || state.buscaComparado.trim().length < 2) {
      box.innerHTML = '';
      return;
    }
    if (!state.resultadosBusca.length) {
      box.innerHTML = `<div class="sm-pub-search-msg">Nenhum ${ehClube ? 'clube' : 'jogador'} encontrado para "${esc(state.buscaComparado)}".</div>`;
      return;
    }
    box.innerHTML = state.resultadosBusca.map(item => `
      <button type="button" class="sm-pub-search-item" data-pick-comp="${item.id}">
        <img src="${esc(item.imagemUrl)}" alt="${esc(item.nome)}" class="${ehClube ? 'sm-crest sm-crest-sm' : 'sm-avatar sm-avatar-sm'}">
        <div class="sm-pub-search-meta">
          <strong>${esc(item.nome)}</strong>
          <span>${esc(item.subtitulo)}</span>
        </div>
        <span class="sm-pub-pick-tag">Selecionar</span>
      </button>
    `).join('');

    box.querySelectorAll('[data-pick-comp]').forEach(btn => {
      btn.addEventListener('click', () => {
        const picked = state.resultadosBusca.find(x => String(x.id) === btn.dataset.pickComp);
        if (picked) {
          state.comparado = picked;
          state.buscaComparado = '';
          state.resultadosBusca = [];
          render();
        }
      });
    });
  }

  async function fetchClubePayload(clubeId, tempParam) {
    const q = tempParam ? `?temporada=${encodeURIComponent(tempParam)}` : '';
    const res = await fetch(`/api/clube/${clubeId}${q}`);
    if (!res.ok) throw new Error('Não foi possível carregar os dados do clube para o recorte selecionado.');
    return res.json();
  }

  async function fetchJogadorPayload(jogadorId, tempParam, clubeIdParam) {
    const p = new URLSearchParams();
    if (tempParam && tempParam !== 'todas') p.set('temporada', tempParam);
    if (clubeIdParam) p.set('clube_id', String(clubeIdParam));
    const qs = p.toString();
    const res = await fetch(`/api/jogador/${jogadorId}${qs ? `?${qs}` : ''}`);
    if (!res.ok) throw new Error('Não foi possível carregar os dados do jogador para o recorte selecionado.');
    return res.json();
  }

  async function gerarPrompt() {
    if (state.escopo === 'temporadas' && state.temporadasComparar.length < 2) {
      state.erroGeracao = 'Selecione pelo menos 2 temporadas para fazer a comparação.';
      state.step = 2;
      render();
      return;
    }
    if (state.escopo === 'comparacao' && !state.comparado) {
      state.erroGeracao = `Escolha um segundo ${ehClube ? 'clube' : 'jogador'} para realizar a comparação.`;
      state.step = 2;
      render();
      return;
    }

    state.gerando = true;
    state.erroGeracao = '';
    state.step = 4;
    render();

    try {
      const blocos = getBlocosAtivos();
      const conjuntos = [];
      const referencias = [
        {
          label: 'Logo oficial — Futebol em Dados',
          url: '/static/img/logo.png',
          filename: 'logo-futebol-em-dados.png',
          ehLogo: true,
        },
      ];

      if (ehClube) {
        if (state.escopo === 'temporadas') {
          const payloads = await Promise.all(
            state.temporadasComparar.map(t => (t === data.temporada ? Promise.resolve(data) : fetchClubePayload(idEntidade, t)))
          );
          payloads.forEach((pl, idx) => {
            const m = extrairMetricasClube(pl, blocos);
            m.rotuloPeriodo = `Temporada ${state.temporadasComparar[idx]}`;
            conjuntos.push(m);
          });
        } else if (state.escopo === 'comparacao') {
          const tempParam = state.periodo === 'todas' ? 'todas' : state.temporadaSelecionada;
          const [plA, plB] = await Promise.all([
            tempParam === data.temporada ? Promise.resolve(data) : fetchClubePayload(idEntidade, tempParam),
            fetchClubePayload(state.comparado.id, tempParam),
          ]);
          const mA = extrairMetricasClube(plA, blocos);
          mA.rotuloPeriodo = formatPeriodoLabel(state.periodo, plA.temporada);
          const mB = extrairMetricasClube(plB, blocos);
          mB.rotuloPeriodo = formatPeriodoLabel(state.periodo, plB.temporada);
          conjuntos.push(mA, mB);
        } else {
          const tempParam = state.periodo === 'todas' ? 'todas' : state.temporadaSelecionada;
          const plA = tempParam === data.temporada ? data : await fetchClubePayload(idEntidade, tempParam);
          const mA = extrairMetricasClube(plA, blocos);
          mA.rotuloPeriodo = formatPeriodoLabel(state.periodo, plA.temporada);
          conjuntos.push(mA);
        }

        referencias.push({
          label: `Escudo — ${conjuntos[0].nome}`,
          url: conjuntos[0].imagemUrl || `/api/img/team/${idEntidade}`,
          filename: `escudo-${conjuntos[0].nome.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.png`,
        });
        if (state.escopo === 'comparacao' && conjuntos[1]) {
          referencias.push({
            label: `Escudo — ${conjuntos[1].nome}`,
            url: conjuntos[1].imagemUrl || `/api/img/team/${state.comparado.id}`,
            filename: `escudo-${conjuntos[1].nome.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.png`,
          });
        }
      } else {
        // JOGADOR
        if (state.escopo === 'temporadas') {
          const payloads = await Promise.all(
            state.temporadasComparar.map(t => fetchJogadorPayload(idEntidade, t, state.clubeRecorte))
          );
          payloads.forEach((pl, idx) => {
            const m = extrairMetricasJogador(pl, blocos);
            m.rotuloPeriodo = `Temporada ${state.temporadasComparar[idx]}`;
            conjuntos.push(m);
          });
        } else if (state.escopo === 'comparacao') {
          const tempParam = state.periodo === 'todas' ? '' : state.temporadaSelecionada;
          const [plA, plB] = await Promise.all([
            fetchJogadorPayload(idEntidade, tempParam, state.clubeRecorte),
            fetchJogadorPayload(state.comparado.id, tempParam, ''),
          ]);
          const mA = extrairMetricasJogador(plA, blocos);
          mA.rotuloPeriodo = formatPeriodoLabel(state.periodo, tempParam);
          // Se o 2º jogador não tiver jogos naquela temporada exata, faz fallback para todas as temporadas
          let plBFinal = plB;
          let rotuloB = formatPeriodoLabel(state.periodo, tempParam);
          if (tempParam && Number(plB.resumo_filtrado?.jogos || 0) === 0) {
            plBFinal = await fetchJogadorPayload(state.comparado.id, '', '');
            rotuloB = 'Todas as temporadas disponíveis';
          }
          const mB = extrairMetricasJogador(plBFinal, blocos);
          mB.rotuloPeriodo = rotuloB;
          conjuntos.push(mA, mB);
        } else {
          const tempParam = state.periodo === 'todas' ? '' : state.temporadaSelecionada;
          const precisaBuscar = (tempParam !== (data.temporada_ativa || '')) || (String(state.clubeRecorte || '') !== String(data.clube_ativo || ''));
          const plA = precisaBuscar ? await fetchJogadorPayload(idEntidade, tempParam, state.clubeRecorte) : data;
          const mA = extrairMetricasJogador(plA, blocos);
          mA.rotuloPeriodo = formatPeriodoLabel(state.periodo, tempParam);
          conjuntos.push(mA);
        }

        referencias.push({
          label: `Foto — ${conjuntos[0].nome}`,
          url: conjuntos[0].imagemUrl || `/api/img/player/${idEntidade}`,
          filename: `foto-${conjuntos[0].nome.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.png`,
        });
        if (state.escopo === 'comparacao' && conjuntos[1]) {
          referencias.push({
            label: `Foto — ${conjuntos[1].nome}`,
            url: conjuntos[1].imagemUrl || `/api/img/player/${state.comparado.id}`,
            filename: `foto-${conjuntos[1].nome.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.png`,
          });
        }
      }

      const gerado = montarPromptFinal(state, conjuntos);
      state.resultado = { ...gerado, referencias };
    } catch (err) {
      state.erroGeracao = err.message || 'Erro ao coletar dados para gerar o prompt.';
    } finally {
      state.gerando = false;
      render();
    }
  }

  function renderStep1() {
    sincronizarFormatoPadrao();
    const formatos = ((FORMATOS_MAP[state.plataforma] || FORMATOS_MAP.instagram)[state.midia]) || [];
    return `
      <div class="sm-pub-section">
        <label class="sm-pub-q">1. Onde a publicação será postada?</label>
        <div class="sm-pub-options sm-pub-cols-3">
          ${PLATAFORMAS.map(p => `
            <button type="button" class="sm-pub-opt ${state.plataforma === p.id ? 'active' : ''}" data-plat="${p.id}">
              <strong>${esc(p.label)}</strong>
              <small>${esc(p.desc)}</small>
            </button>`).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <label class="sm-pub-q">2. Será imagem estática, carrossel ou vídeo?</label>
        <div class="sm-pub-options sm-pub-cols-3">
          ${MIDIAS.map(m => `
            <button type="button" class="sm-pub-opt ${state.midia === m.id ? 'active' : ''}" data-midia="${m.id}">
              <strong>${esc(m.label)}</strong>
              <small>${esc(m.desc)}</small>
            </button>`).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <label class="sm-pub-q">3. Formato e proporção da arte</label>
        <div class="sm-pub-options sm-pub-cols-${Math.min(3, formatos.length)}">
          ${formatos.map(f => `
            <button type="button" class="sm-pub-opt ${state.formato === f.id ? 'active' : ''}" data-fmt="${esc(f.id)}">
              <strong>${esc(f.label)}</strong>
              ${f.rec ? '<small style="color:var(--df-win)">Recomendado</small>' : '<small>Formato alternativo</small>'}
            </button>`).join('')}
        </div>
      </div>

      ${state.midia === 'carrossel' ? `
        <div class="sm-pub-section">
          <label class="sm-pub-q">Quantas lâminas terá o carrossel?</label>
          <div class="sm-pub-pills">
            ${[3, 4, 5].map(n => `<button type="button" class="df-pill ${state.slides === n ? 'active' : ''}" data-slides="${n}">${n} lâminas</button>`).join('')}
          </div>
        </div>` : ''}

      ${state.midia === 'video' ? `
        <div class="sm-pub-section">
          <label class="sm-pub-q">Qual a duração aproximada do vídeo?</label>
          <div class="sm-pub-pills">
            ${[15, 20, 30].map(s => `<button type="button" class="df-pill ${state.duracao === s ? 'active' : ''}" data-dur="${s}">${s} segundos</button>`).join('')}
          </div>
        </div>` : ''}
    `;
  }

  function renderStep2() {
    const temVariasTemps = temporadasDisp.length >= 2;
    return `
      ${state.erroGeracao ? `<div class="sm-pub-alert">${esc(state.erroGeracao)}</div>` : ''}

      <div class="sm-pub-section">
        <label class="sm-pub-q">1. Qual o escopo da publicação?</label>
        <div class="sm-pub-options sm-pub-cols-3">
          <button type="button" class="sm-pub-opt ${state.escopo === 'individual' ? 'active' : ''}" data-escopo="individual">
            <strong>Somente ${ehClube ? 'este clube' : 'este jogador'}</strong>
            <small>Destaque individual para ${esc(nomeEntidade)}</small>
          </button>
          <button type="button" class="sm-pub-opt ${state.escopo === 'temporadas' ? 'active' : ''}" data-escopo="temporadas" ${!temVariasTemps ? 'disabled title="Apenas 1 temporada registrada"' : ''}>
            <strong>Comparar temporadas</strong>
            <small>${temVariasTemps ? `Evolução de ${esc(nomeEntidade)} entre temporadas` : 'Apenas 1 temporada disponível'}</small>
          </button>
          <button type="button" class="sm-pub-opt ${state.escopo === 'comparacao' ? 'active' : ''}" data-escopo="comparacao">
            <strong>Comparar ${ehClube ? 'entre clubes' : 'entre jogadores'}</strong>
            <small>Duelo lado a lado com outro ${ehClube ? 'clube' : 'atleta'} da base</small>
          </button>
        </div>
      </div>

      ${state.escopo === 'temporadas' ? `
        <div class="sm-pub-section">
          <label class="sm-pub-q">2. Quais temporadas deseja comparar? (escolha 2 a 4)</label>
          <div class="sm-pub-pills">
            ${temporadasDisp.map(t => {
              const sel = state.temporadasComparar.includes(t);
              return `<button type="button" class="df-pill ${sel ? 'active' : ''}" data-toggle-temp="${esc(t)}">${esc(t)}</button>`;
            }).join('')}
          </div>
          <small class="df-muted" style="display:block;margin-top:6px;">Selecionadas: ${state.temporadasComparar.length ? state.temporadasComparar.map(esc).join(' × ') : 'nenhuma'}</small>
        </div>` : `
        <div class="sm-pub-section">
          <label class="sm-pub-q">2. Qual período de dados deseja utilizar?</label>
          <div class="sm-pub-options sm-pub-cols-2">
            <button type="button" class="sm-pub-opt ${state.periodo === 'atual' ? 'active' : ''}" data-periodo="atual">
              <strong>Somente uma temporada</strong>
              <small>Foco na temporada atual ou escolhida abaixo</small>
            </button>
            <button type="button" class="sm-pub-opt ${state.periodo === 'todas' ? 'active' : ''}" data-periodo="todas">
              <strong>Todas as temporadas</strong>
              <small>Soma/média do histórico completo no banco</small>
            </button>
          </div>
          ${state.periodo === 'atual' && temporadasDisp.length ? `
            <div style="margin-top:12px;display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              <label for="sm-pub-temp-sel" class="df-muted" style="font-size:12px;font-weight:700;">Temporada:</label>
              <select id="sm-pub-temp-sel" class="sm-pub-select">
                ${temporadasDisp.map(t => `<option value="${esc(t)}" ${state.temporadaSelecionada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
              </select>
            </div>` : ''}
        </div>`}

      ${!ehClube && clubesDispJogador.length > 1 ? `
        <div class="sm-pub-section">
          <label class="sm-pub-q">Recorte por clube / seleção do atleta</label>
          <select id="sm-pub-clube-recorte" class="sm-pub-select">
            <option value="">Todos os clubes e seleções (${clubesDispJogador.length})</option>
            ${clubesDispJogador.map(c => `<option value="${c.id_clube}" ${String(state.clubeRecorte) === String(c.id_clube) ? 'selected' : ''}>${esc(c.clube)}${c.eh_selecao ? ' (Seleção)' : ''} · ${c.jogos} jogos</option>`).join('')}
          </select>
        </div>` : ''}

      ${state.escopo === 'comparacao' ? `
        <div class="sm-pub-section">
          <label class="sm-pub-q">3. Escolha o segundo ${ehClube ? 'clube' : 'jogador'} para comparar com ${esc(nomeEntidade)}</label>
          ${state.comparado ? `
            <div class="sm-pub-picked">
              <img src="${esc(state.comparado.imagemUrl)}" alt="${esc(state.comparado.nome)}" class="${ehClube ? 'sm-crest sm-crest-md' : 'sm-avatar sm-avatar-sm'}">
              <div style="flex:1;min-width:0;">
                <strong>${esc(state.comparado.nome)}</strong>
                <div class="df-muted" style="font-size:12px;">${esc(state.comparado.subtitulo)}</div>
              </div>
              <button type="button" class="df-pill" id="sm-pub-clear-comp">Trocar</button>
            </div>` : `
            <input type="search" id="sm-pub-comp-input" class="sm-pub-input" value="${esc(state.buscaComparado)}" placeholder="Digite o nome do ${ehClube ? 'clube' : 'jogador'} (ex: ${ehClube ? 'Real Madrid, Flamengo…' : 'Vinícius Júnior, Pedri…'})" autocomplete="off">
            <div id="sm-pub-search-results" class="sm-pub-search-results"></div>`}
        </div>` : ''}
    `;
  }

  function renderStep3() {
    const blocos = getBlocosFoco(tipo);
    const blocosIndividuais = blocos.filter(b => b.id !== 'personalizado');
    return `
      <div class="sm-pub-section">
        <label class="sm-pub-q">1. Quais dados devem aparecer na publicação?</label>
        <div class="sm-pub-options sm-pub-cols-2">
          ${blocos.map(b => `
            <button type="button" class="sm-pub-opt ${state.foco === b.id ? 'active' : ''}" data-foco="${b.id}">
              <strong>${esc(b.label)}</strong>
              <small>${esc(b.desc)}</small>
            </button>`).join('')}
        </div>

        ${state.foco === 'personalizado' ? `
          <div class="sm-pub-custom-box">
            <div class="df-muted" style="font-size:12px;font-weight:700;margin-bottom:8px;">Marque os blocos que deseja combinar:</div>
            <div class="sm-pub-pills">
              ${blocosIndividuais.map(b => `
                <button type="button" class="df-pill ${state.blocosCustom.includes(b.id) ? 'active' : ''}" data-custom-bloco="${b.id}">${esc(b.label)}</button>
              `).join('')}
            </div>
          </div>` : ''}
      </div>

      <div class="sm-pub-section">
        <label class="sm-pub-q">2. Como deseja mostrar os dados na arte?</label>
        <div class="sm-pub-options sm-pub-cols-3">
          ${APRESENTACOES.map(a => `
            <button type="button" class="sm-pub-opt ${state.apresentacao === a.id ? 'active' : ''}" data-apr="${a.id}">
              <strong>${esc(a.label)}</strong>
              <small>${esc(a.desc)}</small>
            </button>`).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <label class="sm-pub-q">3. Visual e tom da publicação</label>
        <div class="sm-pub-options sm-pub-cols-3" style="margin-bottom:10px;">
          ${TEMAS.map(t => `
            <button type="button" class="sm-pub-opt ${state.tema === t.id ? 'active' : ''}" data-tema="${t.id}">
              <strong>${esc(t.label)}</strong>
              <small>${esc(t.desc)}</small>
            </button>`).join('')}
        </div>
        <div class="sm-pub-pills">
          ${TONS.map(t => `<button type="button" class="df-pill ${state.tom === t.id ? 'active' : ''}" data-tom="${t.id}" title="${esc(t.desc)}">${esc(t.label)}</button>`).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <label class="sm-pub-q" for="sm-pub-obs">4. Algum detalhe ou ângulo extra? (opcional)</label>
        <input type="text" id="sm-pub-obs" class="sm-pub-input" value="${esc(state.observacao)}" placeholder="Ex: destacar a pouca idade, enfatizar a sequência sem derrotas, focar no próximo clássico…">
      </div>
    `;
  }

  function renderStep4() {
    if (state.gerando) {
      return `<div class="sm-pub-loading">Reunindo os dados reais do banco e montando seu prompt personalizado…</div>`;
    }
    if (state.erroGeracao) {
      return `<div class="sm-pub-alert">${esc(state.erroGeracao)}</div>`;
    }
    if (!state.resultado) {
      return `<div class="sm-pub-loading">Clique em "Gerar prompt" para montar a publicação.</div>`;
    }
    const { promptTexto, legenda, referencias } = state.resultado;
    return `
      <div class="sm-pub-mandatory-badge">
        ✓ Prompt validado com: <strong>Logo e nome Futebol em Dados no topo</strong> · <strong>${ehClube ? 'Escudo oficial do clube' : 'Foto oficial do jogador'}</strong> · <strong>Linguagem simples sem termos técnicos</strong>
      </div>

      <div class="sm-pub-section">
        <div class="sm-pub-res-head">
          <label class="sm-pub-q" style="margin:0;">Imagens de referência para anexar na IA</label>
          <small class="df-muted">Baixe e anexe junto ao prompt na sua IA de imagem/vídeo</small>
        </div>
        <div class="sm-pub-refs">
          ${referencias.map(ref => `
            <div class="sm-pub-ref-card">
              <img src="${esc(ref.url)}" alt="${esc(ref.label)}" class="${ref.ehLogo ? 'sm-pub-ref-logo' : ''}">
              <div class="sm-pub-ref-info">
                <strong>${esc(ref.label)}</strong>
                <a href="${esc(ref.url)}" download="${esc(ref.filename)}" class="sm-pub-dl-link">Baixar imagem ↓</a>
              </div>
            </div>
          `).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <div class="sm-pub-res-head">
          <label class="sm-pub-q" style="margin:0;">Prompt pronto para a IA de geração de imagens / vídeo</label>
          <button type="button" class="df-primary-btn" id="sm-pub-copy-prompt" style="min-height:34px;padding:6px 14px;font-size:12px;">Copiar prompt</button>
        </div>
        <textarea id="sm-pub-prompt-out" class="sm-pub-textarea" rows="13" readonly>${esc(promptTexto)}</textarea>
      </div>

      <div class="sm-pub-section">
        <div class="sm-pub-res-head">
          <label class="sm-pub-q" style="margin:0;">Legenda sugerida para a postagem</label>
          <button type="button" class="df-secondary-btn" id="sm-pub-copy-caption" style="min-height:32px;padding:5px 12px;font-size:12px;">Copiar legenda</button>
        </div>
        <textarea id="sm-pub-caption-out" class="sm-pub-textarea sm-pub-textarea-sm" rows="5" readonly>${esc(legenda)}</textarea>
      </div>
    `;
  }

  function render() {
    const passos = [
      [1, '1. Rede & Formato'],
      [2, '2. Recorte & Comparação'],
      [3, '3. Dados & Visual'],
      [4, '4. Prompt Pronto'],
    ];

    overlay.innerHTML = `
      <div class="sm-pub-modal">
        <div class="sm-pub-header">
          <div>
            <div class="sm-pub-eyebrow">FUTEBOL EM DADOS · ESTÚDIO DE PUBLICAÇÕES</div>
            <h2>Gerar publicação — ${esc(nomeEntidade)}</h2>
          </div>
          <button type="button" class="df-icon-button" id="sm-pub-close" aria-label="Fechar janela">✕</button>
        </div>

        <div class="sm-pub-steps" role="tablist">
          ${passos.map(([numP, lbl]) => `
            <button type="button" class="sm-pub-step ${state.step === numP ? 'active' : ''} ${state.step > numP ? 'done' : ''}" data-goto="${numP}" ${numP === 4 && !state.resultado && !state.gerando ? 'disabled' : ''}>
              ${esc(lbl)}
            </button>
          `).join('')}
        </div>

        <div class="sm-pub-body">
          ${state.step === 1 ? renderStep1() : state.step === 2 ? renderStep2() : state.step === 3 ? renderStep3() : renderStep4()}
        </div>

        <div class="sm-pub-footer">
          <div class="sm-pub-footer-left">
            ${state.step > 1 ? `<button type="button" class="df-secondary-btn" id="sm-pub-prev">← Voltar</button>` : `<span class="df-muted" style="font-size:12px;">Logo do Futebol em Dados e ${ehClube ? 'escudo do clube' : 'foto do jogador'} incluídos automaticamente.</span>`}
          </div>
          <div class="sm-pub-footer-right">
            ${state.step < 3 ? `<button type="button" class="df-primary-btn" id="sm-pub-next">Continuar →</button>` : ''}
            ${state.step === 3 ? `<button type="button" class="df-primary-btn" id="sm-pub-generate">Gerar prompt com dados reais ✨</button>` : ''}
            ${state.step === 4 && !state.gerando ? `<button type="button" class="df-secondary-btn" id="sm-pub-regen">Regerar</button><button type="button" class="df-primary-btn" id="sm-pub-done">Concluir</button>` : ''}
          </div>
        </div>
      </div>
    `;

    // Bind eventos globais do modal
    overlay.querySelector('#sm-pub-close')?.addEventListener('click', fechar);
    overlay.querySelector('#sm-pub-done')?.addEventListener('click', fechar);
    overlay.querySelector('#sm-pub-prev')?.addEventListener('click', () => {
      state.step = Math.max(1, state.step - 1);
      render();
    });
    overlay.querySelector('#sm-pub-next')?.addEventListener('click', () => {
      if (state.step === 2) {
        if (state.escopo === 'temporadas' && state.temporadasComparar.length < 2) {
          state.erroGeracao = 'Selecione pelo menos 2 temporadas para comparar.';
          render();
          return;
        }
        if (state.escopo === 'comparacao' && !state.comparado) {
          state.erroGeracao = `Escolha um segundo ${ehClube ? 'clube' : 'jogador'} para continuar.`;
          render();
          return;
        }
      }
      state.erroGeracao = '';
      state.step = Math.min(3, state.step + 1);
      render();
    });
    overlay.querySelector('#sm-pub-generate')?.addEventListener('click', gerarPrompt);
    overlay.querySelector('#sm-pub-regen')?.addEventListener('click', gerarPrompt);
    overlay.querySelectorAll('[data-goto]').forEach(btn => {
      btn.addEventListener('click', () => {
        const alvo = Number(btn.dataset.goto);
        if (alvo <= 3 || state.resultado) {
          state.step = alvo;
          render();
        }
      });
    });

    // Step 1 bindings
    overlay.querySelectorAll('[data-plat]').forEach(b => b.addEventListener('click', () => {
      state.plataforma = b.dataset.plat;
      if (state.plataforma === 'tiktok' && state.midia === 'imagem') state.midia = 'video';
      sincronizarFormatoPadrao();
      render();
    }));
    overlay.querySelectorAll('[data-midia]').forEach(b => b.addEventListener('click', () => {
      state.midia = b.dataset.midia;
      sincronizarFormatoPadrao();
      render();
    }));
    overlay.querySelectorAll('[data-fmt]').forEach(b => b.addEventListener('click', () => {
      state.formato = b.dataset.fmt;
      render();
    }));
    overlay.querySelectorAll('[data-slides]').forEach(b => b.addEventListener('click', () => {
      state.slides = Number(b.dataset.slides);
      render();
    }));
    overlay.querySelectorAll('[data-dur]').forEach(b => b.addEventListener('click', () => {
      state.duracao = Number(b.dataset.dur);
      render();
    }));

    // Step 2 bindings
    overlay.querySelectorAll('[data-escopo]').forEach(b => b.addEventListener('click', () => {
      if (b.disabled) return;
      state.escopo = b.dataset.escopo;
      state.erroGeracao = '';
      render();
    }));
    overlay.querySelectorAll('[data-periodo]').forEach(b => b.addEventListener('click', () => {
      state.periodo = b.dataset.periodo;
      render();
    }));
    overlay.querySelector('#sm-pub-temp-sel')?.addEventListener('change', ev => {
      state.temporadaSelecionada = ev.target.value;
    });
    overlay.querySelector('#sm-pub-clube-recorte')?.addEventListener('change', ev => {
      state.clubeRecorte = ev.target.value;
    });
    overlay.querySelectorAll('[data-toggle-temp]').forEach(b => b.addEventListener('click', () => {
      const t = b.dataset.toggleTemp;
      if (state.temporadasComparar.includes(t)) {
        state.temporadasComparar = state.temporadasComparar.filter(x => x !== t);
      } else if (state.temporadasComparar.length < 4) {
        state.temporadasComparar = [...state.temporadasComparar, t];
      } else {
        window.DF?.toast('Você pode comparar até 4 temporadas por publicação.');
      }
      state.erroGeracao = '';
      render();
    }));
    overlay.querySelector('#sm-pub-clear-comp')?.addEventListener('click', () => {
      state.comparado = null;
      render();
      overlay.querySelector('#sm-pub-comp-input')?.focus();
    });
    const compInput = overlay.querySelector('#sm-pub-comp-input');
    if (compInput) {
      compInput.addEventListener('input', () => {
        state.buscaComparado = compInput.value;
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => buscarEntidadeComparacao(compInput.value), 220);
      });
      if (state.buscaComparado.trim().length >= 2) renderSearchResultsOnly();
    }

    // Step 3 bindings
    overlay.querySelectorAll('[data-foco]').forEach(b => b.addEventListener('click', () => {
      state.foco = b.dataset.foco;
      render();
    }));
    overlay.querySelectorAll('[data-custom-bloco]').forEach(b => b.addEventListener('click', () => {
      const id = b.dataset.customBloco;
      if (state.blocosCustom.includes(id)) {
        if (state.blocosCustom.length > 1) state.blocosCustom = state.blocosCustom.filter(x => x !== id);
      } else {
        state.blocosCustom = [...state.blocosCustom, id];
      }
      render();
    }));
    overlay.querySelectorAll('[data-apr]').forEach(b => b.addEventListener('click', () => {
      state.apresentacao = b.dataset.apr;
      render();
    }));
    overlay.querySelectorAll('[data-tema]').forEach(b => b.addEventListener('click', () => {
      state.tema = b.dataset.tema;
      render();
    }));
    overlay.querySelectorAll('[data-tom]').forEach(b => b.addEventListener('click', () => {
      state.tom = b.dataset.tom;
      render();
    }));
    overlay.querySelector('#sm-pub-obs')?.addEventListener('input', ev => {
      state.observacao = ev.target.value;
    });

    // Step 4 copy bindings
    async function copiarTexto(texto, btn, labelOriginal, msgToast) {
      try {
        await navigator.clipboard.writeText(texto);
      } catch {
        const ta = document.createElement('textarea');
        ta.value = texto;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      if (btn) {
        btn.textContent = '✓ Copiado!';
        setTimeout(() => { btn.textContent = labelOriginal; }, 2000);
      }
      window.DF?.toast(msgToast);
    }

    const btnCopyPrompt = overlay.querySelector('#sm-pub-copy-prompt');
    btnCopyPrompt?.addEventListener('click', () => {
      copiarTexto(state.resultado.promptTexto, btnCopyPrompt, 'Copiar prompt', 'Prompt copiado! Cole na sua IA de imagens ou vídeo.');
    });
    const btnCopyCap = overlay.querySelector('#sm-pub-copy-caption');
    btnCopyCap?.addEventListener('click', () => {
      copiarTexto(state.resultado.legenda, btnCopyCap, 'Copiar legenda', 'Legenda copiada!');
    });
  }

  render();
}
