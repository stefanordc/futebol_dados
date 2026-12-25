/* Futebol em Dados — Assistente de Geração de Prompts para Publicações (Instagram, TikTok e X) */
import { esc, fmtNum, fmtInt, fmtMoney } from './ui.js';

const PUBLIC_LOGO_URL = 'https://raw.githubusercontent.com/stefanordc/futebol_dados/main/web_app/static/img/logo.png';
const PUBLIC_LOGO_MARK_URL = 'https://raw.githubusercontent.com/stefanordc/futebol_dados/main/web_app/static/img/logo-mark.png';

const AI_TARGETS = [
  {
    id: 'gemini',
    label: 'Gemini (Nano Banana)',
    badge: 'Google',
    desc: 'Copia o prompt e abre o Gemini',
    buildUrl: () => 'https://gemini.google.com/app',
    prefills: false,
  },
  {
    id: 'chatgpt',
    label: 'ChatGPT',
    badge: 'OpenAI',
    desc: 'Abre com prompt pronto (+ copiado)',
    buildUrl: prompt => prompt.length <= 3200
      ? `https://chatgpt.com/?q=${encodeURIComponent(prompt)}`
      : 'https://chatgpt.com/',
    prefills: true,
  },
  {
    id: 'claude',
    label: 'Claude',
    badge: 'Anthropic',
    desc: 'Abre com prompt pronto (+ copiado)',
    buildUrl: prompt => prompt.length <= 3200
      ? `https://claude.ai/new?q=${encodeURIComponent(prompt)}`
      : 'https://claude.ai/new',
    prefills: true,
  },
];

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
  {
    id: 'editorial_claro',
    label: 'Editorial Claro (Recomendado)',
    desc: 'Estilo The Athletic / Opta — fundo off-white fosco (#F4F5F7), linhas finas, zero neon e visual de design humano',
    diretriz: 'Fundo sólido off-white fosco (#F4F5F7) com granulação mínima de papel editorial, tipografia principal em azul-marinho quase preto (#0F172A), linhas divisórias finas de 1px em cinza claro (#CBD5E1), sem sombras exageradas, destaque principal plano em verde esmeralda (#13B27C) e cor secundária sóbria em azul-petróleo (#0284C7).',
  },
  {
    id: 'editorial_escuro',
    label: 'Grafite Editorial Fosco',
    desc: 'Estilo SofaScore / TNT Sports — fundo grafite sólido plano (#111318), grade limpa, sem estádio e sem brilho neon',
    diretriz: 'Fundo sólido grafite fosco (#111318), 100% plano (SEM estádio, SEM fumaça, SEM luzes), blocos sólidos em chumbo (#181C24) com bordas finas opacas (#2A303C), texto branco puro (#F8FAFC), destaque plano em verde esmeralda (#13B27C) e cor secundária limpa em azul-céu sóbrio (#38BDF8), sem nenhum efeito de brilho ou neon.',
  },
  {
    id: 'clube',
    label: 'Editorial Cores do Clube',
    desc: 'Fundo neutro fosco com faixa e acentos tipográficos planos inspirados nas cores reais do escudo',
    diretriz: 'Fundo neutro fosco limpo (#F4F5F7 ou #12151C) com faixa superior ou detalhes tipográficos planos usando a cor oficial do clube em tom sóbrio (sem degradês exagerados nem brilhos), mantendo excelente leitura e contraste.',
  },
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
    `1. CABEÇALHO EDITORIAL NO TOPO (OBRIGATÓRIO):`,
    `   - Posicionar no topo uma barra editorial limpa e discreta com a LOGO OFICIAL plana e o nome "FUTEBOL EM DADOS", separado do restante da arte por uma linha fina de 1px.`,
    `   - Link público da logo oficial (PNG): ${PUBLIC_LOGO_URL}`,
    `   - Link público do emblema circular (PNG): ${PUBLIC_LOGO_MARK_URL}`,
    `   - Reproduza a logo de forma plana e fiel à referência (pelo link público ou imagem colada na conversa): elmo espartano estilizado em azul-marinho escuro com crista formada por barras e gráfico de linha em azul ciano e verde esmeralda (#13B27C) e padrão de bola de futebol na base, acompanhado do texto "FUTEBOL" em azul-marinho e "EM DADOS" em verde esmeralda. NÃO adicione brilhos, halos luminosos, efeitos 3D nem textos extras abaixo da logo (ex: não inventar "Análise Estatística").`,
    ``,
    `2. IMAGEM PRINCIPAL OBRIGATÓRIA:`,
    cfg.escopo === 'comparacao' && secundario
      ? `   - Exibir lado a lado ${ehClube ? 'os escudos oficiais planos de' : 'as fotos editoriais recortadas de'} ${principal.nome} e ${secundario.nome} (referências oficiais reais), em tamanho equilibrado, sem brilho em volta e sem texto sobre ${ehClube ? 'os escudos' : 'os rostos'}.`
      : ehClube
        ? `   - Exibir o escudo oficial plano e fiel do ${principal.nome}, nítido, proporcional, com respiro generoso ao redor e sem nenhum brilho, aura ou cenário atrás.`
        : `   - Exibir a foto editorial recortada e atual de ${principal.nome}${principal.clubeNome ? ` (com pequeno escudo discreto do ${principal.clubeNome} ao lado do nome)` : ''}, rosto 100% visível, tratamento fotográfico natural de revista esportiva e sem texto sobre o rosto.`,
  ].join('\n');

  // Regras de linguagem e formato dos dados
  const estiloDados = cfg.apresentacao === 'cards'
    ? 'Organizar os dados em um grid editorial assimétrico ou 2×2 / 2×3 com blocos planos de alto contraste (1 número gigante de âncora + cards limpos sem caixas repetitivas brilhantes), legendas curtas de 2 a 4 palavras.'
    : cfg.apresentacao === 'graficos'
      ? (cfg.escopo === 'comparacao'
        ? 'Apresentar os dados em GRÁFICO DE BARRAS PLANAS COMPARATIVAS lado a lado (duas cores sólidas contrastantes, sem degradê nem glow) com comprimentos rigorosamente proporcionais aos números reais.'
        : cfg.escopo === 'temporadas'
          ? 'Apresentar os dados em TABELA EDITORIAL LIMPA com barras horizontais planas e finas (ou gráfico de colunas minimalista) comparando as temporadas, com comprimentos rigorosamente proporcionais aos valores reais.'
          : 'Apresentar os dados em GRÁFICOS PLANOS MINIMALISTAS (barras horizontais retas e 1 destaque numérico grande), sem efeitos 3D e com proporção matemática fiel aos números.')
      : 'Combinar 1 ou 2 NÚMEROS GIGANTES em destaque editorial no topo dos dados com uma GRADE LIMPA de barras horizontais planas (ou linhas tabulares com divisórias finas de 1px), evitando empilhar 6 caixas idênticas.';

  const regraAntiIA = [
    `3. DIREÇÃO DE ARTE HUMANA — ESTILO FIGMA / THE ATHLETIC / OPTA (ANTI-CARACTERÍSTICA DE IA):`,
    `   - A arte DEVE parecer criada manualmente por um designer gráfico esportivo sênior no Figma ou Adobe Illustrator para um veículo real (como The Athletic, Opta Analyst, SofaScore, TNT Sports ou ge).`,
    `   - PROIBIDO usar fundos clichês de IA: NADA de estádio iluminado ao fundo, refletores, gramado dramático, teias/redes de neon futuristas, partículas luminosas, raios de luz, fumaça ou estética sci-fi.`,
    `   - PROIBIDO usar efeitos baratos: NADA de neon, brilho externo (glow), sombras coloridas, bordas em degradê luminoso, glassmorphism (caixas de vidro translúcido) ou acabamento plástico 3D.`,
    `   - PROIBIDO usar frases genéricas de template no rodapé (NUNCA escrever "Curta · Comente · Compartilhe" ou "Dados Oficiais").`,
    `   - OBRIGATÓRIO usar design plano (flat design / grid suíço): margens generosas, muito espaço negativo (respiro), alinhamento preciso em grade, tipografia editorial forte (título em sans-serif condensada pesada estilo DIN Condensed/Oswald + números tabulares limpos estilo Inter/Helvetica) e no máximo 2 cores de destaque além do fundo e do texto.`,
    `   - PROPORÇÃO REAL NOS GRÁFICOS: toda barra comparativa deve ter comprimento matematicamente fiel aos números (ex: 87% deve ser claramente maior que 68%; 3,35 claramente maior que 2,83; se dois números forem próximos, as barras devem ter tamanhos próximos).`,
  ].join('\n');

  const regraSemJargao = [
    `4. REGRAS OBRIGATÓRIAS DE TEXTO E CLAREZA:`,
    `   - Todos os textos em PORTUGUÊS DO BRASIL simples, natural e direto para qualquer torcedor.`,
    `   - PROIBIDO usar siglas ou jargões técnicos em inglês (NUNCA escrever xG, xA, xGA, xPTS, PPDA, Field Tilt, Rating, Score, p90, Clean Sheets, Sprints, Key Passes, Tier).`,
    `   - ${estiloDados}`,
    `   - Usar SOMENTE os números reais fornecidos abaixo — não inventar, arredondar diferente nem trocar valores.`,
  ].join('\n');

  // Estrutura conforme tipo de mídia (Imagem / Carrossel / Vídeo)
  let estruturaMidia = '';
  if (cfg.midia === 'imagem') {
    estruturaMidia = [
      `ESTRUTURA DA IMAGEM ÚNICA (${platObj.label} · ${fmtObj.orientacao}):`,
      `- Topo (cabeçalho fino): Logo plana + nome "FUTEBOL EM DADOS" à esquerda e etiqueta curta do recorte (${conjuntos.map(c => c.rotuloPeriodo).filter((v, i, a) => a.indexOf(v) === i).join(' × ')}) à direita, separados por linha fina de 1px.`,
      `- Bloco de abertura: Manchete editorial forte "${mancheteSugerida}" + ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'escudos oficiais planos' : 'fotos editoriais'} de ${principal.nome} e ${secundario.nome} lado a lado.` : `${ehClube ? 'escudo oficial plano' : 'foto editorial recortada'} de ${principal.nome}.`}`,
      `- Corpo dos dados: Layout editorial variado (1 destaque principal grande + 4 a 5 métricas em linhas limpas ou barras planas proporcionais), em ${aprObj.label.toLowerCase()}, com bastante respiro.`,
      `- Rodapé minimalista (1 linha discreta): apenas "Futebol em Dados" + legenda curta do recorte de jogos (sem "Curta, comente, compartilhe").`,
    ].join('\n');
  } else if (cfg.midia === 'carrossel') {
    const nSlides = Number(cfg.slides || 4);
    const slidesDesc = [
      `  • Lâmina 1 (Capa editorial): Cabeçalho fino "FUTEBOL EM DADOS", ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'escudos planos' : 'fotos editoriais'} frente a frente` : `${ehClube ? 'escudo plano' : 'foto editorial'} em grande destaque`}, manchete condensada "${mancheteSugerida}", 1 número-âncora grande (${principal.destaqueNumerico || 'destaque principal'}) e seta minimalista "→" no canto inferior direito.`,
    ];
    for (let i = 2; i < nSlides; i++) {
      slidesDesc.push(`  • Lâmina ${i} (Dados parte ${i - 1}): Cabeçalho discreto "FUTEBOL EM DADOS" + identificação limpa + 3 a 4 dados reais em ${aprObj.label.toLowerCase()} com grid suíço e bastante espaço em branco/fosco.`);
    }
    slidesDesc.push(`  • Lâmina ${nSlides} (Fechamento): Síntese editorial com o grande dado final em destaque tipográfico, 1 pergunta curta para debate e assinatura discreta "Futebol em Dados".`);
    estruturaMidia = [
      `ESTRUTURA DO CARROSSEL COM ${nSlides} LÂMINAS (${platObj.label} · ${fmtObj.orientacao}):`,
      `Manter exatamente o mesmo grid, margens, tipografia e paleta fosca em todas as ${nSlides} lâminas:`,
      ...slidesDesc,
    ].join('\n');
  } else {
    const dur = Number(cfg.duracao || 20);
    estruturaMidia = [
      `ROTEIRO VISUAL DE VÍDEO CURTO / MOTION EDITORIAL (${platObj.label} · ${fmtObj.orientacao} · ~${dur} segundos):`,
      `- Estilo: Motion design editorial plano (estilo The Athletic / Copa90 / TNT Sports), fundo fosco limpo sem efeitos sci-fi, cortes secos elegantes, números contando rapidamente e barras planas crescendo na proporção exata.`,
      `- Marca fixa: Logo plana + nome "FUTEBOL EM DADOS" discretos no topo (respeitando área segura da interface do ${platObj.label}).`,
      `- Cena 1 (0s–3s · Abertura): Entrada limpa com ${cfg.escopo === 'comparacao' && secundario ? `${ehClube ? 'os escudos' : 'as fotos'} de ${principal.nome} e ${secundario.nome}` : `${ehClube ? 'o escudo' : 'a foto'} de ${principal.nome}`} + manchete tipográfica "${mancheteSugerida}".`,
      `- Cena 2 (3s–${Math.round(dur * 0.55)}s · Dados principais): Entrada sequencial dos 3 primeiros indicadores em blocos planos e legíveis no celular.`,
      `- Cena 3 (${Math.round(dur * 0.55)}s–${Math.round(dur * 0.85)}s · Contraste / Destaque): Gráfico plano proporcional com o número mais forte destacado em verde esmeralda (#13B27C).`,
      `- Cena 4 (${Math.round(dur * 0.85)}s–${dur}s · Encerramento): Cartela limpa com a logo "FUTEBOL EM DADOS" e uma frase curta final.`,
    ].join('\n');
  }

  // Nota de comparação justa quando mesmo número de jogos estiver ativo
  const notaRecorteJusto = cfg.escopo === 'temporadas' && cfg.mesmoNumeroJogos && cfg.jogosPadraoComparacao
    ? `- COMPARAÇÃO JUSTA GARANTIDA: todas as temporadas abaixo estão recortadas exatamente nos PRIMEIROS ${cfg.jogosPadraoComparacao} JOGOS de cada temporada (mesma base de partidas — destacar "Primeiros ${cfg.jogosPadraoComparacao} jogos" no subtítulo da arte).`
    : (cfg.escopo === 'temporadas' && !cfg.mesmoNumeroJogos
      ? `- ATENÇÃO: as temporadas têm totais de jogos diferentes — priorizar médias por jogo e percentuais na arte para manter leitura honesta.`
      : null);

  // Bloco de DADOS REAIS
  const blocosDados = conjuntos.map(item => {
    const cab = `▶ ${item.nome.toUpperCase()} (${item.rotuloPeriodo})${item.subtitulo ? ` — ${item.subtitulo}` : ''}`;
    const corpo = item.secoes.map(sec => {
      return `  [${sec.titulo}]\n` + sec.itens.map(l => `   - ${l}`).join('\n');
    }).join('\n');
    return `${cab}\n${corpo}`;
  }).join('\n\n');

  const promptTexto = [
    `Crie uma ${cfg.midia === 'video' ? 'peça em vídeo curto de motion design editorial' : cfg.midia === 'carrossel' ? `série em carrossel editorial de ${cfg.slides || 4} lâminas` : 'arte gráfica editorial profissional'} para publicação no ${platObj.label} em formato ${fmtObj.orientacao}, seguindo rigorosamente as diretrizes abaixo:`,
    ``,
    `=== IDENTIDADE E ELEMENTOS OBRIGATÓRIOS ===`,
    blocoIdentidadeVisual,
    ``,
    regraAntiIA,
    ``,
    regraSemJargao,
    ``,
    `=== DIREÇÃO VISUAL E TOM ===`,
    `- Paleta e acabamento: ${temaObj.label} — ${temaObj.diretriz}`,
    `- Tom da comunicação: ${tomObj.label} (${tomObj.desc}).`,
    `- Manchete sugerida: "${mancheteSugerida}"`,
    notaRecorteJusto,
    cfg.observacao?.trim() ? `- Orientação especial do criador: ${cfg.observacao.trim()}` : null,
    ``,
    `=== FORMATO E COMPOSIÇÃO ===`,
    estruturaMidia,
    ``,
    `=== DADOS REAIS PARA COLOCAR NA ARTE (USAR EXATAMENTE ESTES NÚMEROS) ===`,
    blocosDados,
    ``,
    `=== ACABAMENTO FINAL ===`,
    `- Estética 100% de estúdio humano de jornalismo esportivo (flat, limpa, fosca, precisa), zero erros de ortografia em português do Brasil, zero elementos decorativos artificiais.`,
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
    mesmoNumeroJogos: true,
    jogosPadraoComparacao: null,
    comparado: null, // { id, nome, subtitulo, imagemUrl }
    buscaComparado: '',
    resultadosBusca: [],
    buscando: false,
    foco: 'principais',
    blocosCustom: ['principais', 'ataque'],
    apresentacao: 'misto',
    tema: 'editorial_claro',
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

  async function fetchClubePayload(clubeId, tempParam, limiteJogos = null) {
    const p = new URLSearchParams();
    if (tempParam) p.set('temporada', tempParam);
    if (limiteJogos && Number(limiteJogos) > 0) p.set('limite_jogos', String(limiteJogos));
    const qs = p.toString();
    const res = await fetch(`/api/clube/${clubeId}${qs ? `?${qs}` : ''}`);
    if (!res.ok) throw new Error('Não foi possível carregar os dados do clube para o recorte selecionado.');
    return res.json();
  }

  async function fetchJogadorPayload(jogadorId, tempParam, clubeIdParam, limiteJogos = null) {
    const p = new URLSearchParams();
    if (tempParam && tempParam !== 'todas') p.set('temporada', tempParam);
    if (clubeIdParam) p.set('clube_id', String(clubeIdParam));
    if (limiteJogos && Number(limiteJogos) > 0) p.set('limite_jogos', String(limiteJogos));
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
          id: 'logo_completa',
          label: 'Logo completa — Futebol em Dados',
          url: '/static/img/logo.png',
          publicUrl: PUBLIC_LOGO_URL,
          ehLogo: true,
        },
        {
          id: 'logo_emblema',
          label: 'Emblema circular — Futebol em Dados',
          url: '/static/img/logo-mark.png',
          publicUrl: PUBLIC_LOGO_MARK_URL,
          ehLogo: true,
        },
      ];

      state.jogosPadraoComparacao = null;
      if (ehClube) {
        if (state.escopo === 'temporadas') {
          let payloads = await Promise.all(
            state.temporadasComparar.map(t => (t === data.temporada ? Promise.resolve(data) : fetchClubePayload(idEntidade, t)))
          );
          if (state.mesmoNumeroJogos) {
            const contagens = payloads.map(pl => Number(pl.resumo?.jogos || 0)).filter(n => n > 0);
            const minJogos = contagens.length ? Math.min(...contagens) : null;
            if (minJogos && payloads.some(pl => Number(pl.resumo?.jogos || 0) > minJogos)) {
              state.jogosPadraoComparacao = minJogos;
              payloads = await Promise.all(
                payloads.map((pl, idx) =>
                  Number(pl.resumo?.jogos || 0) > minJogos
                    ? fetchClubePayload(idEntidade, state.temporadasComparar[idx], minJogos)
                    : Promise.resolve(pl)
                )
              );
            } else if (minJogos) {
              state.jogosPadraoComparacao = minJogos;
            }
          }
          payloads.forEach((pl, idx) => {
            const m = extrairMetricasClube(pl, blocos);
            const nj = Number(pl.resumo?.jogos || 0);
            m.rotuloPeriodo = state.mesmoNumeroJogos && state.jogosPadraoComparacao
              ? `Temporada ${state.temporadasComparar[idx]} · primeiros ${nj} jogos`
              : `Temporada ${state.temporadasComparar[idx]} (${nj} jogos)`;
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

        if (state.escopo === 'comparacao' && conjuntos[1]) {
          // Escudos são encontrados automaticamente pela IA na web; mantemos foco na logo oficial
        }
      } else {
        // JOGADOR
        if (state.escopo === 'temporadas') {
          let payloads = await Promise.all(
            state.temporadasComparar.map(t => fetchJogadorPayload(idEntidade, t, state.clubeRecorte))
          );
          if (state.mesmoNumeroJogos) {
            const contagens = payloads.map(pl => Number(pl.resumo_filtrado?.jogos || 0)).filter(n => n > 0);
            const minJogos = contagens.length ? Math.min(...contagens) : null;
            if (minJogos && payloads.some(pl => Number(pl.resumo_filtrado?.jogos || 0) > minJogos)) {
              state.jogosPadraoComparacao = minJogos;
              payloads = await Promise.all(
                payloads.map((pl, idx) =>
                  Number(pl.resumo_filtrado?.jogos || 0) > minJogos
                    ? fetchJogadorPayload(idEntidade, state.temporadasComparar[idx], state.clubeRecorte, minJogos)
                    : Promise.resolve(pl)
                )
              );
            } else if (minJogos) {
              state.jogosPadraoComparacao = minJogos;
            }
          }
          payloads.forEach((pl, idx) => {
            const m = extrairMetricasJogador(pl, blocos);
            const nj = Number(pl.resumo_filtrado?.jogos || 0);
            m.rotuloPeriodo = state.mesmoNumeroJogos && state.jogosPadraoComparacao
              ? `Temporada ${state.temporadasComparar[idx]} · primeiros ${nj} jogos`
              : `Temporada ${state.temporadasComparar[idx]} (${nj} jogos)`;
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
        </div>

        <div class="sm-pub-section">
          <label class="sm-pub-q">3. Comparar considerando o mesmo número de jogos?</label>
          <div class="sm-pub-options sm-pub-cols-2">
            <button type="button" class="sm-pub-opt ${state.mesmoNumeroJogos ? 'active' : ''}" data-mesmo-jogos="sim">
              <strong>Sim — mesmo nº de jogos (Recomendado)</strong>
              <small>Recorta todas as temporadas pelos primeiros N jogos da temporada mais curta (ex: 24 × 24 jogos, comparação 100% justa)</small>
            </button>
            <button type="button" class="sm-pub-opt ${!state.mesmoNumeroJogos ? 'active' : ''}" data-mesmo-jogos="nao">
              <strong>Não — temporadas completas</strong>
              <small>Usa todos os jogos disputados em cada temporada (priorizando médias por partida quando os totais diferirem)</small>
            </button>
          </div>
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
        ✓ Prompt validado com: <strong>Logo e nome Futebol em Dados no topo (link público incluso)</strong> · <strong>${ehClube ? 'Escudo oficial do clube' : 'Foto oficial do jogador'}</strong> · <strong>Linguagem simples sem termos técnicos</strong>
      </div>

      <div class="sm-pub-section">
        <div class="sm-pub-res-head">
          <label class="sm-pub-q" style="margin:0;">Abrir direto na IA</label>
          <small class="df-muted">Copia o prompt automaticamente e abre a ferramenta escolhida</small>
        </div>
        <div class="sm-pub-ai-grid">
          ${AI_TARGETS.map(ai => `
            <button type="button" class="sm-pub-ai-btn sm-pub-ai-${ai.id}" data-open-ai="${ai.id}">
              <div class="sm-pub-ai-top">
                <strong>${esc(ai.label)}</strong>
                <span class="sm-pub-ai-badge">${esc(ai.badge)}</span>
              </div>
              <small>${esc(ai.desc)} ↗</small>
            </button>
          `).join('')}
        </div>
      </div>

      <div class="sm-pub-section">
        <div class="sm-pub-res-head">
          <label class="sm-pub-q" style="margin:0;">Enviar a logo sem precisar baixar</label>
          <small class="df-muted">O link público já vai no prompt · ou clique abaixo e dê <strong>Ctrl+V</strong> direto no chat da IA</small>
        </div>
        <div class="sm-pub-refs">
          ${referencias.map(ref => `
            <div class="sm-pub-ref-card">
              <img src="${esc(ref.url)}" alt="${esc(ref.label)}" class="sm-pub-ref-logo">
              <div class="sm-pub-ref-info">
                <strong>${esc(ref.label)}</strong>
                <div class="sm-pub-ref-actions">
                  <button type="button" class="sm-pub-ref-btn sm-pub-ref-btn-primary" data-copy-img="${esc(ref.url)}">Copiar imagem (Ctrl+V)</button>
                  <button type="button" class="sm-pub-ref-btn" data-copy-url="${esc(ref.publicUrl)}">Copiar link</button>
                </div>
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
        <textarea id="sm-pub-prompt-out" class="sm-pub-textarea" rows="12" readonly>${esc(promptTexto)}</textarea>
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
    overlay.querySelectorAll('[data-mesmo-jogos]').forEach(b => b.addEventListener('click', () => {
      state.mesmoNumeroJogos = b.dataset.mesmoJogos === 'sim';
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

    // Links rápidos para Gemini (Nano Banana), ChatGPT e Claude
    overlay.querySelectorAll('[data-open-ai]').forEach(btn => {
      btn.addEventListener('click', async () => {
        const ai = AI_TARGETS.find(x => x.id === btn.dataset.openAi);
        if (!ai || !state.resultado) return;
        const prompt = state.resultado.promptTexto;
        await copiarTexto(
          prompt,
          null,
          '',
          ai.prefills && prompt.length <= 3200
            ? `Abrindo ${ai.label} com o prompt preenchido (e também copiado na área de transferência).`
            : `Prompt copiado! No ${ai.label}, pressione Ctrl+V para colar.`
        );
        window.open(ai.buildUrl(prompt), '_blank', 'noopener,noreferrer');
      });
    });

    // Copiar imagem da logo direto para o clipboard (Ctrl+V na IA sem baixar arquivo!)
    overlay.querySelectorAll('[data-copy-img]').forEach(btn => {
      btn.addEventListener('click', async () => {
        const url = btn.dataset.copyImg;
        const orig = btn.textContent;
        btn.disabled = true;
        btn.textContent = 'Copiando…';
        try {
          if (!navigator.clipboard?.write || typeof window.ClipboardItem === 'undefined') {
            throw new Error('Navegador sem suporte a copiar imagem diretamente.');
          }
          const resp = await fetch(url);
          const blob = await resp.blob();
          let pngBlob = blob;
          if (blob.type !== 'image/png') {
            const bmp = await createImageBitmap(blob);
            const canvas = document.createElement('canvas');
            canvas.width = bmp.width;
            canvas.height = bmp.height;
            canvas.getContext('2d').drawImage(bmp, 0, 0);
            pngBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
          }
          await navigator.clipboard.write([new ClipboardItem({ 'image/png': pngBlob })]);
          btn.textContent = '✓ Imagem copiada!';
          window.DF?.toast('Logo copiada! Agora dê Ctrl+V direto no chat do Gemini, ChatGPT ou Claude.');
          setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 2200);
        } catch {
          btn.textContent = orig;
          btn.disabled = false;
          await copiarTexto(PUBLIC_LOGO_URL, null, '', 'Não foi possível copiar o PNG; link público da logo foi copiado!');
        }
      });
    });

    // Copiar link público da logo
    overlay.querySelectorAll('[data-copy-url]').forEach(btn => {
      btn.addEventListener('click', () => {
        copiarTexto(btn.dataset.copyUrl, btn, 'Copiar link', 'Link público da logo copiado!');
      });
    });
  }

  render();
}
