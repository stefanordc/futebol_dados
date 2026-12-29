/* Futebol em Dados — Página "Gols": Análise Minuciosa (Nominal & Proporcional · Mín. 5 Gols) */
import { esc, fmtNum, fmtInt, avatarJogador, escudoClube } from './ui.js?v=fd-v7';

const root = document.getElementById('conteudo');
const qsInit = new URLSearchParams(location.search);

const state = {
  categoria: qsInit.get('categoria') || 'penalti',
  modo: qsInit.get('modo') || 'proporcional',
  ordem: qsInit.get('ordem') || 'desc',
  temporada: qsInit.get('temporada') || '',
  campeonato_id: qsInit.get('campeonato_id') || '',
  posicao: qsInit.get('posicao') || '',
  busca: qsInit.get('busca') || '',
  pagina: Number(qsInit.get('pagina') || 1) || 1,
};

let ultimoPayload = null;
let charts = [];
let resizeBound = false;
let buscaTimer = null;

function disposeCharts() {
  for (const ch of charts) {
    try { ch.dispose(); } catch {}
  }
  charts = [];
}

function getPalette() {
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  return {
    text: isLight ? '#18212f' : '#e8edf5',
    muted: isLight ? '#5c6b80' : '#96a5ba',
    grid: isLight ? 'rgba(24,33,47,0.10)' : 'rgba(255,255,255,0.08)',
    surface: isLight ? '#ffffff' : '#141923',
    tooltipBg: isLight ? 'rgba(255,255,255,0.96)' : 'rgba(15,19,28,0.96)',
    tooltipBorder: isLight ? '#d8e0ec' : '#2a3447',
    orange: '#ff762e',
    green: '#4ad7a0',
    blue: '#75bef5',
    yellow: '#f2bf63',
    purple: '#bba0ff',
    red: '#ff7385',
    cyan: '#38d9d9',
    pink: '#f472b6',
  };
}

function createChart(el, option) {
  if (!el || typeof window.echarts === 'undefined') return null;
  const inst = window.echarts.init(el, null, { renderer: 'canvas' });
  inst.setOption({
    animation: true,
    animationDuration: 750,
    animationEasing: 'cubicOut',
    textStyle: { fontFamily: 'inherit' },
    ...option,
  });
  charts.push(inst);
  if (!resizeBound) {
    resizeBound = true;
    window.addEventListener('resize', () => {
      for (const c of charts) {
        try { c.resize(); } catch {}
      }
    });
  }
  return inst;
}

function baseTooltip(P, trigger = 'axis') {
  return {
    trigger,
    backgroundColor: P.tooltipBg,
    borderColor: P.tooltipBorder,
    borderWidth: 1,
    textStyle: { color: P.text, fontSize: 12 },
    padding: [10, 13],
    extraCssText: 'border-radius:10px;box-shadow:0 10px 28px rgba(0,0,0,0.35);',
  };
}

