/* Futebol em Dados — Página "Gols": Análise Minuciosa (Nominal & Proporcional · Mín. 5 Gols)
 * Filtros pesquisáveis com autocompletar em tempo real (Temporada, País, Clube, Posição, Jogador e Campeonato)
 * e ordenação clicável em todos os cabeçalhos da tabela (maior→menor e menor→maior).
 */
import { esc, fmtNum, fmtInt, avatarJogador, escudoClube } from './ui.js?v=fd-v7';

const root = document.getElementById('conteudo');
const qsInit = new URLSearchParams(location.search);

const state = {
  categoria: qsInit.get('categoria') || 'penalti',
  modo: qsInit.get('modo') || 'proporcional',
  ordenar: qsInit.get('ordenar') || '',
  ordem: qsInit.get('ordem') || 'desc',
  temporada: qsInit.get('temporada') || '',
  campeonato_id: qsInit.get('campeonato_id') || '',
  campeonato_label: '',
  pais: qsInit.get('pais') || '',
  clube: qsInit.get('clube') || '',
  posicao: qsInit.get('posicao') || '',
  jogador: qsInit.get('jogador') || '',
  pagina: Number(qsInit.get('pagina') || 1) || 1,
};

let shellMontado = false;
let ultimoPayload = null;
let charts = [];
let resizeBound = false;
let reqSeq = 0;

// Instâncias dos comboboxes pesquisáveis (mantidas entre re-renders para nunca perder foco ao digitar)
const combos = {};

