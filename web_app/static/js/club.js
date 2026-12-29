/* Futebol em Dados — Perfil Completo do Clube (Escudo, Elenco, Análise de Desempenho & Gráficos ECharts) */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade, montarEditorNome,
  svgShotmapSofascore, legendaShotmap
} from './ui.js';
import { abrirGeradorPublicacao } from './publicacao.js?v=fd-v5';
import { disposeClubCharts, renderClubCharts } from './club-charts.js?v=fd-v6';

const root = document.getElementById('conteudo');
const idClube = Number(location.pathname.split('/').filter(Boolean).pop());
let tempAtiva = new URLSearchParams(location.search).get('temporada') || '';
let filtroElenco = 'todos';
let filtroShotmap = 'todas';
let sortFormKey = 'jogos';
let sortFormDir = 'desc';
let ultimoPayload = null;

function fmtSigned(v, d = 2) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${fmtNum(n, d)}`;
}

function renderSummaryAnalystCards(ra, m, t) {
  const xgClass = ra.xg_classificacao || {};
  const corXg = xgClass.cor || 'var(--df-win)';
  const xgDom = ra.xg_dominio_pct;
  const xptsDiff = ra.xpts_diff;
  const xgDefDiff = ra.xg_def_diff;

  return `
    <section class="sm-player-summary-grid">
      <div class="sm-summary-card" style="--card-accent:rgba(74,215,160,.24)">
        <span class="sm-sum-label">Aproveitamento do xG</span>
        <strong class="sm-sum-val" style="color:${corXg}">${ra.xg_aproveitamento_pct != null ? `${fmtNum(ra.xg_aproveitamento_pct, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${esc(xgClass.label || 'Conversão Gols / xG')} · Saldo <strong>${fmtSigned(ra.xg_diff, 2)}</strong> (${ra.xg_eficiencia != null ? `${fmtNum(ra.xg_eficiencia, 2)}x` : '—'})</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(255,118,46,.22)">
        <span class="sm-sum-label">Criação vs Cedido (xG/j)</span>
        <strong class="sm-sum-val" style="color:var(--df-orange)">${ra.xg_pro_jogo != null ? fmtNum(ra.xg_pro_jogo, 2) : '—'} <small style="font-size:17px;color:var(--df-muted)">× ${ra.xg_contra_jogo != null ? fmtNum(ra.xg_contra_jogo, 2) : '—'}</small></strong>
        <span class="sm-sum-sub">Saldo xG/j: <strong>${fmtSigned(ra.xg_saldo_jogo, 2)}</strong> · Domínio xG: <strong>${xgDom != null ? `${fmtNum(xgDom, 1)}%` : '—'}</strong></span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(117,190,245,.22)">
        <span class="sm-sum-label">Pontos Esperados (xPTS)</span>
        <strong class="sm-sum-val" style="color:var(--df-chart-2)">${ra.xpts_jogo != null ? fmtNum(ra.xpts_jogo, 2) : '—'} <small style="font-size:15px;color:var(--df-muted)">/j</small></strong>
        <span class="sm-sum-sub">PPG real: <strong>${ra.ppg != null ? fmtNum(ra.ppg, 2) : '—'}</strong> · Pts − xPTS: <strong style="color:${(xptsDiff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${fmtSigned(xptsDiff, 1)}</strong></span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(187,160,255,.22)">
        <span class="sm-sum-label">Pressão & Domínio (PPDA)</span>
        <strong class="sm-sum-val" style="color:#bba0ff">${ra.ppda != null ? fmtNum(ra.ppda, 1) : '—'}</strong>
        <span class="sm-sum-sub">${esc(ra.pressao_label || 'Intensidade de pressão')} · Field Tilt: <strong>${ra.field_tilt_pct != null ? `${fmtNum(ra.field_tilt_pct, 1)}%` : '—'}</strong></span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(56,217,217,.22)">
        <span class="sm-sum-label">Solidez & Clean Sheets</span>
        <strong class="sm-sum-val" style="color:#38d9d9">${ra.clean_sheets_pct != null ? `${fmtNum(ra.clean_sheets_pct, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(ra.clean_sheets)} jogos sem sofrer · xGA−GS: <strong style="color:${(xgDefDiff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${fmtSigned(xgDefDiff, 2)}</strong></span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(242,191,99,.22)">
        <span class="sm-sum-label">Conversão & Qualidade</span>
        <strong class="sm-sum-val" style="color:var(--df-draw)">${ra.conversao_gc_pct != null ? `${fmtNum(ra.conversao_gc_pct, 1)}%` : (ra.taxa_conversao_chutes_pct != null ? `${fmtNum(ra.taxa_conversao_chutes_pct, 1)}%` : '—')}</strong>
        <span class="sm-sum-sub">${ra.conversao_gc_pct != null ? 'Grandes chances conv.' : 'Chutes em gol'} · xG/Chute: <strong>${ra.xg_por_chute != null ? fmtNum(ra.xg_por_chute, 3) : '—'}</strong> · ${ra.chutes_por_gol != null ? `${fmtNum(ra.chutes_por_gol, 1)} ch/gol` : `${fmtInt(t.total_finalizacoes || 0)} ch`}</span>
      </div>
    </section>`;
}

function renderShotmapBloco(slot, shotmapAll) {
  if (!slot) return;
  const lista = filtroShotmap === 'gols'
    ? shotmapAll.filter(f => f.desfecho === 'Gol')
    : filtroShotmap === 'gc'
    ? shotmapAll.filter(f => Number(f.xg || 0) >= 0.30)
    : shotmapAll;

  if (!shotmapAll.length) {
    slot.innerHTML = `<div class="df-muted" style="padding:36px 16px;text-align:center;font-size:13px;">Sem coordenadas de finalizações registradas para este recorte.</div>`;
    return;
  }

  const gols = lista.filter(f => f.desfecho === 'Gol').length;
  const xgSum = lista.reduce((acc, f) => acc + Number(f.xg || 0), 0);
  slot.innerHTML = `
    ${svgShotmapSofascore(lista)}
    ${legendaShotmap()}
    <div class="sm-kpi-strip">
      <span class="sm-kpi-chip">Exibindo: <strong>${fmtInt(lista.length)} chutes</strong></span>
      <span class="sm-kpi-chip">Gols: <strong style="color:var(--df-win)">${fmtInt(gols)}</strong></span>
      <span class="sm-kpi-chip">xG acumulado: <strong style="color:var(--df-orange)">${fmtNum(xgSum, 2)}</strong></span>
      <span class="sm-kpi-chip">xG / Chute: <strong>${lista.length ? fmtNum(xgSum / lista.length, 3) : '—'}</strong></span>
    </div>`;
}

function renderTabelaFormacoes(slot, formacoes) {
  if (!slot) return;
  if (!formacoes || !formacoes.length) {
    slot.innerHTML = `<div class="df-muted" style="padding:18px;text-align:center;">Sem formações táticas registradas neste recorte.</div>`;
    return;
  }
  const sorted = [...formacoes].sort((a, b) => {
    const va = a[sortFormKey];
    const vb = b[sortFormKey];
    if (va == null && vb == null) return 0;
    if (va == null) return 1;
    if (vb == null) return -1;
    const cmp = typeof va === 'string' ? va.localeCompare(vb) : (Number(va) - Number(vb));
    return sortFormDir === 'asc' ? cmp : -cmp;
  });

  const cols = [
    ['formacao', 'Formação'],
    ['jogos', 'Jogos'],
    ['vitorias', 'V'],
    ['empates', 'E'],
    ['derrotas', 'D'],
    ['aproveitamento_pct', 'Aprov. %'],
    ['ppg', 'PPG'],
    ['gols_pro_jogo', 'Gols Pró/j'],
    ['gols_contra_jogo', 'GS/j'],
    ['xg_pro_jogo', 'xG/j'],
    ['xg_contra_jogo', 'xGA/j'],
    ['xg_aproveitamento_pct', 'Conv. xG %'],
    ['posse_media', 'Posse %'],
    ['clean_sheets_pct', 'Clean Sheets'],
    ['rating', 'Rating'],
  ];

  slot.innerHTML = `
    <div class="table-wrap">
      <table class="data-table sm-table-compact">
        <thead>
          <tr>
            ${cols.map(([k, lbl]) => {
              const isS = sortFormKey === k;
              const arr = isS ? (sortFormDir === 'asc' ? '▲' : '▼') : '⇅';
              return `<th class="sm-th-sort ${isS ? 'is-sorted' : ''}" data-fsort="${k}">${lbl}<span class="sm-sort-arrow">${arr}</span></th>`;
            }).join('')}
          </tr>
        </thead>
        <tbody>
          ${sorted.map(f => `
            <tr>
              <td><strong style="color:var(--df-orange)">${esc(f.formacao)}</strong></td>
              <td><strong>${fmtInt(f.jogos)}</strong></td>
              <td style="color:var(--df-win);font-weight:700;">${fmtInt(f.vitorias)}</td>
              <td class="df-muted">${fmtInt(f.empates)}</td>
              <td style="color:var(--df-loss);">${fmtInt(f.derrotas)}</td>
              <td><strong style="color:var(--df-orange)">${f.aproveitamento_pct != null ? `${fmtNum(f.aproveitamento_pct, 1)}%` : '—'}</strong></td>
              <td><strong>${f.ppg != null ? fmtNum(f.ppg, 2) : '—'}</strong></td>
              <td>${f.gols_pro_jogo != null ? fmtNum(f.gols_pro_jogo, 2) : '—'}</td>
              <td class="df-muted">${f.gols_contra_jogo != null ? fmtNum(f.gols_contra_jogo, 2) : '—'}</td>
              <td>${f.xg_pro_jogo != null ? fmtNum(f.xg_pro_jogo, 2) : '—'}</td>
              <td class="df-muted">${f.xg_contra_jogo != null ? fmtNum(f.xg_contra_jogo, 2) : '—'}</td>
              <td style="color:${(f.xg_aproveitamento_pct ?? 100) >= 100 ? 'var(--df-win)' : 'var(--df-draw)'};font-weight:700;">${f.xg_aproveitamento_pct != null ? `${fmtNum(f.xg_aproveitamento_pct, 1)}%` : '—'}</td>
              <td>${f.posse_media != null ? `${fmtNum(f.posse_media, 1)}%` : '—'}</td>
              <td style="color:#38d9d9;">${f.clean_sheets_pct != null ? `${fmtNum(f.clean_sheets_pct, 0)}%` : '—'} <small class="df-muted">(${fmtInt(f.clean_sheets)})</small></td>
              <td>${f.rating != null ? `<span class="sm-rate ${ratingClass(f.rating)}">${fmtNum(f.rating, 2)}</span>` : '—'}</td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;

  slot.querySelectorAll('[data-fsort]').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.fsort;
      if (sortFormKey === k) sortFormDir = sortFormDir === 'desc' ? 'asc' : 'desc';
      else { sortFormKey = k; sortFormDir = 'desc'; }
      renderTabelaFormacoes(slot, formacoes);
    });
  });
}

function renderCatalogoMetricas(ra, m, t) {
  const grupos = [
    {
      titulo: 'Eficiência Ofensiva & xG',
      itens: [
        ['Gols Marcados', fmtInt(ra.gols_pro), `${fmtNum(ra.gols_pro_jogo, 2)} / jogo`],
        ['xG Criado (Total)', ra.xg_pro != null ? fmtNum(ra.xg_pro, 2) : '—', ra.xg_pro_jogo != null ? `${fmtNum(ra.xg_pro_jogo, 2)} / jogo` : '—'],
        ['Aproveitamento xG', ra.xg_aproveitamento_pct != null ? `${fmtNum(ra.xg_aproveitamento_pct, 1)}%` : '—', `Saldo ${fmtSigned(ra.xg_diff, 2)}`],
        ['npxG (sem Pênaltis)', ra.npxg_pro != null ? fmtNum(ra.npxg_pro, 2) : '—', ra.npxg_aproveitamento_pct != null ? `Conv. ${fmtNum(ra.npxg_aproveitamento_pct, 1)}%` : '—'],
        ['xGOT − xG (Colocação)', fmtSigned(ra.xgot_diff, 2), ra.xgot_pro != null ? `xGOT total ${fmtNum(ra.xgot_pro, 1)}` : '—'],
        ['xG por Chute', ra.xg_por_chute != null ? fmtNum(ra.xg_por_chute, 3) : '—', ra.chutes_por_gol != null ? `${fmtNum(ra.chutes_por_gol, 1)} chutes/gol` : '—'],
        ['Finalizações / Jogo', m.total_finalizacoes != null ? fmtNum(m.total_finalizacoes, 1) : '—', `Total ${fmtInt(t.total_finalizacoes || 0)}`],
        ['No Alvo / Jogo', m.finalizacoes_no_gol != null ? fmtNum(m.finalizacoes_no_gol, 1) : '—', ra.precisao_chute_alvo_pct != null ? `${fmtNum(ra.precisao_chute_alvo_pct, 1)}% no gol` : '—'],
        ['Dentro da Área / Jogo', m.finalizacoes_dentro_area != null ? fmtNum(m.finalizacoes_dentro_area, 1) : '—', ra.pct_chutes_area != null ? `${fmtNum(ra.pct_chutes_area, 1)}% dos chutes` : '—'],
        ['Grandes Chances / j', m.grandes_chances_criadas != null ? fmtNum(m.grandes_chances_criadas, 2) : '—', ra.conversao_gc_pct != null ? `Conv. ${fmtNum(ra.conversao_gc_pct, 1)}%` : '—'],
        ['Bolas na Trave', fmtInt(t.bolas_na_trave || 0), m.bolas_na_trave != null ? `${fmtNum(m.bolas_na_trave, 2)} / jogo` : '—'],
        ['% xG Bola Parada', ra.pct_xg_bola_parada != null ? `${fmtNum(ra.pct_xg_bola_parada, 1)}%` : '—', `Escanteios: ${m.escanteios != null ? fmtNum(m.escanteios, 1) : '—'}/j`],
      ],
    },
    {
      titulo: 'Posse, Construção & Controle Territorial',
      itens: [
        ['Posse de Bola Média', ra.posse_media != null ? `${fmtNum(ra.posse_media, 1)}%` : '—', `${fmtInt(ra.jogos_com_coletivas)} jogos medidos`],
        ['Field Tilt (3º Final)', ra.field_tilt_pct != null ? `${fmtNum(ra.field_tilt_pct, 1)}%` : '—', 'Domínio no campo rival'],
        ['Passes Certos / Jogo', m.passes_certos != null ? fmtNum(m.passes_certos, 0) : '—', ra.acerto_passe_pct != null ? `${fmtNum(ra.acerto_passe_pct, 1)}% precisão` : '—'],
        ['Passes 3º Final / j', m.passes_terco_final_certos != null ? fmtNum(m.passes_terco_final_certos, 1) : '—', ra.acerto_ptf_pct != null ? `${fmtNum(ra.acerto_ptf_pct, 1)}% precisão` : '—'],
        ['Entradas 3º Final / j', m.entradas_terco_final != null ? fmtNum(m.entradas_terco_final, 1) : '—', `Toques área: ${m.toques_area_adversaria != null ? fmtNum(m.toques_area_adversaria, 1) : '—'}/j`],
        ['Passes Profundidade / j', m.passes_profundidade_certos != null ? fmtNum(m.passes_profundidade_certos, 2) : '—', ra.verticalidade_pct != null ? `Verticalidade ${fmtNum(ra.verticalidade_pct, 1)}%` : '—'],
        ['Bolas Longas / Jogo', m.bolas_longas_certas != null ? fmtNum(m.bolas_longas_certas, 1) : '—', ra.acerto_longas_pct != null ? `${fmtNum(ra.acerto_longas_pct, 1)}% acerto` : '—'],
        ['Cruzamentos / Jogo', m.cruzamentos_certos != null ? fmtNum(m.cruzamentos_certos, 1) : '—', ra.acerto_cruzamentos_pct != null ? `${fmtNum(ra.acerto_cruzamentos_pct, 1)}% acerto` : '—'],
        ['Dribles Certos / Jogo', m.dribles_certos != null ? fmtNum(m.dribles_certos, 1) : '—', ra.acerto_dribles_pct != null ? `${fmtNum(ra.acerto_dribles_pct, 1)}% sucesso` : '—'],
        ['Faltas Sofr. 3º Final', m.faltas_sofridas_terco_final != null ? fmtNum(m.faltas_sofridas_terco_final, 1) : '—', `Impedimentos: ${m.impedimentos != null ? fmtNum(m.impedimentos, 1) : '—'}/j`],
      ],
    },
    {
      titulo: 'Defesa, Pressão, Goleiros & Disciplina',
      itens: [
        ['Gols Sofridos', fmtInt(ra.gols_contra), `${fmtNum(ra.gols_contra_jogo, 2)} / jogo`],
        ['xGA Cedido (Total)', ra.xg_contra != null ? fmtNum(ra.xg_contra, 2) : '—', ra.xg_contra_jogo != null ? `${fmtNum(ra.xg_contra_jogo, 2)} / jogo` : '—'],
        ['Eficiência Def. (xGA−GS)', fmtSigned(ra.xg_def_diff, 2), ra.xg_def_conv_pct != null ? `Rival conv. ${fmtNum(ra.xg_def_conv_pct, 1)}%` : '—'],
        ['PPDA (Pressão Alta)', ra.ppda != null ? fmtNum(ra.ppda, 1) : '—', ra.pressao_label || 'Menor = mais agressivo'],
        ['Desarmes / Jogo', m.desarmes != null ? fmtNum(m.desarmes, 1) : '—', ra.desarmes_ganhos_pct != null ? `${fmtNum(ra.desarmes_ganhos_pct, 1)}% ganhos` : '—'],
        ['Interceptações / Jogo', m.interceptacoes != null ? fmtNum(m.interceptacoes, 1) : '—', `Recuperações: ${m.recuperacoes_bola != null ? fmtNum(m.recuperacoes_bola, 1) : '—'}/j`],
        ['Cortes Defensivos / j', m.cortes != null ? fmtNum(m.cortes, 1) : '—', `Duelos ganhos: ${m.duelos_ganhos_pct != null ? `${fmtNum(m.duelos_ganhos_pct, 1)}%` : '—'}`],
        ['Gols Evitados (Goleiros)', fmtSigned(ra.gols_evitados_total, 2), `Defesas: ${m.defesas_goleiro != null ? fmtNum(m.defesas_goleiro, 1) : '—'}/j`],
        ['Grandes Defesas', fmtInt(t.grandes_defesas || 0), `Pên. defendidos: ${fmtInt(t.penaltis_defendidos || 0)}`],
        ['Erros p/ Chute / Gol', `${fmtInt(t.erros_finalizacao || 0)} / ${fmtInt(t.erros_gol || 0)}`, `Amarelos ${fmtInt(t.cartoes_amarelos || 0)} · Verm. ${fmtInt(t.cartoes_vermelhos || 0)}`],
      ],
    },
  ];

  return grupos.map(g => `
    <div style="margin-bottom:16px;">
      <div class="sm-cat-subhead">${esc(g.titulo)}</div>
      <div class="sm-metric-grid">
        ${g.itens.map(([lbl, val, sub]) => `
          <div class="sm-metric-tile">
            <span>${esc(lbl)}</span>
            <strong>${val}</strong>
            <small>${esc(sub)}</small>
          </div>`).join('')}
      </div>
    </div>`).join('');
}

function render(data) {
  ultimoPayload = data;
  disposeClubCharts();

  const c = data.clube;
  const r = data.resumo || {};
  const an = data.analise || {};
  const ra = an.resumo_analitico || {};
  const m = an.estatisticas_medias || {};
  const t = an.estatisticas_totais || {};
  const fin = an.finalizacoes_analise || {};
  const fis = an.fisico_analise || {};
  const mando = an.mando_split || [];
  const tempos = an.tempos_split || [];
  const formacoes = an.por_formacao || [];
  const comps = an.por_competicao || [];
  const curva = an.curva_jogos || [];
  const temXgCurva = curva.some(j => j.gols_acum != null && j.xg_acum != null);

  const labelPeriodo = data.temporada === 'todas' ? 'Todas as temporadas' : `Temporada ${data.temporada || ''}`;
  document.title = `${c.clube} | Futebol em Dados`;

  const elencoAll = data.elenco || [];
  const elenco = filtroElenco === 'sub21'
    ? elencoAll.filter(e => e.idade != null && e.idade <= 21)
    : filtroElenco === 'jovens'
    ? elencoAll.filter(e => e.idade != null && e.idade <= 25)
    : elencoAll;

  const corTier = r.tier?.cor || '#4ad7a0';
  const temScore = r.score_atual != null;
  const mCasa = mando.find(x => x.mando === 'Casa') || {};
  const mFora = mando.find(x => x.mando === 'Fora') || {};

  root.innerHTML = `
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        ${escudoClube(c.url_escudo, c.clube, 'xl')}
        <div class="sm-hero-title">
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:4px;">
            ${r.tier ? `<span class="sm-tier-pill" style="color:${corTier}">${esc(r.tier.label)}</span>` : ''}
            <span class="df-count">${esc(r.campeonato || 'Clube')} · ${r.divisao || 1}ª Div.</span>
            <span class="df-count">${esc(c.pais || '')}</span>
          </div>
          <div id="sm-nome-clube-slot"></div>
          <div class="sm-hero-sub">
            <span>${r.jogos || 0} jogos · ${r.vitorias || 0}V ${r.empates || 0}E ${r.derrotas || 0}D · ${r.gols_pro || 0}:${r.gols_contra || 0} gols${ra.aproveitamento_pct != null ? ` · <strong>${fmtNum(ra.aproveitamento_pct, 1)}%</strong> aprov.` : ''}</span>
          </div>
          <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a class="df-pill" href="#sm-clube-analytics">Estatísticas & Gráficos do Clube ↓</a>
            <a class="df-pill" href="#sm-clube-xg-central">Aproveitamento do xG ↓</a>
            <a class="df-pill" href="#sm-clube-formacoes">Formações & Tática ↓</a>
          </div>
        </div>
      </div>

      <div class="sm-hero-right">
        ${temScore ? `
          <div class="sm-hero-gauges">
            <div class="sm-gauge-box" title="Mediana do Score Atual de ${r.qtd_atletas_score || 0} atletas do elenco (Média: ${r.score_atual_media != null ? fmtNum(r.score_atual_media, 1) : '—'})">
              <span>Score Atual</span>
              <strong>${fmtNum(r.score_atual, 1)}</strong>
              <small>Mediana · ${r.qtd_atletas_score || 0} atletas</small>
            </div>
            <div class="sm-gauge-box" style="border-color:${corTier}" title="Mediana do Teto Projetado do elenco (Média: ${r.potencial_media != null ? fmtNum(r.potencial_media, 1) : '—'})">
              <span>Teto Projetado</span>
              <strong style="color:${corTier}">${r.potencial != null ? fmtNum(r.potencial, 1) : '—'}</strong>
              <small>Média ${r.score_atual_media != null ? fmtNum(r.score_atual_media, 1) : '—'} · Elenco</small>
            </div>
          </div>` : ''}
        <button type="button" class="sm-pub-btn" id="sm-gerar-publicacao">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 16l.9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9L19 16z"/></svg>
          Gerar publicação
        </button>
      </div>

      <div class="sm-hero-seasons">
        <button type="button" class="df-pill ${data.temporada === 'todas' ? 'active' : ''}" data-temp="todas">Todas (${(data.temporadas || []).length})</button>
        ${(data.temporadas || []).map(tp => `<button type="button" class="df-pill ${data.temporada === tp ? 'active' : ''}" data-temp="${esc(tp)}">${esc(tp)}</button>`).join('')}
      </div>
    </section>

    <section class="df-kpis" style="margin-bottom:18px;">
      <div class="df-kpi">
        <div class="df-kpi-label">Aproveitamento xG & Rating</div>
        <div class="df-kpi-value" style="color:${ra.xg_classificacao?.cor || ((r.xg_diff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)')}">${ra.xg_aproveitamento_pct != null ? `${fmtNum(ra.xg_aproveitamento_pct, 1)}%` : (r.xg_diff != null ? fmtSigned(r.xg_diff, 1) : fmtNum(r.rating_medio, 2))}</div>
        <div class="df-kpi-foot">Rating ${fmtNum(r.rating_medio, 2)} · xG ${fmtNum(r.xg_pro, 1)} (${fmtSigned(r.xg_diff, 1)} gols) · Posse ${r.posse_media != null ? `${fmtNum(r.posse_media, 1)}%` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Domínio (Saldo xG & xPTS)</div>
        <div class="df-kpi-value">${r.xg_saldo_jogo != null ? fmtSigned(r.xg_saldo_jogo, 2) : fmtNum(r.xg_jogo, 2)}</div>
        <div class="df-kpi-foot">xPTS/j: ${r.xpts_jogo != null ? fmtNum(r.xpts_jogo, 2) : '—'} · PPDA: ${r.ppda != null ? fmtNum(r.ppda, 1) : '—'} · Field Tilt: ${r.field_tilt_pct != null ? `${fmtNum(r.field_tilt_pct, 1)}%` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Jovens (&lt; 21a e ≤ 25a)</div>
        <div class="df-kpi-value" style="color:var(--df-win)">${fmtNum(r.pct_min_sub25 ?? r.pct_min_sub23, 1)}%</div>
        <div class="df-kpi-foot">Sub-21: ${r.pct_min_sub21 != null ? `${fmtNum(r.pct_min_sub21, 1)}%` : '—'} · Idade média: ${r.idade_media_elenco ? `${fmtNum(r.idade_media_elenco, 1)}a` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Intensidade Física</div>
        <div class="df-kpi-value">${r.km_jogo ? `${fmtNum(r.km_jogo, 1)} km` : '—'}</div>
        <div class="df-kpi-foot">${r.pct_vit_correu_mais != null ? `${fmtNum(r.pct_vit_correu_mais, 1)}% vitórias correndo +` : (r.sprints_jogo ? `${fmtInt(r.sprints_jogo)} sprints/jogo` : 'Dados físicos coletivos')}</div>
      </div>
    </section>

    <!-- ELENCO DO CLUBE -->
    <section class="sm-card" style="margin-bottom:22px;">
      <div class="sm-card-head">
        <div><h2>Elenco & Jovens Talentos (${esc(labelPeriodo)})</h2><small>${elenco.length} atleta(s) exibidos</small></div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button type="button" class="df-pill ${filtroElenco === 'todos' ? 'active' : ''}" data-ef="todos">Todo o Elenco (${elencoAll.length})</button>
          <button type="button" class="df-pill ${filtroElenco === 'sub21' ? 'active' : ''}" data-ef="sub21">Sub-21 (${elencoAll.filter(e => e.idade != null && e.idade <= 21).length})</button>
          <button type="button" class="df-pill ${filtroElenco === 'jovens' ? 'active' : ''}" data-ef="jovens">Jovens ≤ 25a (${elencoAll.filter(e => e.idade != null && e.idade <= 25).length})</button>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Atleta</th><th>Posição</th><th>Idade</th><th>Jogos</th><th>Min</th><th>Rating</th><th>G</th><th>A</th><th>xG</th><th>Atual</th><th>Projeção</th><th>Perfil / Tier</th><th>Mercado</th></tr></thead>
          <tbody>
            ${elenco.map(e => {
              const cor = e.tier?.cor || '#4ad7a0';
              return `
                <tr>
                  <td>
                    <a class="sm-cell-player" href="/jogador/${e.id_jogador}">
                      ${avatarJogador(e.url_foto, e.nome_jogador, 'sm')}
                      <div>
                        <strong>${e.camisa ? `#${e.camisa} ` : ''}${esc(e.nome_jogador)}</strong>
                        <small>${esc(e.nacionalidade || '')}${e.arquetipo ? ` · ${esc(e.arquetipo)}` : ''}</small>
                      </div>
                    </a>
                  </td>
                  <td>${esc(e.posicao || '—')}</td>
                  <td>${badgeIdade(e.idade)}</td>
                  <td>${e.jogos} <span class="df-muted">(${e.titular}t)</span></td>
                  <td>${fmtInt(e.minutos)}'</td>
                  <td><span class="sm-rate ${ratingClass(e.rating)}">${fmtNum(e.rating, 2)}</span></td>
                  <td><strong>${e.gols}</strong></td>
                  <td>${e.assistencias}</td>
                  <td>${fmtNum(e.xg, 2)}</td>
                  <td>${e.score_atual != null ? fmtNum(e.score_atual, 1) : '—'}</td>
                  <td><strong style="color:${cor}">${e.potencial != null ? fmtNum(e.potencial, 1) : '—'}</strong></td>
                  <td>${e.tier ? `<span class="sm-tier-pill" style="color:${cor}">${esc(e.tier.label)}</span>` : '—'}</td>
                  <td>${fmtMoney(e.valor_mercado)}</td>
                </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>
    </section>

    <!-- ===================================================================== -->
    <!-- ABAIXO DO ELENCO: CENTRAL COMPLETA DE ANÁLISE DE DESEMPENHO DO CLUBE -->
    <!-- ===================================================================== -->
    <section id="sm-clube-analytics" style="margin-bottom:22px;">
      <div class="df-intro" style="margin-bottom:16px;">
        <div>
          <div class="df-eyebrow"><span class="df-live-indicator"></span> ANÁLISE DE DESEMPENHO DO CLUBE · TODAS AS MÉTRICAS DO BANCO</div>
          <h2 style="margin:4px 0 4px;font-size:23px;">Raio-X Tático, Eficiência de xG & Estatísticas Coletivas (${esc(labelPeriodo)})</h2>
          <p style="margin:0;">Diagnóstico completo em nível de departamento de análise de desempenho: aproveitamento e conversão de xG, xPTS, DNA tático, pressão (PPDA), controle territorial, timing de gols, 1º×2º tempo, casa×fora, shotmap, evolução histórica e inteligência física.</p>
        </div>
      </div>

      <!-- 6 CARDS ANALÍTICOS DE DESTAQUE -->
      ${renderSummaryAnalystCards(ra, m, t)}

      <!-- BLOCO 1: CENTRAL DE APROVEITAMENTO DO xG & DNA TÁTICO -->
      <div id="sm-clube-xg-central" class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Aproveitamento do xG (Conversão em Gols)</h2>
              <small>Como o clube transforma o xG criado em gols reais (100% = na expectativa)</small>
            </div>
            ${ra.xg_classificacao ? `<span class="sm-tier-pill" style="color:${ra.xg_classificacao.cor}">${esc(ra.xg_classificacao.label)}</span>` : ''}
          </div>
          <div id="ch-cl-xg-gauge" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">xG Criado: <strong>${ra.xg_pro != null ? fmtNum(ra.xg_pro, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Saldo Gols−xG: <strong style="color:${(ra.xg_diff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${fmtSigned(ra.xg_diff, 2)}</strong></span>
            <span class="sm-kpi-chip">npxG Conv.: <strong>${ra.npxg_aproveitamento_pct != null ? `${fmtNum(ra.npxg_aproveitamento_pct, 1)}%` : '—'}</strong></span>
            <span class="sm-kpi-chip">Colocação (xGOT−xG): <strong>${fmtSigned(ra.xgot_diff, 2)}</strong></span>
            <span class="sm-kpi-chip">Conv. Grandes Chances: <strong>${ra.conversao_gc_pct != null ? `${fmtNum(ra.conversao_gc_pct, 1)}%` : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>DNA Tático do Clube (8 Dimensões)</h2>
              <small>Perfil coletivo normalizado (0–100) em ataque, posse, pressão, defesa e físico</small>
            </div>
          </div>
          <div id="ch-cl-dna-radar" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Posse: <strong>${ra.posse_media != null ? `${fmtNum(ra.posse_media, 1)}%` : '—'}</strong></span>
            <span class="sm-kpi-chip">Field Tilt: <strong>${ra.field_tilt_pct != null ? `${fmtNum(ra.field_tilt_pct, 1)}%` : '—'}</strong></span>
            <span class="sm-kpi-chip">PPDA: <strong>${ra.ppda != null ? fmtNum(ra.ppda, 1) : '—'}</strong></span>
            <span class="sm-kpi-chip">Verticalidade: <strong>${ra.verticalidade_pct != null ? `${fmtNum(ra.verticalidade_pct, 1)}%` : '—'}</strong></span>
            <span class="sm-kpi-chip">Duelos: <strong>${m.duelos_ganhos_pct != null ? `${fmtNum(m.duelos_ganhos_pct, 1)}%` : '—'}</strong></span>
          </div>
        </section>
      </div>

      <!-- CURVA ACUMULADA & ORIGEM DAS CHANCES -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Curva Acumulada Jogo a Jogo (Real × Esperado)</h2>
              <small>Acompanhe sequências de superávit ou desperdício ao longo do recorte</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill active" data-curva-tab="ataque">Ataque: Gols × xG</button>
            <button type="button" class="df-pill" data-curva-tab="defesa">Defesa: GS × xGA</button>
            <button type="button" class="df-pill" data-curva-tab="pontos">Campanha: Pontos × xPTS</button>
          </div>
          <div id="ch-cl-xg-curva" class="sm-echart"></div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Conversão de xG por Origem da Jogada</h2>
              <small>Bola rolando, contra-ataque, escanteios, faltas e pênaltis (Gols × xG × % Conv.)</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill active" data-sit-tab="pro">Ataque (Pró)</button>
            <button type="button" class="df-pill" data-sit-tab="contra">Defesa (Contra)</button>
          </div>
          <div id="ch-cl-xg-situacao" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Bola Rolando xG: <strong>${fmtNum(fin.totais_pro?.br_xg, 2)}</strong> (${fmtInt(fin.totais_pro?.br_gols || 0)}g)</span>
            <span class="sm-kpi-chip">Contra-ataque xG: <strong>${fmtNum(fin.totais_pro?.ca_xg, 2)}</strong> (${fmtInt(fin.totais_pro?.ca_gols || 0)}g)</span>
            <span class="sm-kpi-chip">Bola Parada xG: <strong>${fmtNum(fin.totais_pro?.bp_xg, 2)}</strong> (${ra.pct_xg_bola_parada != null ? `${fmtNum(ra.pct_xg_bola_parada, 1)}%` : '—'})</span>
          </div>
        </section>
      </div>

      <!-- BLOCO 2: QUALIDADE DAS CHANCES, TIMING 15-MIN, 1T×2T & CASA×FORA -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Qualidade das Chances (Faixas de xG: Pró × Contra)</h2>
              <small>Volume de chutes criados e cedidos por nível de perigo — passe o mouse para taxa de gol</small>
            </div>
          </div>
          <div id="ch-cl-xg-faixas" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">xG / Chute Pró: <strong>${ra.xg_por_chute != null ? fmtNum(ra.xg_por_chute, 3) : '—'}</strong></span>
            <span class="sm-kpi-chip">Chutes p/ Gol: <strong>${ra.chutes_por_gol != null ? fmtNum(ra.chutes_por_gol, 1) : '—'}</strong></span>
            <span class="sm-kpi-chip">Chutes Dentro Área: <strong>${ra.pct_chutes_area != null ? `${fmtNum(ra.pct_chutes_area, 1)}%` : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Timing do Jogo — Faixas de 15 Minutos</h2>
              <small>Janelas em que o clube mais produz ou sofre ameaça ao longo dos 90 minutos</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill active" data-timing-tab="gols">Gols (Pró × Sofridos)</button>
            <button type="button" class="df-pill" data-timing-tab="xg">xG (Pró × Contra)</button>
          </div>
          <div id="ch-cl-timing" class="sm-echart"></div>
        </section>
      </div>

      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Raio-X 1º Tempo vs 2º Tempo</h2>
              <small>Variação de gols, xG, volume de finalizações e posse entre as duas etapas</small>
            </div>
          </div>
          <div id="ch-cl-tempos" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Venceu o 1T e ganhou: <strong style="color:var(--df-win)">${ra.pct_vitoria_abriu_1t != null ? `${fmtNum(ra.pct_vitoria_abriu_1t, 1)}%` : '—'}</strong> (${fmtInt(ra.jogos_abriu_1t)}j)</span>
            <span class="sm-kpi-chip">Reação atrás no 1T: <strong>${ra.pct_reacao_atras_1t != null ? `${fmtNum(ra.pct_reacao_atras_1t, 1)}%` : '—'}</strong> (${fmtInt(ra.jogos_atras_1t)}j)</span>
            <span class="sm-kpi-chip">Jogos marcando 2+: <strong>${ra.pct_marcando_2_mais != null ? `${fmtNum(ra.pct_marcando_2_mais, 1)}%` : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Desempenho Mandante (Casa) vs Visitante (Fora)</h2>
              <small>Comparativo de aproveitamento, posse, clean sheets e conversão de xG</small>
            </div>
          </div>
          <div id="ch-cl-mando" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Casa: <strong style="color:var(--df-win)">${fmtInt(mCasa.vitorias || 0)}V ${fmtInt(mCasa.empates || 0)}E ${fmtInt(mCasa.derrotas || 0)}D</strong> · ${mCasa.gols_pro_jogo != null ? fmtNum(mCasa.gols_pro_jogo, 2) : '—'} g/j · ${mCasa.xg_pro_jogo != null ? fmtNum(mCasa.xg_pro_jogo, 2) : '—'} xG/j</span>
            <span class="sm-kpi-chip">Fora: <strong style="color:#bba0ff">${fmtInt(mFora.vitorias || 0)}V ${fmtInt(mFora.empates || 0)}E ${fmtInt(mFora.derrotas || 0)}D</strong> · ${mFora.gols_pro_jogo != null ? fmtNum(mFora.gols_pro_jogo, 2) : '—'} g/j · ${mFora.xg_pro_jogo != null ? fmtNum(mFora.xg_pro_jogo, 2) : '—'} xG/j</span>
          </div>
        </section>
      </div>

      <!-- BLOCO 3: SHOTMAP DO CLUBE & RAIO-X DAS FINALIZAÇÕES -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Mapa de Finalizações do Clube (Shotmap Pró)</h2>
              <small>Posição e valor de xG das finalizações recentes — passe o mouse em cada ponto</small>
            </div>
            <div style="display:flex;gap:5px;flex-wrap:wrap;">
              <button type="button" class="df-pill ${filtroShotmap === 'todas' ? 'active' : ''}" data-smf="todas">Todas (${(fin.shotmap || []).length})</button>
              <button type="button" class="df-pill ${filtroShotmap === 'gols' ? 'active' : ''}" data-smf="gols">Gols</button>
              <button type="button" class="df-pill ${filtroShotmap === 'gc' ? 'active' : ''}" data-smf="gc">xG ≥ 0,30</button>
            </div>
          </div>
          <div id="sm-clube-shotmap-slot"></div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Distribuição de Finalizações (Raio-X Interativo)</h2>
              <small>Alterne entre desfecho, parte do corpo, origem e região do chute no gol</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill active" data-fin-tab="desfecho">Desfecho</button>
            <button type="button" class="df-pill" data-fin-tab="corpo">Parte do Corpo</button>
            <button type="button" class="df-pill" data-fin-tab="situacao">Situação</button>
            <button type="button" class="df-pill" data-fin-tab="regiao">Região no Gol</button>
          </div>
          <div id="ch-cl-fin-break" class="sm-echart"></div>
        </section>
      </div>

      <!-- BLOCO 4: TIMELINE JOGO A JOGO & EVOLUÇÃO MULTI-TEMPORADA -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Timeline Jogo a Jogo (Média Móvel 5j & Zoom)</h2>
              <small>Use o controle inferior ou o scroll do mouse para dar zoom em sequências de jogos</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill ${temXgCurva ? 'active' : ''}" data-tl-tab="xg">xG Pró × xGA (MM 5j)</button>
            <button type="button" class="df-pill ${!temXgCurva ? 'active' : ''}" data-tl-tab="rating">Rating × Posse</button>
          </div>
          <div id="ch-cl-timeline" class="sm-echart-lg"></div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Evolução Multi-Temporada do Clube</h2>
              <small>Curva histórica completa entre todas as temporadas cadastradas no banco</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            <button type="button" class="df-pill active" data-hist-tab="campanha">Campanha & PPG</button>
            <button type="button" class="df-pill" data-hist-tab="xg">Gols × xG & Conv.</button>
            <button type="button" class="df-pill" data-hist-tab="posse">Posse & Rating</button>
            <button type="button" class="df-pill" data-hist-tab="defesa">Defesa & Clean Sheets</button>
            <button type="button" class="df-pill" data-hist-tab="fisico">Físico</button>
          </div>
          <div id="ch-cl-historico" class="sm-echart-lg"></div>
        </section>
      </div>

      <!-- BLOCO 5: TODAS AS ESTATÍSTICAS COLETIVAS DO BANCO -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Ataque, Finalizações & Presença Ofensiva (Média / Jogo)</h2>
              <small>Volume de chutes, grandes chances, área adversária e entradas no terço final</small>
            </div>
          </div>
          <div id="ch-cl-ofensivo" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Finalizações Totais: <strong>${fmtInt(t.total_finalizacoes || 0)}</strong></span>
            <span class="sm-kpi-chip">Na Trave: <strong>${fmtInt(t.bolas_na_trave || 0)}</strong></span>
            <span class="sm-kpi-chip">Grandes Chances: <strong>${fmtInt(t.grandes_chances_criadas || 0)}</strong> (${fmtInt(t.grandes_chances_convertidas || 0)} conv.)</span>
            <span class="sm-kpi-chip">Impedimentos/j: <strong>${m.impedimentos != null ? fmtNum(m.impedimentos, 1) : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Construção, Passes, Dribles & Duelos (% Acerto)</h2>
              <small>Eficiência coletiva em passes, lançamentos, cruzamentos, dribles e duelos</small>
            </div>
          </div>
          <div id="ch-cl-passes" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Passes/j: <strong>${m.passes_certos != null ? fmtNum(m.passes_certos, 0) : '—'}</strong> / ${m.total_passes != null ? fmtNum(m.total_passes, 0) : '—'}</span>
            <span class="sm-kpi-chip">Profundidade/j: <strong>${m.passes_profundidade_certos != null ? fmtNum(m.passes_profundidade_certos, 1) : '—'}</strong></span>
            <span class="sm-kpi-chip">Laterais/j: <strong>${m.arremessos_laterais != null ? fmtNum(m.arremessos_laterais, 1) : '—'}</strong></span>
            <span class="sm-kpi-chip">Desarmado/j: <strong>${m.desarmado != null ? fmtNum(m.desarmado, 1) : '—'}</strong></span>
          </div>
        </section>
      </div>

      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Defesa, Pressão, Goleiros & Disciplina (Média / Jogo)</h2>
              <small>Ações defensivas sem bola, segurança da meta e cartões</small>
            </div>
          </div>
          <div id="ch-cl-defesa" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Gols Evitados: <strong style="color:${(ra.gols_evitados_total ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${fmtSigned(ra.gols_evitados_total, 2)}</strong></span>
            <span class="sm-kpi-chip">Grandes Defesas: <strong>${fmtInt(t.grandes_defesas || 0)}</strong></span>
            <span class="sm-kpi-chip">Pên. Defendidos: <strong>${fmtInt(t.penaltis_defendidos || 0)}</strong></span>
            <span class="sm-kpi-chip">Erros p/ Gol: <strong>${fmtInt(t.erros_gol || 0)}</strong></span>
            <span class="sm-kpi-chip">Amarelos / Verm.: <strong>${fmtInt(t.cartoes_amarelos || 0)} / ${fmtInt(t.cartoes_vermelhos || 0)}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Conversão de xG por Atleta (Principais Finalizadores)</h2>
              <small>Quem está superando ou desperdiçando o xG criado pelo sistema ofensivo do clube</small>
            </div>
          </div>
          <div id="ch-cl-elenco-xg" class="sm-echart"></div>
        </section>
      </div>

      <!-- BLOCO 6: INTELIGÊNCIA FÍSICA COLETIVA -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Inteligência Física: Corrida & Sprints × Resultado</h2>
              <small>Distribuição de Vitórias, Empates e Derrotas quando supera ou fica abaixo do rival</small>
            </div>
          </div>
          <div id="ch-cl-fisico-corr" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Média Distância: <strong>${fis.km_jogo != null ? `${fmtNum(fis.km_jogo, 1)} km/j` : '—'}</strong></span>
            <span class="sm-kpi-chip">Sprints/j: <strong>${fis.sprints_jogo != null ? fmtNum(fis.sprints_jogo, 0) : '—'}</strong></span>
            <span class="sm-kpi-chip">PPG Correndo +: <strong style="color:var(--df-win)">${fis.correu_mais?.ppg != null ? fmtNum(fis.correu_mais.ppg, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">PPG Correndo −: <strong style="color:var(--df-loss)">${fis.correu_menos?.ppg != null ? fmtNum(fis.correu_menos.ppg, 2) : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Zonas de Velocidade (km / jogo) & Picos do Elenco</h2>
              <small>Distribuição da distância percorrida por intensidade + velocistas do elenco</small>
            </div>
            ${fis.top_speed_coletivo != null ? `<span class="sm-tier-pill" style="color:var(--df-orange)">Pico ${fmtNum(fis.top_speed_coletivo, 1)} km/h</span>` : ''}
          </div>
          <div id="ch-cl-fisico-zonas" class="sm-echart-sm"></div>
          ${(fis.top_velocistas || []).length ? `
            <div class="sm-kpi-strip">
              ${fis.top_velocistas.slice(0, 5).map(v => `
                <a class="sm-kpi-chip" href="/jogador/${v.id_jogador}" title="Vel. máx. ${fmtNum(v.vel_max_kmh, 1)} km/h · ${v.km_p90 != null ? `${fmtNum(v.km_p90, 1)} km/90` : ''}">
                  <span>${esc(v.nome_jogador)}</span>
                  <strong style="color:var(--df-orange)">${fmtNum(v.vel_max_kmh, 1)} km/h</strong>
                </a>`).join('')}
            </div>` : ''}
        </section>
      </div>

      <!-- BLOCO 7: FORMAÇÕES TÁTICAS & COMPETIÇÕES -->
      <section id="sm-clube-formacoes" class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div>
            <h2>Desempenho por Formação Tática (${esc(labelPeriodo)})</h2>
            <small>Clique no cabeçalho de qualquer coluna para ordenar · aproveitamento, xG, conversão e solidez por esquema</small>
          </div>
          <span class="df-count">${fmtInt(formacoes.length)} formação(ões)</span>
        </div>
        <div id="sm-clube-formacoes-slot"></div>
      </section>

      ${comps.length ? `
        <section class="sm-card" style="margin-bottom:16px;">
          <div class="sm-card-head">
            <div>
              <h2>Desempenho por Competição (${esc(labelPeriodo)})</h2>
              <small>Consolidação por torneio com eficiência de xG, clean sheets e rating coletivo</small>
            </div>
            <span class="df-count">${fmtInt(comps.length)} competição(ões)</span>
          </div>
          <div class="table-wrap">
            <table class="data-table sm-table-compact">
              <thead>
                <tr>
                  <th>Competição</th><th>Jogos</th><th>V</th><th>E</th><th>D</th><th>Aprov. %</th><th>PPG</th>
                  <th>Gols</th><th>xG</th><th>Conv. xG %</th><th>xGA</th><th>Clean Sheets</th><th>Posse</th><th>Rating</th>
                </tr>
              </thead>
              <tbody>
                ${comps.map(cp => `
                  <tr>
                    <td><a class="sm-cell-club" href="/liga/${cp.id_campeonato}">${logoLiga(cp.url_liga, cp.campeonato, 'xs')} <strong>${esc(cp.campeonato)}</strong></a></td>
                    <td><strong>${fmtInt(cp.jogos)}</strong></td>
                    <td style="color:var(--df-win);font-weight:700;">${fmtInt(cp.vitorias)}</td>
                    <td class="df-muted">${fmtInt(cp.empates)}</td>
                    <td style="color:var(--df-loss);">${fmtInt(cp.derrotas)}</td>
                    <td><strong style="color:var(--df-orange)">${cp.aproveitamento_pct != null ? `${fmtNum(cp.aproveitamento_pct, 1)}%` : '—'}</strong></td>
                    <td><strong>${cp.ppg != null ? fmtNum(cp.ppg, 2) : '—'}</strong></td>
                    <td><strong>${fmtInt(cp.gols_pro)}</strong> : ${fmtInt(cp.gols_contra)}</td>
                    <td>${cp.xg_pro != null ? fmtNum(cp.xg_pro, 1) : '—'}</td>
                    <td style="color:${(cp.xg_aproveitamento_pct ?? 100) >= 100 ? 'var(--df-win)' : 'var(--df-draw)'};font-weight:700;">${cp.xg_aproveitamento_pct != null ? `${fmtNum(cp.xg_aproveitamento_pct, 1)}%` : '—'}</td>
                    <td class="df-muted">${cp.xg_contra != null ? fmtNum(cp.xg_contra, 1) : '—'}</td>
                    <td style="color:#38d9d9;">${fmtInt(cp.clean_sheets)} <small class="df-muted">(${cp.clean_sheets_pct != null ? `${fmtNum(cp.clean_sheets_pct, 0)}%` : '—'})</small></td>
                    <td>${cp.posse_media != null ? `${fmtNum(cp.posse_media, 1)}%` : '—'}</td>
                    <td>${cp.rating != null ? `<span class="sm-rate ${ratingClass(cp.rating)}">${fmtNum(cp.rating, 2)}</span>` : '—'}</td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </section>` : ''}

      <!-- BLOCO 8: CATÁLOGO COMPLETO DE ESTATÍSTICAS COLETIVAS -->
      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div>
            <h2>Catálogo Completo de Métricas Coletivas (${esc(labelPeriodo)})</h2>
            <small>Visão tabular de todas as estatísticas ofensivas, de construção, defensivas e disciplinares</small>
          </div>
        </div>
        ${renderCatalogoMetricas(ra, m, t)}
      </section>
    </section>

    <!-- ÚLTIMAS PARTIDAS -->
    <section class="sm-card">
      <div class="sm-card-head"><div><h2>Últimas Partidas</h2><small>${esc(c.clube)} (${esc(labelPeriodo)})</small></div></div>
      ${(data.jogos || []).map(j => {
        const ehCasa = Number(j.id_mandante) === Number(c.id_clube);
        const gp = ehCasa ? j.gols_mandante : j.gols_visitante;
        const gc = ehCasa ? j.gols_visitante : j.gols_mandante;
        const corRes = (gp != null && gc != null)
          ? (gp > gc ? 'var(--df-win)' : gp < gc ? 'var(--df-loss)' : 'var(--df-draw)')
          : 'var(--df-border)';
        return `
          <a class="sm-match-card" href="/jogo/${j.id_jogo}">
            <span class="df-muted sm-hide-sm" style="font-size:11px;">${fmtDate(j.data_partida)}</span>
            <span class="sm-team-r"><span>${esc(j.mandante)}</span>${escudoClube(j.escudo_mandante, j.mandante, 'sm')}</span>
            <span class="sm-score-pill" style="border-color:${corRes}">${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</span>
            <span class="sm-team-l">${escudoClube(j.escudo_visitante, j.visitante, 'sm')}<span>${esc(j.visitante)}</span></span>
            <span class="df-muted sm-hide-sm" style="font-size:11px;text-align:right;">${esc(j.campeonato)}</span>
          </a>`;
      }).join('')}
    </section>
  `;

  montarEditorNome(root.querySelector('#sm-nome-clube-slot'), {
    nomeAtual: c.clube,
    endpoint: `/api/clube/${c.id_clube}/nome`,
    rotulo: 'nome do clube',
    onSalvo: novo => {
      c.clube = novo;
      document.title = `${novo} | Futebol em Dados`;
    },
  });

  root.querySelector('#sm-gerar-publicacao')?.addEventListener('click', () => {
    abrirGeradorPublicacao({
      tipo: 'clube',
      data,
      temporadaAtual: data.temporada || '',
    });
  });

  root.querySelectorAll('[data-temp]').forEach(b => b.addEventListener('click', () => {
    tempAtiva = b.dataset.temp;
    carregar();
  }));

  root.querySelectorAll('[data-ef]').forEach(b => b.addEventListener('click', () => {
    filtroElenco = b.dataset.ef;
    render(data);
  }));

  const shotSlot = root.querySelector('#sm-clube-shotmap-slot');
  renderShotmapBloco(shotSlot, fin.shotmap || []);
  root.querySelectorAll('[data-smf]').forEach(b => b.addEventListener('click', () => {
    filtroShotmap = b.dataset.smf;
    root.querySelectorAll('[data-smf]').forEach(x => x.classList.toggle('active', x.dataset.smf === filtroShotmap));
    renderShotmapBloco(shotSlot, fin.shotmap || []);
  }));

  renderTabelaFormacoes(root.querySelector('#sm-clube-formacoes-slot'), formacoes);

  // Renderiza todos os gráficos ECharts (aguardando defer se necessário)
  const mountCharts = () => renderClubCharts(root, data);
  if (typeof window.echarts !== 'undefined') {
    mountCharts();
  } else {
    let tries = 0;
    const iv = setInterval(() => {
      tries++;
      if (typeof window.echarts !== 'undefined' || tries > 40) {
        clearInterval(iv);
        mountCharts();
      }
    }, 100);
  }
}

document.addEventListener('df:theme', () => {
  if (ultimoPayload) {
    disposeClubCharts();
    renderClubCharts(root, ultimoPayload);
  }
});

async function carregar() {
  try {
    const q = tempAtiva ? `?temporada=${encodeURIComponent(tempAtiva)}` : '';
    const res = await fetch(`/api/clube/${idClube}${q}`);
    if (!res.ok) throw new Error('Clube não encontrado.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar clube</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