function renderCharts(data) {
  disposeCharts();
  if (typeof window.echarts === 'undefined') return;
  const P = getPalette();
  const rg = data.resumo_global || {};
  const cat = data.categoria || {};
  const top = data.top_grafico || [];
  const corCat = cat.cor || P.orange;

  // 1. Top 12 da Categoria (Nominal × Proporcional %)
  const elTop = root.querySelector('#ch-gols-top');
  if (elTop && top.length) {
    const ehProp = data.modo === 'proporcional';
    createChart(elTop, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const r = top[params[0].dataIndex];
          return `<strong>${r.nome_jogador}</strong> (${r.clube || '—'})<br/>
            Total de gols: <strong>${fmtInt(r.gols_total)}</strong><br/>
            ${cat.label} (Nominal): <strong style="color:${corCat}">${fmtInt(r.valor_nominal)} gols</strong><br/>
            Proporção sobre o total: <strong style="color:${P.cyan}">${fmtNum(r.valor_proporcional, 1)}%</strong>`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 50, top: 36, bottom: 72 },
      xAxis: {
        type: 'category',
        data: top.map(x => x.nome_jogador),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, rotate: 24, interval: 0, width: 92, overflow: 'truncate' },
      },
      yAxis: [
        { type: 'value', name: ehProp ? '% dos Gols' : 'Gols', max: ehProp ? 100 : undefined, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11, formatter: ehProp ? '{value}%' : '{value}' } },
        { type: 'value', name: ehProp ? 'Gols (Qtd)' : '% dos Gols', max: ehProp ? undefined : 100, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: ehProp ? '{value}' : '{value}%' } },
      ],
      series: [
        {
          name: ehProp ? 'Proporcional (%)' : 'Nominal (Gols)',
          type: 'bar',
          barMaxWidth: 28,
          data: top.map(x => ehProp ? x.valor_proporcional : x.valor_nominal),
          itemStyle: { color: corCat, borderRadius: [6, 6, 0, 0] },
          label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => ehProp ? `${fmtNum(p.value, 0)}%` : fmtInt(p.value) },
        },
        {
          name: ehProp ? 'Nominal (Gols)' : 'Proporcional (%)',
          type: 'line',
          yAxisIndex: 1,
          smooth: 0.3,
          symbol: 'circle',
          symbolSize: 8,
          data: top.map(x => ehProp ? x.valor_nominal : x.valor_proporcional),
          itemStyle: { color: P.cyan, borderColor: P.surface, borderWidth: 2 },
          lineStyle: { width: 2.6, color: P.cyan },
        },
      ],
    });
  } else if (elTop) {
    elTop.innerHTML = `<div class="df-muted" style="padding:36px;text-align:center;">Sem atletas com ≥ ${data.min_gols || 5} gols para o filtro aplicado.</div>`;
  }

  // 2. Anatomia Global por Origem / Situação
  const elSit = root.querySelector('#ch-gols-situacao');
  const sits = (rg.por_situacao || []).filter(x => x.total > 0).sort((a, b) => b.total - a.total);
  if (elSit && sits.length) {
    const tot = rg.total_gols || 1;
    const cols = [P.blue, P.green, P.yellow, P.orange, P.purple, P.cyan, P.pink];
    createChart(elSit, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = sits[p[0].dataIndex];
          return `<strong>${r.label}</strong><br/>Gols: <strong>${fmtInt(r.total)}</strong> (${fmtNum(r.total * 100 / tot, 1)}% do total)`;
        },
      },
      grid: { left: 132, right: 64, top: 18, bottom: 24 },
      xAxis: { type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 10.5 } },
      yAxis: { type: 'category', inverse: true, data: sits.map(x => x.label), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 } },
      series: [{
        type: 'bar',
        barMaxWidth: 22,
        data: sits.map((x, i) => ({ value: x.total, itemStyle: { color: cols[i % cols.length], borderRadius: [0, 6, 6, 0] } })),
        label: { show: true, position: 'right', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => `${fmtNum(p.value * 100 / tot, 1)}%` },
      }],
    });
  }

  // 3. Timing de 15 em 15 minutos
  const elMin = root.querySelector('#ch-gols-minutos');
  const mins = rg.por_faixa_minuto || [];
  if (elMin && mins.length) {
    const tot = mins.reduce((a, b) => a + b.total, 0) || 1;
    createChart(elMin, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = mins[p[0].dataIndex];
          return `<strong>Minutos ${r.faixa}</strong><br/>Gols marcados: <strong style="color:${P.green}">${fmtInt(r.total)}</strong> (${fmtNum(r.total * 100 / tot, 1)}%)`;
        },
      },
      grid: { left: 52, right: 18, top: 24, bottom: 34 },
      xAxis: { type: 'category', data: mins.map(x => x.faixa), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.text, fontSize: 11, fontWeight: 700 } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 10.5 } },
      series: [{
        type: 'bar',
        barMaxWidth: 36,
        data: mins.map((x, i) => ({
          value: x.total,
          itemStyle: { color: i === 5 ? P.orange : P.green, borderRadius: [6, 6, 0, 0] },
        })),
        label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => `${fmtNum(p.value * 100 / tot, 1)}%` },
      }],
    });
  }

  // 4. Parte do Corpo & Região no Gol (com abas)
  const elCorpo = root.querySelector('#ch-gols-corpo-regiao');
  let corpoChart = null;
  const drawCorpoRegiao = modo => {
    const items = modo === 'regiao'
      ? (rg.por_regiao_gol || []).map(x => ({ name: x.label, value: x.total }))
      : (rg.por_corpo || []).filter(x => x.total > 0).map(x => ({ name: x.label, value: x.total }));
    if (!items.length || !elCorpo) return;
    const opt = {
      color: [P.green, P.blue, P.orange, P.purple, P.yellow, P.cyan, P.red, P.pink],
      tooltip: {
        ...baseTooltip(P, 'item'),
        formatter: p => `<strong>${p.name}</strong><br/>Gols: <strong>${fmtInt(p.value)}</strong> (${p.percent}%)`,
      },
      legend: { type: 'scroll', bottom: 0, textStyle: { color: P.muted, fontSize: 11 }, pageIconColor: P.orange, pageTextStyle: { color: P.muted } },
      series: [{
        type: 'pie',
        radius: ['40%', '66%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderRadius: 7, borderColor: P.surface, borderWidth: 2 },
        label: { color: P.text, fontSize: 10.5, formatter: p => p.percent >= 3 ? `${p.name}: ${p.percent}%` : '' },
        data: items,
      }],
    };
    if (corpoChart && !corpoChart.isDisposed()) corpoChart.setOption(opt, true);
    else corpoChart = createChart(elCorpo, opt);
  };
  drawCorpoRegiao('corpo');
  root.querySelectorAll('[data-cr-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-cr-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawCorpoRegiao(btn.dataset.crTab);
    });
  });
}