function normTxt(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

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
    animationDuration: 700,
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

/* ============================================================================
 * COMBOBOX PESQUISÁVEL (filtra opções em tempo real conforme o usuário digita)
 * ============================================================================ */
function createSearchCombo(slotEl, { id, label, placeholder, initialValue = '', onApply }) {
  slotEl.innerHTML = `
    <label for="${esc(id)}">${esc(label)}</label>
    <div class="sm-combo" data-combo-id="${esc(id)}">
      <input id="${esc(id)}" type="text" autocomplete="off" spellcheck="false"
        placeholder="${esc(placeholder)}" value="${esc(initialValue)}">
      <button type="button" class="sm-combo-clear" aria-label="Limpar ${esc(label)}" title="Limpar" ${initialValue ? '' : 'hidden'}>×</button>
      <div class="sm-combo-menu" hidden></div>
    </div>
  `;

  const wrap = slotEl.querySelector('.sm-combo');
  const input = wrap.querySelector('input');
  const clearBtn = wrap.querySelector('.sm-combo-clear');
  const menu = wrap.querySelector('.sm-combo-menu');

  let options = []; // [{ value, label, sub? }]
  let filtered = [];
  let hiIdx = -1;
  let debounceTimer = null;

  const syncClear = () => {
    clearBtn.hidden = !input.value.trim();
  };

  const closeMenu = () => {
    menu.hidden = true;
    hiIdx = -1;
  };

  const renderMenu = (showAll = false) => {
    const q = showAll ? '' : normTxt(input.value);
    filtered = q
      ? options
          .filter(o => normTxt(o.label).includes(q) || (o.sub && normTxt(o.sub).includes(q)))
          .sort((a, b) => {
            const la = normTxt(a.label), lb = normTxt(b.label);
            const sa = la === q ? 0 : la.startsWith(q) ? 1 : 2;
            const sb = lb === q ? 0 : lb.startsWith(q) ? 1 : 2;
            return sa - sb;
          })
      : options;
    const shown = filtered.slice(0, 60);
    if (!shown.length) {
      menu.innerHTML = `<div class="sm-combo-empty">Nenhuma opção encontrada</div>`;
    } else {
      menu.innerHTML = shown.map((o, idx) => `
        <button type="button" class="sm-combo-opt ${idx === hiIdx ? 'is-hi' : ''}" data-idx="${idx}">
          <span>${esc(o.label)}</span>
          ${o.sub ? `<small>${esc(o.sub)}</small>` : ''}
        </button>`).join('') +
        (filtered.length > 60 ? `<div class="sm-combo-more">+${fmtInt(filtered.length - 60)} opções — continue digitando para refinar</div>` : '');
    }
    menu.hidden = false;
  };

  const pickOption = opt => {
    clearTimeout(debounceTimer);
    input.value = opt.label;
    syncClear();
    closeMenu();
    onApply(opt.value, opt.label, true);
  };

  menu.addEventListener('mousedown', ev => {
    const btn = ev.target.closest('.sm-combo-opt');
    if (!btn) return;
    ev.preventDefault(); // evita blur antes do clique
    const idx = Number(btn.dataset.idx);
    if (filtered[idx]) pickOption(filtered[idx]);
  });

  input.addEventListener('focus', () => {
    hiIdx = -1;
    renderMenu(true);
  });

  input.addEventListener('input', () => {
    syncClear();
    hiIdx = -1;
    renderMenu();
    clearTimeout(debounceTimer);
    const typed = input.value.trim();
    debounceTimer = setTimeout(() => {
      const exact = options.find(o => normTxt(o.label) === normTxt(typed));
      if (exact) onApply(exact.value, exact.label, false);
      else onApply(typed, typed, false);
    }, 260);
  });

  input.addEventListener('keydown', ev => {
    const maxIdx = Math.min(filtered.length, 60) - 1;
    if (ev.key === 'ArrowDown') {
      ev.preventDefault();
      if (menu.hidden) renderMenu();
      hiIdx = Math.min(maxIdx, hiIdx + 1);
      renderMenu();
      menu.querySelector('.sm-combo-opt.is-hi')?.scrollIntoView({ block: 'nearest' });
    } else if (ev.key === 'ArrowUp') {
      ev.preventDefault();
      hiIdx = Math.max(0, hiIdx - 1);
      renderMenu();
      menu.querySelector('.sm-combo-opt.is-hi')?.scrollIntoView({ block: 'nearest' });
    } else if (ev.key === 'Enter') {
      ev.preventDefault();
      if (!menu.hidden && hiIdx >= 0 && filtered[hiIdx]) {
        pickOption(filtered[hiIdx]);
      } else {
        clearTimeout(debounceTimer);
        const typed = input.value.trim();
        const exact = options.find(o => normTxt(o.label) === normTxt(typed));
        closeMenu();
        if (exact) onApply(exact.value, exact.label, true);
        else onApply(typed, typed, true);
      }
    } else if (ev.key === 'Escape') {
      closeMenu();
    }
  });

  input.addEventListener('blur', () => {
    setTimeout(closeMenu, 140);
  });

  clearBtn.addEventListener('click', () => {
    clearTimeout(debounceTimer);
    input.value = '';
    syncClear();
    closeMenu();
    onApply('', '', true);
    input.focus();
  });

  return {
    setOptions(list) {
      options = (list || []).map(x =>
        typeof x === 'string' ? { value: x, label: x } : x
      );
      if (document.activeElement === input && !menu.hidden) {
        renderMenu();
      }
    },
    setValue(text) {
      input.value = text || '';
      syncClear();
    },
  };
}

function renderCharts(bodyEl, data) {
  disposeCharts();
  if (typeof window.echarts === 'undefined') return;
  const P = getPalette();
  const rg = data.resumo_global || {};
  const cat = data.categoria || {};
  const top = data.top_grafico || [];
  const corCat = cat.cor || P.orange;

  // 1. Top 12 da Categoria (Nominal × Proporcional %)
  const elTop = bodyEl.querySelector('#ch-gols-top');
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

  // 2. Origem Global
  const elSit = bodyEl.querySelector('#ch-gols-situacao');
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

  // 3. Timing 15 em 15 min
  const elMin = bodyEl.querySelector('#ch-gols-minutos');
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

  // 4. Parte do Corpo & Região no Gol
  const elCorpo = bodyEl.querySelector('#ch-gols-corpo-regiao');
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
  bodyEl.querySelectorAll('[data-cr-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      bodyEl.querySelectorAll('[data-cr-tab]').forEach(b => b.classList.remove('active'));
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

function thSort(colKey, label, ativoKey, ordemAtiva, extraStyle = '') {
  const isS = ativoKey === colKey;
  const arrow = !isS ? '⇅' : (ordemAtiva === 'desc' ? '▼' : '▲');
  return `<th class="sm-th-sort ${isS ? 'is-sorted' : ''}" data-gsort="${esc(colKey)}" ${extraStyle ? `style="${extraStyle}"` : ''} title="Clique para ordenar por ${esc(label)} (maior ↔ menor)">${esc(label)}<span class="sm-sort-arrow">${arrow}</span></th>`;
}

function montarShell(data) {
  shellMontado = true;
  const cats = data.catalogo_categorias || [];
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

    <!-- BARRA PERSISTENTE DE CATEGORIAS, MODO E FILTROS PESQUISÁVEIS -->
    <section class="sm-card" style="margin-bottom:16px;" id="gols-controls-card">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px;">
        <div>
          <strong style="font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--df-muted);">Escolha a Dimensão da Análise</strong>
          <div id="g-cat-desc" style="font-size:12px;color:var(--df-secondary);margin-top:2px;"></div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
          <span class="df-muted" style="font-size:11.5px;font-weight:750;">Ranquear por:</span>
          <button type="button" class="df-pill" data-modo="proporcional">Proporcional (% dos gols)</button>
          <button type="button" class="df-pill" data-modo="nominal">Nominal (Total de gols)</button>
        </div>
      </div>

      <div class="sm-chart-tabs" style="margin-bottom:14px;" id="g-cat-tabs">
        ${cats.map(c => `<button type="button" class="df-pill" data-cat="${esc(c.chave)}">${esc(c.label)}</button>`).join('')}
      </div>

      <div class="sm-gols-filters-grid">
        <div class="sm-field" id="cf-temporada"></div>
        <div class="sm-field" id="cf-pais"></div>
        <div class="sm-field" id="cf-campeonato"></div>
        <div class="sm-field" id="cf-clube"></div>
        <div class="sm-field" id="cf-posicao"></div>
        <div class="sm-field" id="cf-jogador"></div>
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:10px;">
        <span class="df-muted" style="font-size:11.5px;">Dica: digite em qualquer filtro acima para buscar opções em tempo real, ou clique em qualquer cabeçalho da tabela para ordenar.</span>
        <button type="button" class="df-secondary-btn" id="g-limpar" style="min-height:32px;padding:0 12px;font-size:11.5px;display:none;">Limpar todos os filtros</button>
      </div>
    </section>

    <!-- ÁREA DINÂMICA DE KPIs, DESTAQUES, GRÁFICOS E TABELA -->
    <div id="gols-body-slot"></div>
  `;

  // Monta os 6 comboboxes pesquisáveis
  combos.temporada = createSearchCombo(root.querySelector('#cf-temporada'), {
    id: 'g-f-temp',
    label: 'Temporada',
    placeholder: 'Digite a temporada (ex: 2026)…',
    initialValue: state.temporada,
    onApply: val => {
      if (state.temporada === val) return;
      state.temporada = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.pais = createSearchCombo(root.querySelector('#cf-pais'), {
    id: 'g-f-pais',
    label: 'País',
    placeholder: 'Digite o país (ex: Brasil, Espanha)…',
    initialValue: state.pais,
    onApply: val => {
      if (state.pais === val) return;
      state.pais = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.campeonato = createSearchCombo(root.querySelector('#cf-campeonato'), {
    id: 'g-f-liga',
    label: 'Campeonato',
    placeholder: 'Digite a liga (ex: Brasileiro, Premier)…',
    initialValue: state.campeonato_label,
    onApply: (val, lbl) => {
      const novoId = /^\d+$/.test(String(val)) ? String(val) : '';
      if (state.campeonato_id === novoId && (!val || novoId)) return;
      state.campeonato_id = novoId;
      state.campeonato_label = novoId ? lbl : '';
      state.pagina = 1;
      carregar();
    },
  });

  combos.clube = createSearchCombo(root.querySelector('#cf-clube'), {
    id: 'g-f-clube',
    label: 'Clube',
    placeholder: 'Digite o clube (ex: Flamengo, Atlético)…',
    initialValue: state.clube,
    onApply: val => {
      if (state.clube === val) return;
      state.clube = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.posicao = createSearchCombo(root.querySelector('#cf-posicao'), {
    id: 'g-f-pos',
    label: 'Posição',
    placeholder: 'Digite a posição (Atacante, Defensor)…',
    initialValue: state.posicao,
    onApply: val => {
      if (state.posicao === val) return;
      state.posicao = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.jogador = createSearchCombo(root.querySelector('#cf-jogador'), {
    id: 'g-f-jog',
    label: 'Jogador',
    placeholder: 'Digite o nome do jogador…',
    initialValue: state.jogador,
    onApply: val => {
      if (state.jogador === val) return;
      state.jogador = val;
      state.pagina = 1;
      carregar();
    },
  });

  // Eventos persistentes dos botões de categoria, modo e limpar
  root.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => {
    state.categoria = b.dataset.cat;
    if (state.categoria === 'total_gols') state.modo = 'nominal';
    state.ordenar = ''; // volta à ordenação principal da nova categoria
    state.ordem = 'desc';
    state.pagina = 1;
    carregar();
  }));

  root.querySelectorAll('[data-modo]').forEach(b => b.addEventListener('click', () => {
    if (b.disabled) return;
    state.modo = b.dataset.modo;
    state.ordenar = state.modo === 'nominal' ? 'valor_nominal' : 'valor_proporcional';
    state.ordem = 'desc';
    state.pagina = 1;
    carregar();
  }));

  root.querySelector('#g-limpar').addEventListener('click', () => {
    state.temporada = '';
    state.pais = '';
    state.campeonato_id = '';
    state.campeonato_label = '';
    state.clube = '';
    state.posicao = '';
    state.jogador = '';
    state.ordenar = '';
    state.ordem = 'desc';
    state.pagina = 1;
    Object.values(combos).forEach(cb => cb.setValue(''));
    carregar();
  });
}

function syncControls(data) {
  const cat = data.categoria || {};
  const filtros = data.filtros || {};
  const ehProp = data.modo === 'proporcional';

  const descEl = root.querySelector('#g-cat-desc');
  if (descEl) descEl.textContent = cat.desc || '';

  root.querySelectorAll('[data-cat]').forEach(b => {
    b.classList.toggle('active', b.dataset.cat === state.categoria);
  });
  root.querySelectorAll('[data-modo]').forEach(b => {
    const isP = b.dataset.modo === 'proporcional';
    b.classList.toggle('active', isP ? ehProp : !ehProp);
    if (isP) b.disabled = state.categoria === 'total_gols';
  });

  const temFiltro = Boolean(state.temporada || state.pais || state.campeonato_id || state.clube || state.posicao || state.jogador);
  const btnLimpar = root.querySelector('#g-limpar');
  if (btnLimpar) btnLimpar.style.display = temFiltro ? 'inline-flex' : 'none';

  // Atualiza listas dinâmicas dos comboboxes pesquisáveis
  combos.temporada.setOptions(filtros.temporadas || []);
  combos.pais.setOptions(filtros.paises || []);
  combos.campeonato.setOptions(
    (filtros.ligas || []).map(l => ({
      value: String(l.id_campeonato),
      label: l.campeonato,
      sub: l.pais || '',
    }))
  );
  combos.clube.setOptions(filtros.clubes || []);
  combos.posicao.setOptions(filtros.posicoes || []);
  combos.jogador.setOptions(filtros.jogadores || []);
}

function renderBody(data) {
  ultimoPayload = data;
  const bodyEl = root.querySelector('#gols-body-slot');
  if (!bodyEl) return;

  const rg = data.resumo_global || {};
  const cat = data.categoria || {};
  const itens = data.itens || [];
  const corCat = cat.cor || '#ff762e';
  const ehProp = data.modo === 'proporcional';
  const minG = data.min_gols || 5;
  const sortAtivo = data.ordenar || (ehProp ? 'valor_proporcional' : 'valor_nominal');
  const ordemAtiva = data.ordem || 'desc';

  const colKey = (kNom, kPct) => (ehProp ? kPct : kNom);

  bodyEl.innerHTML = `
    <!-- KPIs GLOBAIS DOS GOLS -->
    <section class="sm-player-summary-grid">
      <div class="sm-summary-card" style="--card-accent:rgba(74,215,160,.22)">
        <span class="sm-sum-label">Gols Analisados</span>
        <strong class="sm-sum-val" style="color:var(--df-win)">${fmtInt(rg.total_gols)}</strong>
        <span class="sm-sum-sub">${fmtInt(data.total)} atleta(s) no filtro (≥ ${minG} gols) · xG méd. ${rg.xg_medio_gol != null ? fmtNum(rg.xg_medio_gol, 2) : '—'}</span>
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

    <!-- TABELA RANKING COMPLETA COM CABEÇALHOS ORDENÁVEIS -->
    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <h2>Ranking Completo — ${esc(cat.label)} (${ehProp ? 'Proporcional %' : 'Nominal'})</h2>
          <small>${fmtInt(data.total)} atleta(s) com no mínimo ${minG} gols · Página ${data.pagina} de ${data.total_paginas} · Clique em qualquer coluna para ordenar</small>
        </div>
        <span class="sm-tier-pill" style="color:${corCat}">Corte: ≥ ${minG} gols</span>
      </div>

      <div class="table-wrap">
        <table class="data-table sm-table-compact">
          <thead>
            <tr>
              <th>#</th>
              ${thSort('nome_jogador', 'Atleta', sortAtivo, ordemAtiva)}
              ${thSort('clube', 'Clube', sortAtivo, ordemAtiva)}
              ${thSort('posicao', 'Pos.', sortAtivo, ordemAtiva)}
              ${thSort('gols_total', 'Gols Totais', sortAtivo, ordemAtiva)}
              ${thSort('valor_nominal', `${cat.label} (Qtd)`, sortAtivo, ordemAtiva, `color:${corCat}`)}
              ${thSort('valor_proporcional', `${cat.label} (% Prop.)`, sortAtivo, ordemAtiva, `color:${corCat}`)}
              ${thSort(colKey('gols_penalti', 'pct_penalti'), 'Pênalti', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_assistencia', 'pct_assistencia'), 'Assistidos', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_cabeca', 'pct_cabeca'), 'Cabeça', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_bola_parada', 'pct_bola_parada'), 'Bola Parada', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_contra_ataque', 'pct_contra_ataque'), 'Contra-at.', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_fora_area', 'pct_fora_area'), 'Fora Área', sortAtivo, ordemAtiva)}
              ${thSort(colKey('gols_finais', 'pct_finais'), "76–90+'", sortAtivo, ordemAtiva)}
              ${thSort('xg_medio_gol', 'xG / Gol', sortAtivo, ordemAtiva)}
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
                      <small>${esc(r.campeonato || '')}${r.pais ? ` · ${esc(r.pais)}` : ''}</small>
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

  // Eventos nos cards de destaque, cabeçalhos ordenáveis e paginação
  bodyEl.querySelectorAll('[data-pick-cat]').forEach(card => card.addEventListener('click', ev => {
    if (ev.target.closest('a')) return;
    state.categoria = card.dataset.pickCat;
    state.ordenar = '';
    state.ordem = 'desc';
    state.pagina = 1;
    carregar();
  }));

  bodyEl.querySelectorAll('[data-gsort]').forEach(th => th.addEventListener('click', () => {
    const col = th.dataset.gsort;
    const isText = col === 'nome_jogador' || col === 'clube' || col === 'posicao';
    if (sortAtivo === col) {
      state.ordem = ordemAtiva === 'desc' ? 'asc' : 'desc';
    } else {
      state.ordenar = col;
      state.ordem = isText ? 'asc' : 'desc';
    }
    state.pagina = 1;
    carregar();
  }));

  bodyEl.querySelector('#g-prev')?.addEventListener('click', () => { if (state.pagina > 1) { state.pagina--; carregar(); } });
  bodyEl.querySelector('#g-next')?.addEventListener('click', () => { if (state.pagina < data.total_paginas) { state.pagina++; carregar(); } });

  const mount = () => renderCharts(bodyEl, data);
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
  const bodyEl = root.querySelector('#gols-body-slot');
  if (ultimoPayload && bodyEl) renderCharts(bodyEl, ultimoPayload);
});

async function carregar() {
  const mySeq = ++reqSeq;
  try {
    const qs = new URLSearchParams();
    qs.set('categoria', state.categoria);
    qs.set('modo', state.modo);
    if (state.ordenar) qs.set('ordenar', state.ordenar);
    qs.set('ordem', state.ordem);
    qs.set('pagina', String(state.pagina));
    if (state.temporada) qs.set('temporada', state.temporada);
    if (state.campeonato_id) qs.set('campeonato_id', state.campeonato_id);
    if (state.pais) qs.set('pais', state.pais);
    if (state.clube) qs.set('clube', state.clube);
    if (state.posicao) qs.set('posicao', state.posicao);
    if (state.jogador) qs.set('jogador', state.jogador);

    const res = await fetch(`/api/gols?${qs.toString()}`);
    if (!res.ok) throw new Error(`Erro HTTP ${res.status}`);
    const data = await res.json();
    if (mySeq !== reqSeq) return; // descarta resposta obsoleta durante digitação rápida

    if (!shellMontado) montarShell(data);
    syncControls(data);
    renderBody(data);
  } catch (err) {
    if (mySeq !== reqSeq) return;
    const slot = root.querySelector('#gols-body-slot') || root;
    slot.innerHTML = `<div class="df-error"><h3>Erro ao carregar análise de gols</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