function renderDestaques(destaques) {
  const cards = [
    ['penalti', 'Especialista em Pênalti', '#ff762e'],
    ['assistencia', 'Maior Dependência de Assist.', '#75bef5'],
    ['cabeca', 'Rei do Jogo Aéreo (Cabeça)', '#4ad7a0'],
    ['bola_parada', 'Ameaça em Bola Parada', '#f2bf63'],
    ['contra_ataque', 'Letal em Contra-ataque', '#38d9d9'],
    ['fora_area', 'Artilheiro de Fora da Área', '#bba0ff'],
  ];
  const valid = cards.filter(([k]) => destaques?.[k]);
  if (!valid.length) return '';

  return `
    <section class="sm-gols-destaques-grid" style="margin-bottom:18px;">
      ${valid.map(([key, titulo, cor]) => {
        const d = destaques[key];
        const prop = d.proporcional;
        const nom = d.nominal;
        const isAct = state.categoria === key;
        return `
          <div class="sm-gols-dest-card ${isAct ? 'is-active' : ''}" data-pick-cat="${key}" style="--dest-cor:${cor}">
            <div class="sm-gols-dest-head">
              <span style="color:${cor};font-weight:850;font-size:11px;text-transform:uppercase;letter-spacing:.06em;">${esc(titulo)}</span>
            </div>
            <div class="sm-gols-dest-row">
              <span class="sm-gols-badge-mode">% Prop.</span>
              <a class="sm-cell-player" href="/jogador/${prop.id_jogador}" style="min-width:0;flex:1;">
                ${avatarJogador(prop.url_foto, prop.nome_jogador, 'xs')}
                <div style="min-width:0;">
                  <strong style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(prop.nome_jogador)}</strong>
                  <small>${esc(prop.clube || '—')}</small>
                </div>
              </a>
              <strong style="color:${cor};font-size:15px;white-space:nowrap;">${fmtNum(prop.pct, 1)}% <small class="df-muted">(${prop.valor}/${prop.gols_total})</small></strong>
            </div>
            <div class="sm-gols-dest-row">
              <span class="sm-gols-badge-mode">Nominal</span>
              <a class="sm-cell-player" href="/jogador/${nom.id_jogador}" style="min-width:0;flex:1;">
                ${avatarJogador(nom.url_foto, nom.nome_jogador, 'xs')}
                <div style="min-width:0;">
                  <strong style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(nom.nome_jogador)}</strong>
                  <small>${esc(nom.clube || '—')}</small>
                </div>
              </a>
              <strong style="color:var(--df-text);font-size:15px;white-space:nowrap;">${fmtInt(nom.valor)} <small class="df-muted">(${fmtNum(nom.pct, 0)}%)</small></strong>
            </div>
          </div>`;
      }).join('')}
    </section>`;
}

function render(data) {
  ultimoPayload = data;
  const rg = data.resumo_global || {};
  const cat = data.categoria || {};
  const cats = data.catalogo_categorias || [];
  const filtros = data.filtros || {};
  const itens = data.itens || [];
  const corCat = cat.cor || '#ff762e';
  const ehProp = data.modo === 'proporcional';
  const minG = data.min_gols || 5;

  root.innerHTML = `
    <div class="df-intro" style="margin-bottom:16px;">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> LABORATÓRIO DE GOLS · ANÁLISE NOMINAL & PROPORCIONAL</div>
        <h1 style="margin:4px 0 6px;font-size:clamp(22px,2.4vw,30px);">Análise Minuciosa de Todos os Gols</h1>
        <p style="margin:0;">Descubra quem marca mais de pênalti, quem mais depende de assistência, os maiores especialistas no jogo aéreo, bola parada, contra-ataque e fora da área — tanto em volume <strong>nominal</strong> quanto em peso <strong>proporcional (%)</strong> sobre o total de gols.</p>
      </div>
      <div class="sm-gols-cutoff-badge">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
        <span>Critério mínimo: <strong>≥ ${minG} gols marcados</strong> no recorte selecionado</span>
      </div>
    </div>

    <!-- KPIs GLOBAIS DOS GOLS -->
    <section class="sm-player-summary-grid">
      <div class="sm-summary-card" style="--card-accent:rgba(74,215,160,.22)">
        <span class="sm-sum-label">Gols Analisados</span>
        <strong class="sm-sum-val" style="color:var(--df-win)">${fmtInt(rg.total_gols)}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.jogadores_elegiveis)} atletas elegíveis (≥ ${minG} gols) · xG méd. ${rg.xg_medio_gol != null ? fmtNum(rg.xg_medio_gol, 2) : '—'}</span>
      </div>
      <div class="sm-summary-card" style="--card-accent:rgba(255,118,46,.22)">
        <span class="sm-sum-label">Gols de Pênalti</span>
        <strong class="sm-sum-val" style="color:var(--df-orange)">${rg.pct_penalti != null ? `${fmtNum(rg.pct_penalti, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.gols_penalti)} gols convertidos da marca da cal</span>
      </div>
      <div class="sm-summary-card" style="--card-accent:rgba(117,190,245,.22)">
        <span class="sm-sum-label">Com Assistência</span>
        <strong class="sm-sum-val" style="color:var(--df-chart-2)">${rg.pct_assistencia != null ? `${fmtNum(rg.pct_assistencia, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.gols_assistencia)} gols com passe direto para finalização</span>
      </div>
      <div class="sm-summary-card" style="--card-accent:rgba(74,215,160,.22)">
        <span class="sm-sum-label">Gols de Cabeça</span>
        <strong class="sm-sum-val" style="color:#4ad7a0">${rg.pct_cabeca != null ? `${fmtNum(rg.pct_cabeca, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.gols_cabeca)} gols no jogo aéreo ofensivo</span>
      </div>
      <div class="sm-summary-card" style="--card-accent:rgba(242,191,99,.22)">
        <span class="sm-sum-label">Bola Parada</span>
        <strong class="sm-sum-val" style="color:var(--df-draw)">${rg.pct_bola_parada != null ? `${fmtNum(rg.pct_bola_parada, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.gols_bola_parada)} gols (escanteio, falta, lateral)</span>
      </div>
      <div class="sm-summary-card" style="--card-accent:rgba(187,160,255,.22)">
        <span class="sm-sum-label">Fora da Área & Transição</span>
        <strong class="sm-sum-val" style="color:#bba0ff">${rg.pct_fora_area != null ? `${fmtNum(rg.pct_fora_area, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">${fmtInt(rg.gols_fora_area)} de fora da área · Contra-ataque: ${rg.pct_contra_ataque != null ? `${fmtNum(rg.pct_contra_ataque, 1)}%` : '—'}</span>
      </div>
    </section>

    <!-- CARDS DE DESTAQUES (LÍDER PROPORCIONAL × LÍDER NOMINAL) -->
    ${renderDestaques(data.destaques)}

    <!-- BARRA DE FILTROS + SELETOR DE CATEGORIA E MODO -->
    <section class="sm-card" style="margin-bottom:16px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px;">
        <div>
          <strong style="font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--df-muted);">Escolha a Dimensão da Análise</strong>
          <div style="font-size:12px;color:var(--df-secondary);margin-top:2px;">${esc(cat.desc || '')}</div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
          <span class="df-muted" style="font-size:11.5px;font-weight:750;">Ranquear por:</span>
          <button type="button" class="df-pill ${ehProp ? 'active' : ''}" data-modo="proporcional" ${state.categoria === 'total_gols' ? 'disabled' : ''}>Proporcional (% dos gols)</button>
          <button type="button" class="df-pill ${!ehProp ? 'active' : ''}" data-modo="nominal">Nominal (Total de gols)</button>
        </div>
      </div>

      <div class="sm-chart-tabs" style="margin-bottom:14px;">
        ${cats.map(c => `<button type="button" class="df-pill ${state.categoria === c.chave ? 'active' : ''}" data-cat="${esc(c.chave)}">${esc(c.label)}</button>`).join('')}
      </div>

      <div class="sm-filter-bar" style="margin-bottom:0;padding:12px 14px;">
        <div class="sm-field">
          <label for="g-temp">Temporada</label>
          <select id="g-temp">
            <option value="">Todas as temporadas</option>
            ${(filtros.temporadas || []).map(tp => `<option value="${esc(tp)}" ${state.temporada === tp ? 'selected' : ''}>${esc(tp)}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field" style="min-width:190px;">
          <label for="g-liga">Campeonato</label>
          <select id="g-liga">
            <option value="">Todos os campeonatos</option>
            ${(filtros.ligas || []).map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)}${l.pais ? ` (${esc(l.pais)})` : ''}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field">
          <label for="g-pos">Posição</label>
          <select id="g-pos">
            <option value="">Todas as posições</option>
            ${(filtros.posicoes || []).map(p => `<option value="${esc(p)}" ${state.posicao === p ? 'selected' : ''}>${esc(p)}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field">
          <label for="g-ordem">Ordem</label>
          <select id="g-ordem">
            <option value="desc" ${state.ordem === 'desc' ? 'selected' : ''}>Maior → Menor</option>
            <option value="asc" ${state.ordem === 'asc' ? 'selected' : ''}>Menor → Maior</option>
          </select>
        </div>
        <div class="sm-field sm-field-grow">
          <label for="g-busca">Buscar Jogador ou Clube</label>
          <input id="g-busca" type="search" value="${esc(state.busca)}" placeholder="Ex.: Hulk, Haaland, Palmeiras, Flamengo…">
        </div>
        ${(state.temporada || state.campeonato_id || state.posicao || state.busca) ? `
          <div><button type="button" class="df-secondary-btn" id="g-limpar" style="min-height:40px;padding:0 12px;font-size:12px;">Limpar filtros</button></div>` : ''}
      </div>
    </section>

    <!-- GRÁFICOS INTERATIVOS -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Top 12 — ${esc(cat.label)} (${ehProp ? 'Proporcional %' : 'Nominal'})</h2>
            <small>Comparativo simultâneo do peso proporcional (%) e do volume nominal (mín. ${minG} gols)</small>
          </div>
          <span class="df-count">Mín. ${minG} gols</span>
        </div>
        <div id="ch-gols-top" class="sm-echart-lg"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Origem de Todos os Gols no Recorte</h2>
            <small>Distribuição global dos ${fmtInt(rg.total_gols)} gols por tipo de jogada</small>
          </div>
        </div>
        <div id="ch-gols-situacao" class="sm-echart-lg"></div>
      </section>
    </div>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Timing dos Gols — 15 em 15 Minutos</h2>
            <small>Em quais janelas do jogo mais saem gols (destaque para reta final 76–90+')</small>
          </div>
        </div>
        <div id="ch-gols-minutos" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Parte do Corpo & Regiões no Gol</h2>
            <small>Alterne para ver como e onde os gols entram na meta</small>
          </div>
        </div>
        <div class="sm-chart-tabs">
          <button type="button" class="df-pill active" data-cr-tab="corpo">Parte do Corpo</button>
          <button type="button" class="df-pill" data-cr-tab="regiao">Região no Gol</button>
        </div>
        <div id="ch-gols-corpo-regiao" class="sm-echart"></div>
      </section>
    </div>

    <!-- TABELA RANKING COMPLETA -->
    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <h2>Ranking Completo — ${esc(cat.label)} (${ehProp ? 'Proporcional %' : 'Nominal'})</h2>
          <small>${fmtInt(data.total)} atleta(s) com no mínimo ${minG} gols · Página ${data.pagina} de ${data.total_paginas}</small>
        </div>
        <span class="sm-tier-pill" style="color:${corCat}">Corte: ≥ ${minG} gols</span>
      </div>

      <div class="table-wrap">
        <table class="data-table sm-table-compact">
          <thead>
            <tr>
              <th>#</th>
              <th>Atleta</th>
              <th>Clube</th>
              <th>Pos.</th>
              <th>Gols Totais</th>
              <th style="color:${corCat}">${esc(cat.label)} (Qtd)</th>
              <th style="color:${corCat}">${esc(cat.label)} (% Prop.)</th>
              <th>Pênalti</th>
              <th>Assistidos</th>
              <th>Cabeça</th>
              <th>Bola Parada</th>
              <th>Contra-at.</th>
              <th>Fora Área</th>
              <th>76–90+'</th>
              <th>xG / Gol</th>
            </tr>
          </thead>
          <tbody>
            ${itens.length ? itens.map(r => `
              <tr>
                <td><span class="sm-rank-num">${r.rank}</span></td>
                <td>
                  <a class="sm-cell-player" href="/jogador/${r.id_jogador}">
                    ${avatarJogador(r.url_foto, r.nome_jogador, 'xs')}
                    <div>
                      <strong>${esc(r.nome_jogador)}</strong>
                      <small>${esc(r.campeonato || '')}</small>
                    </div>
                  </a>
                </td>
                <td>
                  ${r.id_clube
                    ? `<a class="sm-cell-club" href="/clube/${r.id_clube}">${escudoClube(r.url_escudo, r.clube, 'xs')} ${esc(r.clube || '—')}</a>`
                    : esc(r.clube || '—')}
                </td>
                <td>${esc(r.posicao || '—')}</td>
                <td><strong>${fmtInt(r.gols_total)}</strong></td>
                <td><strong style="color:${!ehProp ? corCat : 'var(--df-text)'};font-size:13.5px;">${fmtInt(r.valor_nominal)}</strong></td>
                <td>
                  <span class="sm-bar-track"><span class="sm-bar-fill" style="width:${Math.min(100, r.valor_proporcional)}%;background:${corCat};"></span></span>
                  <strong style="color:${ehProp ? corCat : 'var(--df-text)'};">${fmtNum(r.valor_proporcional, 1)}%</strong>
                </td>
                <td>${fmtInt(r.gols_penalti)} <small class="df-muted">(${fmtNum(r.pct_penalti, 0)}%)</small></td>
                <td>${fmtInt(r.gols_assistencia)} <small class="df-muted">(${fmtNum(r.pct_assistencia, 0)}%)</small></td>
                <td>${fmtInt(r.gols_cabeca)} <small class="df-muted">(${fmtNum(r.pct_cabeca, 0)}%)</small></td>
                <td>${fmtInt(r.gols_bola_parada)} <small class="df-muted">(${fmtNum(r.pct_bola_parada, 0)}%)</small></td>
                <td>${fmtInt(r.gols_contra_ataque)} <small class="df-muted">(${fmtNum(r.pct_contra_ataque, 0)}%)</small></td>
                <td>${fmtInt(r.gols_fora_area)} <small class="df-muted">(${fmtNum(r.pct_fora_area, 0)}%)</small></td>
                <td>${fmtInt(r.gols_finais)} <small class="df-muted">(${fmtNum(r.pct_finais, 0)}%)</small></td>
                <td>${r.xg_medio_gol != null ? fmtNum(r.xg_medio_gol, 2) : '—'}</td>
              </tr>`).join('') : `<tr><td colspan="15" style="text-align:center;padding:28px;" class="df-muted">Nenhum atleta com ≥ ${minG} gols encontrado para esses filtros.</td></tr>`}
          </tbody>
        </table>
      </div>

      ${data.total_paginas > 1 ? `
        <div class="sm-pagination">
          <span class="df-muted" style="font-size:12px;">Mostrando ${itens.length} de ${fmtInt(data.total)} atletas (mín. ${minG} gols)</span>
          <div class="sm-pagination-btns">
            <button type="button" class="df-secondary-btn" id="g-prev" ${data.pagina <= 1 ? 'disabled' : ''}>← Anterior</button>
            <span class="df-count">Página ${data.pagina} / ${data.total_paginas}</span>
            <button type="button" class="df-secondary-btn" id="g-next" ${data.pagina >= data.total_paginas ? 'disabled' : ''}>Próxima →</button>
          </div>
        </div>` : ''}
    </section>
  `;

  // Eventos
  root.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => {
    state.categoria = b.dataset.cat;
    if (state.categoria === 'total_gols') state.modo = 'nominal';
    state.pagina = 1;
    carregar();
  }));
  root.querySelectorAll('[data-pick-cat]').forEach(card => card.addEventListener('click', ev => {
    if (ev.target.closest('a')) return;
    state.categoria = card.dataset.pickCat;
    state.pagina = 1;
    carregar();
  }));
  root.querySelectorAll('[data-modo]').forEach(b => b.addEventListener('click', () => {
    if (b.disabled) return;
    state.modo = b.dataset.modo;
    state.pagina = 1;
    carregar();
  }));

  root.querySelector('#g-temp')?.addEventListener('change', ev => { state.temporada = ev.target.value; state.pagina = 1; carregar(); });
  root.querySelector('#g-liga')?.addEventListener('change', ev => { state.campeonato_id = ev.target.value; state.pagina = 1; carregar(); });
  root.querySelector('#g-pos')?.addEventListener('change', ev => { state.posicao = ev.target.value; state.pagina = 1; carregar(); });
  root.querySelector('#g-ordem')?.addEventListener('change', ev => { state.ordem = ev.target.value; state.pagina = 1; carregar(); });
  root.querySelector('#g-busca')?.addEventListener('input', ev => {
    state.busca = ev.target.value;
    state.pagina = 1;
    clearTimeout(buscaTimer);
    buscaTimer = setTimeout(carregar, 320);
  });
  root.querySelector('#g-limpar')?.addEventListener('click', () => {
    state.temporada = '';
    state.campeonato_id = '';
    state.posicao = '';
    state.busca = '';
    state.pagina = 1;
    carregar();
  });
  root.querySelector('#g-prev')?.addEventListener('click', () => { if (state.pagina > 1) { state.pagina--; carregar(); } });
  root.querySelector('#g-next')?.addEventListener('click', () => { if (state.pagina < data.total_paginas) { state.pagina++; carregar(); } });

  const mount = () => renderCharts(data);
  if (typeof window.echarts !== 'undefined') mount();
  else {
    let t = 0;
    const iv = setInterval(() => {
      t++;
      if (typeof window.echarts !== 'undefined' || t > 40) { clearInterval(iv); mount(); }
    }, 100);
  }
}

document.addEventListener('df:theme', () => {
  if (ultimoPayload) renderCharts(ultimoPayload);
});

async function carregar() {
  try {
    const qs = new URLSearchParams();
    qs.set('categoria', state.categoria);
    qs.set('modo', state.modo);
    qs.set('ordem', state.ordem);
    qs.set('pagina', String(state.pagina));
    if (state.temporada) qs.set('temporada', state.temporada);
    if (state.campeonato_id) qs.set('campeonato_id', state.campeonato_id);
    if (state.posicao) qs.set('posicao', state.posicao);
    if (state.busca.trim()) qs.set('busca', state.busca.trim());
    const res = await fetch(`/api/gols?${qs.toString()}`);
    if (!res.ok) throw new Error(`Erro HTTP ${res.status}`);
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar análise de gols</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
