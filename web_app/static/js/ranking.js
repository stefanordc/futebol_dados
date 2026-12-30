/* Futebol em Dados — Nova Página "Rankings" (Clubes, Jogadores e Técnicos · 50 linhas/página)
 * Abas + Sub-abas, Temporada (padrão) ou Ano (ano atual padrão + soma de todos),
 * cabeçalhos 100% ordenáveis (maior↔menor), filtros pesquisáveis em tempo real e popover "+N" clubes.
 */
import {
  esc, fmtNum, fmtInt,
  avatarJogador, escudoClube, bandeiraPais
} from './ui.js?v=fd-v7';

const root = document.getElementById('conteudo');
const qsInit = new URLSearchParams(location.search);

const SUBABAS = {
  clubes: [
    ['desempenho', 'Desempenho'],
    ['jogadores', 'Jogadores'],
    ['gols', 'Gols'],
  ],
  jogadores: [
    ['artilharia', 'Artilharia'],
    ['assistencias', 'Assistências'],
  ],
  tecnicos: [
    ['desempenho', 'Desempenho'],
    ['gols', 'Gols'],
  ],
};

const state = {
  aba: ['clubes', 'jogadores', 'tecnicos'].includes(qsInit.get('aba')) ? qsInit.get('aba') : 'clubes',
  subaba: qsInit.get('subaba') || 'desempenho',
  modo_tempo: qsInit.get('modo_tempo') === 'ano' ? 'ano' : 'temporada',
  periodo: qsInit.get('periodo') || '',
  pais: qsInit.get('pais') || '',
  campeonato_id: qsInit.get('campeonato_id') || '',
  campeonato_label: '',
  clube: qsInit.get('clube') || '',
  posicao: qsInit.get('posicao') || '',
  busca: qsInit.get('busca') || '',
  min_jogos: qsInit.get('min_jogos') || '1',
  ordenar: qsInit.get('ordenar') || '',
  ordem: qsInit.get('ordem') || 'desc',
  pagina: Number(qsInit.get('pagina') || 1) || 1,
};

let shellMontado = false;
let reqSeq = 0;
let ultimoPayload = null;
const combos = {};

function normTxt(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function fmtSignedInt(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Math.round(Number(v));
  return `${n > 0 ? '+' : ''}${n.toLocaleString('pt-BR')}`;
}

/* ---------- Combobox Pesquisável (filtra opções conforme digita) ---------- */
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

  let options = [];
  let filtered = [];
  let hiIdx = -1;
  let debounceTimer = null;

  const syncClear = () => { clearBtn.hidden = !input.value.trim(); };
  const closeMenu = () => { menu.hidden = true; hiIdx = -1; };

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
        (filtered.length > 60 ? `<div class="sm-combo-more">+${fmtInt(filtered.length - 60)} opções — continue digitando</div>` : '');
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
    ev.preventDefault();
    const idx = Number(btn.dataset.idx);
    if (filtered[idx]) pickOption(filtered[idx]);
  });

  input.addEventListener('focus', () => { hiIdx = -1; renderMenu(true); });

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

  input.addEventListener('blur', () => { setTimeout(closeMenu, 140); });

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
      options = (list || []).map(x => (typeof x === 'string' ? { value: x, label: x } : x));
      if (document.activeElement === input && !menu.hidden) renderMenu();
    },
    setValue(text) {
      input.value = text || '';
      syncClear();
    },
    setLabel(newLabel, newPlaceholder) {
      const lblEl = slotEl.querySelector('label');
      if (lblEl) lblEl.textContent = newLabel;
      if (newPlaceholder) input.placeholder = newPlaceholder;
    },
  };
}

function thSort(colKey, label, ativoKey, ordemAtiva, title = '') {
  const isS = ativoKey === colKey;
  const arrow = !isS ? '⇅' : (ordemAtiva === 'desc' ? '▼' : '▲');
  return `<th class="sm-th-sort ${isS ? 'is-sorted' : ''}" data-rsort="${esc(colKey)}" title="${esc(title || `Clique para ordenar por ${label}`)}">${esc(label)}<span class="sm-sort-arrow">${arrow}</span></th>`;
}

function renderClubeCellComMais(r, idx) {
  const main = r.id_clube
    ? `<a class="sm-cell-club" href="/clube/${r.id_clube}">${escudoClube(r.url_escudo, r.clube, 'xs')} <span>${esc(r.clube || '—')}</span></a>`
    : `<span>${esc(r.clube || '—')}</span>`;
  const more = r.qtd_outros_clubes > 0
    ? ` <span class="sm-clubes-more" data-outros-idx="${idx}" tabindex="0">+${r.qtd_outros_clubes}</span>`
    : '';
  return `<span style="display:inline-flex;align-items:center;gap:5px;white-space:nowrap;">${main}${more}</span>`;
}

function renderPaginacao(data) {
  const pag = data.pagina || 1;
  const totalPag = data.total_paginas || 1;
  const total = data.total || 0;
  const porPag = data.por_pagina || 50;
  const ini = total ? (pag - 1) * porPag + 1 : 0;
  const fim = Math.min(total, pag * porPag);

  const botoes = [];
  const addBtn = (p, label = String(p), active = false, disabled = false) => {
    botoes.push(`<button type="button" class="df-pill ${active ? 'active' : ''}" data-pag="${p}" ${disabled ? 'disabled' : ''}>${label}</button>`);
  };

  addBtn(Math.max(1, pag - 1), '← Anterior', false, pag <= 1);
  const start = Math.max(1, pag - 2);
  const end = Math.min(totalPag, pag + 2);
  if (start > 1) {
    addBtn(1, '1', pag === 1);
    if (start > 2) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
  }
  for (let p = start; p <= end; p++) addBtn(p, String(p), p === pag);
  if (end < totalPag) {
    if (end < totalPag - 1) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
    addBtn(totalPag, String(totalPag), pag === totalPag);
  }
  addBtn(Math.min(totalPag, pag + 1), 'Próxima →', false, pag >= totalPag);

  return `
    <div class="sm-pagination">
      <div class="df-muted" style="font-size:12px;">
        Mostrando <strong>${fmtInt(ini)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> registro(s) · Página <strong>${pag}</strong> de ${fmtInt(totalPag)} (${porPag} por página)
      </div>
      <div class="sm-pagination-btns">${botoes.join('')}</div>
    </div>`;
}

function montarShell() {
  shellMontado = true;
  root.innerHTML = `
    <section class="df-intro" style="margin-bottom:14px;">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> CENTRAL DE RANKINGS · 50 LINHAS POR PÁGINA</div>
        <h1 style="margin:4px 0 4px;font-size:clamp(22px,2.4vw,30px);">Rankings</h1>
        <p style="margin:0;">Classificações completas de <strong>Clubes</strong>, <strong>Jogadores</strong> e <strong>Técnicos</strong> por temporada ou ano calendário — clique em qualquer cabeçalho para ordenar.</p>
      </div>
      <div class="df-intro-tag" id="rkg-total-badge">— registro(s)</div>
    </section>

    <!-- ABAS PRINCIPAIS + MODO TEMPORADA/ANO + SUB-ABAS -->
    <section class="sm-card" style="margin-bottom:16px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-bottom:12px;border-bottom:1px solid var(--df-border-soft);margin-bottom:12px;">
        <div style="display:flex;gap:8px;flex-wrap:wrap;" id="rkg-main-tabs">
          <button type="button" class="df-pill sm-rkg-tab" data-aba="clubes">Clubes</button>
          <button type="button" class="df-pill sm-rkg-tab" data-aba="jogadores">Jogadores</button>
          <button type="button" class="df-pill sm-rkg-tab" data-aba="tecnicos">Técnicos</button>
        </div>

        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
          <span class="df-muted" style="font-size:11.5px;font-weight:750;">Recorte temporal:</span>
          <button type="button" class="df-pill" data-modo-tempo="temporada">Por Temporada</button>
          <button type="button" class="df-pill" data-modo-tempo="ano">Por Ano</button>
        </div>
      </div>

      <!-- SUB-ABAS -->
      <div class="sm-chart-tabs" id="rkg-sub-tabs" style="margin-bottom:14px;"></div>

      <!-- FILTROS PESQUISÁVEIS -->
      <div class="sm-rkg-filters-grid">
        <div class="sm-field" id="rf-periodo"></div>
        <div class="sm-field" id="rf-pais"></div>
        <div class="sm-field" id="rf-campeonato"></div>
        <div class="sm-field" id="rf-clube"></div>
        <div class="sm-field" id="rf-posicao"></div>
        <div class="sm-field" id="rf-busca"></div>
        <div class="sm-field" id="rf-minjogos">
          <label for="r-f-minj">Mín. Jogos</label>
          <input id="r-f-minj" type="number" min="0" max="5000" value="${esc(state.min_jogos)}" placeholder="1">
        </div>
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:10px;">
        <span class="df-muted" id="rkg-recorte-info" style="font-size:11.5px;"></span>
        <button type="button" class="df-secondary-btn" id="rkg-limpar" style="min-height:32px;padding:0 12px;font-size:11.5px;">Limpar filtros</button>
      </div>
    </section>

    <!-- TABELA DE RANKING -->
    <section class="sm-card" id="rkg-table-slot">
      <div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Carregando ranking…</div>
    </section>
  `;

  combos.periodo = createSearchCombo(root.querySelector('#rf-periodo'), {
    id: 'r-f-periodo',
    label: 'Temporada',
    placeholder: 'Digite a temporada ou "Todos"…',
    initialValue: state.periodo,
    onApply: val => {
      const v = val || 'todos';
      if (state.periodo === v) return;
      state.periodo = v;
      state.pagina = 1;
      carregar();
    },
  });

  combos.pais = createSearchCombo(root.querySelector('#rf-pais'), {
    id: 'r-f-pais',
    label: 'País',
    placeholder: 'Digite o país (ex: Brasil)…',
    initialValue: state.pais,
    onApply: val => {
      if (state.pais === val) return;
      state.pais = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.campeonato = createSearchCombo(root.querySelector('#rf-campeonato'), {
    id: 'r-f-liga',
    label: 'Campeonato',
    placeholder: 'Digite o campeonato…',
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

  combos.clube = createSearchCombo(root.querySelector('#rf-clube'), {
    id: 'r-f-clube',
    label: 'Clube',
    placeholder: 'Digite o clube…',
    initialValue: state.clube,
    onApply: val => {
      if (state.clube === val) return;
      state.clube = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.posicao = createSearchCombo(root.querySelector('#rf-posicao'), {
    id: 'r-f-pos',
    label: 'Posição',
    placeholder: 'Atacante, Defensor…',
    initialValue: state.posicao,
    onApply: val => {
      if (state.posicao === val) return;
      state.posicao = val;
      state.pagina = 1;
      carregar();
    },
  });

  combos.busca = createSearchCombo(root.querySelector('#rf-busca'), {
    id: 'r-f-busca',
    label: 'Jogador',
    placeholder: 'Digite o nome…',
    initialValue: state.busca,
    onApply: val => {
      if (state.busca === val) return;
      state.busca = val;
      state.pagina = 1;
      carregar();
    },
  });

  // Min jogos com debounce
  let minTimer = null;
  const inpMin = root.querySelector('#r-f-minj');
  inpMin.addEventListener('input', () => {
    clearTimeout(minTimer);
    minTimer = setTimeout(() => {
      const v = String(Math.max(0, parseInt(inpMin.value || '0', 10) || 0));
      if (state.min_jogos === v) return;
      state.min_jogos = v;
      state.pagina = 1;
      carregar();
    }, 300);
  });

  // Abas principais
  root.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
    const nova = b.dataset.aba;
    if (state.aba === nova) return;
    state.aba = nova;
    state.subaba = SUBABAS[nova][0][0];
    state.ordenar = '';
    state.ordem = 'desc';
    state.posicao = '';
    state.busca = '';
    state.pagina = 1;
    combos.posicao.setValue('');
    combos.busca.setValue('');
    carregar();
  }));

  // Modo Temporada vs Ano
  root.querySelectorAll('[data-modo-tempo]').forEach(b => b.addEventListener('click', () => {
    const novo = b.dataset.modoTempo;
    if (state.modo_tempo === novo) return;
    state.modo_tempo = novo;
    state.periodo = ''; // deixa o backend iniciar na temporada atual / ano atual padrão!
    state.pagina = 1;
    carregar();
  }));

  // Limpar filtros (mantendo aba/subaba e recorte padrão)
  root.querySelector('#rkg-limpar').addEventListener('click', () => {
    state.periodo = '';
    state.pais = '';
    state.campeonato_id = '';
    state.campeonato_label = '';
    state.clube = '';
    state.posicao = '';
    state.busca = '';
    state.min_jogos = '1';
    state.ordenar = '';
    state.ordem = 'desc';
    state.pagina = 1;
    root.querySelector('#r-f-minj').value = '1';
    ['pais', 'campeonato', 'clube', 'posicao', 'busca'].forEach(k => combos[k].setValue(''));
    carregar();
  });
}

function syncControls(data) {
  const f = data.filtros || {};
  state.aba = data.aba;
  state.subaba = data.subaba;
  state.modo_tempo = data.modo_tempo;
  state.periodo = data.periodo;

  root.querySelectorAll('[data-aba]').forEach(b => b.classList.toggle('active', b.dataset.aba === state.aba));
  root.querySelectorAll('[data-modo-tempo]').forEach(b => b.classList.toggle('active', b.dataset.modoTempo === state.modo_tempo));

  // Sub-abas da aba ativa
  const subMount = root.querySelector('#rkg-sub-tabs');
  const subs = SUBABAS[state.aba] || [];
  subMount.innerHTML = subs.map(([k, lbl]) =>
    `<button type="button" class="df-pill ${state.subaba === k ? 'active' : ''}" data-subaba="${esc(k)}">${esc(lbl)}</button>`
  ).join('');
  subMount.querySelectorAll('[data-subaba]').forEach(b => b.addEventListener('click', () => {
    if (state.subaba === b.dataset.subaba) return;
    state.subaba = b.dataset.subaba;
    state.ordenar = '';
    state.ordem = 'desc';
    state.pagina = 1;
    carregar();
  }));

  // Visibilidade contextual dos filtros por aba
  const posBox = root.querySelector('#rf-posicao');
  const buscaBox = root.querySelector('#rf-busca');
  const campBox = root.querySelector('#rf-campeonato');
  posBox.style.display = state.aba === 'jogadores' ? '' : 'none';
  buscaBox.style.display = state.aba === 'clubes' ? 'none' : '';
  campBox.style.display = '';

  if (state.aba === 'jogadores') {
    combos.busca.setLabel('Jogador', 'Digite o nome do jogador…');
  } else if (state.aba === 'tecnicos') {
    combos.busca.setLabel('Técnico', 'Digite o nome do técnico…');
  }

  // Período (Temporada ou Ano)
  if (state.modo_tempo === 'ano') {
    combos.periodo.setLabel('Ano', 'Digite o ano (ex: 2026) ou Todos…');
    const opts = [
      { value: 'todos', label: 'Todos os anos (Soma geral)', sub: 'Histórico completo' },
      ...(f.anos || []).map(a => ({ value: String(a), label: String(a), sub: a === f.ano_padrao ? 'Ano atual' : '' })),
    ];
    combos.periodo.setOptions(opts);
    const lblAtivo = state.periodo === 'todos' ? 'Todos os anos (Soma geral)' : state.periodo;
    if (document.activeElement?.id !== 'r-f-periodo') combos.periodo.setValue(lblAtivo);
  } else {
    combos.periodo.setLabel('Temporada', 'Digite a temporada ou Todas…');
    const opts = [
      { value: 'todos', label: 'Todas as temporadas (Soma geral)', sub: 'Histórico completo' },
      ...(f.temporadas || []).map(tp => ({ value: tp, label: tp, sub: tp === f.temporada_padrao ? 'Padrão' : '' })),
    ];
    combos.periodo.setOptions(opts);
    const lblAtivo = state.periodo === 'todos' ? 'Todas as temporadas (Soma geral)' : state.periodo;
    if (document.activeElement?.id !== 'r-f-periodo') combos.periodo.setValue(lblAtivo);
  }

  combos.pais.setOptions(f.paises || []);
  combos.campeonato.setOptions(
    (f.ligas || []).map(l => ({ value: String(l.id_campeonato), label: l.campeonato, sub: l.pais || '' }))
  );
  combos.clube.setOptions(f.clubes || []);
  combos.posicao.setOptions(f.posicoes || []);
  combos.busca.setOptions(f.nomes || []);

  const badge = root.querySelector('#rkg-total-badge');
  if (badge) badge.textContent = `${fmtInt(data.total)} registro(s)`;

  const recInfo = root.querySelector('#rkg-recorte-info');
  if (recInfo) {
    const perDesc = state.periodo === 'todos'
      ? (state.modo_tempo === 'ano' ? 'Soma de todos os anos' : 'Soma de todas as temporadas')
      : (state.modo_tempo === 'ano' ? `Ano ${state.periodo} (todos os jogos do ano)` : `Temporada ${state.periodo}`);
    recInfo.innerHTML = `Recorte ativo: <strong style="color:var(--df-text)">${esc(perDesc)}</strong> · Mín. <strong>${fmtInt(state.min_jogos || 0)}</strong> jogo(s) · Clique no cabeçalho de qualquer coluna para ordenar`;
  }
}

function renderTabela(data) {
  ultimoPayload = data;
  const slot = root.querySelector('#rkg-table-slot');
  const itens = data.itens || [];
  const sk = data.ordenar;
  const so = data.ordem;
  const aba = data.aba;
  const sub = data.subaba;

  let thead = '';
  let tbody = '';
  let colCount = 10;

  if (aba === 'clubes') {
    const baseHead = `
      <th>#</th>
      ${thSort('clube', 'Clube', sk, so)}
      ${thSort('pais', 'País', sk, so)}
      ${thSort('jogos', 'Jogos', sk, so)}
    `;
    const baseCols = r => `
      <td><span class="sm-rank-num">${r.rank}</span></td>
      <td><a class="sm-cell-club" href="/clube/${r.id_clube}">${escudoClube(r.url_escudo, r.clube, 'xs')} <strong>${esc(r.clube)}</strong></a></td>
      <td><span style="display:inline-flex;align-items:center;gap:6px;">${r.pais ? bandeiraPais(r.pais, 'xs') : ''}<span>${esc(r.pais || '—')}</span></span></td>
      <td><strong>${fmtInt(r.jogos)}</strong></td>
    `;

    if (sub === 'desempenho') {
      colCount = 17;
      thead = `<tr>
        ${baseHead}
        ${thSort('pontos', 'Pontos', sk, so)}
        ${thSort('ppg', 'Méd. Pts/J', sk, so)}
        ${thSort('vitorias', 'Vitórias', sk, so)}
        ${thSort('pct_vitorias', '% Vit.', sk, so)}
        ${thSort('empates', 'Empates', sk, so)}
        ${thSort('pct_empates', '% Emp.', sk, so)}
        ${thSort('derrotas', 'Derrotas', sk, so)}
        ${thSort('pct_derrotas', '% Der.', sk, so)}
        ${thSort('gols_pro', 'Gols Pró', sk, so)}
        ${thSort('gols_pro_jogo', 'Méd. GP', sk, so)}
        ${thSort('gols_contra', 'Gols Sofr.', sk, so)}
        ${thSort('gols_contra_jogo', 'Méd. GS', sk, so)}
        ${thSort('saldo_gols', 'Saldo', sk, so)}
      </tr>`;
      tbody = itens.map(r => `<tr>
        ${baseCols(r)}
        <td><strong style="color:var(--df-orange)">${fmtInt(r.pontos)}</strong></td>
        <td><strong>${r.ppg != null ? fmtNum(r.ppg, 2) : '—'}</strong></td>
        <td style="color:var(--df-win);font-weight:700;">${fmtInt(r.vitorias)}</td>
        <td>${r.pct_vitorias != null ? `${fmtNum(r.pct_vitorias, 1)}%` : '—'}</td>
        <td class="df-muted">${fmtInt(r.empates)}</td>
        <td class="df-muted">${r.pct_empates != null ? `${fmtNum(r.pct_empates, 1)}%` : '—'}</td>
        <td style="color:var(--df-loss);">${fmtInt(r.derrotas)}</td>
        <td class="df-muted">${r.pct_derrotas != null ? `${fmtNum(r.pct_derrotas, 1)}%` : '—'}</td>
        <td><strong>${fmtInt(r.gols_pro)}</strong></td>
        <td>${r.gols_pro_jogo != null ? fmtNum(r.gols_pro_jogo, 2) : '—'}</td>
        <td class="df-muted">${fmtInt(r.gols_contra)}</td>
        <td class="df-muted">${r.gols_contra_jogo != null ? fmtNum(r.gols_contra_jogo, 2) : '—'}</td>
        <td style="color:${r.saldo_gols > 0 ? 'var(--df-win)' : r.saldo_gols < 0 ? 'var(--df-loss)' : 'var(--df-muted)'};font-weight:800;">${fmtSignedInt(r.saldo_gols)}</td>
      </tr>`).join('');
    } else if (sub === 'jogadores') {
      colCount = 13;
      thead = `<tr>
        ${baseHead}
        ${thSort('total_jogadores', 'Total Utiliz.', sk, so)}
        ${thSort('idade_media', 'Idade Méd.', sk, so)}
        ${thSort('jog_sub23', '< 23 anos', sk, so)}
        ${thSort('jog_sub25', '< 25 anos', sk, so)}
        ${thSort('jog_25_30', '25–30 anos', sk, so)}
        ${thSort('jog_mais25', '> 25 anos', sk, so)}
        ${thSort('jog_mais30', '> 30 anos', sk, so)}
        ${thSort('jog_mais32', '> 32 anos', sk, so)}
        ${thSort('jog_mais35', '> 35 anos', sk, so)}
      </tr>`;
      tbody = itens.map(r => `<tr>
        ${baseCols(r)}
        <td><strong style="color:var(--df-orange)">${fmtInt(r.total_jogadores)}</strong></td>
        <td><strong>${r.idade_media != null ? `${fmtNum(r.idade_media, 1)}a` : '—'}</strong></td>
        <td style="color:var(--df-win);font-weight:700;">${fmtInt(r.jog_sub23)}</td>
        <td style="color:var(--df-chart-2);font-weight:700;">${fmtInt(r.jog_sub25)}</td>
        <td>${fmtInt(r.jog_25_30)}</td>
        <td>${fmtInt(r.jog_mais25)}</td>
        <td>${fmtInt(r.jog_mais30)}</td>
        <td class="df-muted">${fmtInt(r.jog_mais32)}</td>
        <td class="df-muted">${fmtInt(r.jog_mais35)}</td>
      </tr>`).join('');
    } else { // clubes / gols
      colCount = 11;
      thead = `<tr>
        ${baseHead}
        ${thSort('jog_distintos_gol', 'Marcadores Dist.', sk, so)}
        ${thSort('media_gols_atacante', 'Méd. Gol/Atac.', sk, so)}
        ${thSort('clean_sheets', 'Clean Sheets', sk, so)}
        ${thSort('clean_goals', 'Clean Goals', sk, so)}
        ${thSort('jog_gol_sub25', 'Golead. < 25a', sk, so)}
        ${thSort('jog_gol_sub30', 'Golead. < 30a', sk, so)}
        ${thSort('jog_gol_mais30', 'Golead. > 30a', sk, so)}
      </tr>`;
      tbody = itens.map(r => `<tr>
        ${baseCols(r)}
        <td><strong style="color:var(--df-orange)">${fmtInt(r.jog_distintos_gol)}</strong></td>
        <td><strong>${r.media_gols_atacante != null ? fmtNum(r.media_gols_atacante, 2) : '—'}</strong></td>
        <td style="color:#38d9d9;font-weight:700;">${fmtInt(r.clean_sheets)} <small class="df-muted">(${r.clean_sheets_pct != null ? `${fmtNum(r.clean_sheets_pct, 0)}%` : '—'})</small></td>
        <td style="color:var(--df-loss);">${fmtInt(r.clean_goals)} <small class="df-muted">(${r.clean_goals_pct != null ? `${fmtNum(r.clean_goals_pct, 0)}%` : '—'})</small></td>
        <td style="color:var(--df-win);font-weight:700;">${fmtInt(r.jog_gol_sub25)}</td>
        <td>${fmtInt(r.jog_gol_sub30)}</td>
        <td>${fmtInt(r.jog_gol_mais30)}</td>
      </tr>`).join('');
    }
  } else if (aba === 'jogadores') {
    const baseHead = `
      <th>#</th>
      ${thSort('nome_jogador', 'Jogador', sk, so)}
      ${thSort('posicao', 'Posição', sk, so)}
      ${thSort('clube', 'Clube Atual', sk, so)}
      ${thSort('idade', 'Idade', sk, so)}
      ${thSort('jogos', 'Jogos', sk, so)}
    `;
    const baseCols = (r, idx) => `
      <td><span class="sm-rank-num">${r.rank}</span></td>
      <td>
        <a class="sm-cell-player" href="/jogador/${r.id_jogador}">
          ${avatarJogador(r.url_foto, r.nome_jogador, 'xs')}
          <div>
            <strong>${esc(r.nome_jogador)}</strong>
            ${r.nacionalidade ? `<small>${bandeiraPais(r.nacionalidade, 'xs')} ${esc(r.nacionalidade)}</small>` : ''}
          </div>
        </a>
      </td>
      <td>${esc(r.posicao || '—')}</td>
      <td>${renderClubeCellComMais(r, idx)}</td>
      <td>${r.idade != null ? `${r.idade}a` : '—'}</td>
      <td><strong>${fmtInt(r.jogos)}</strong></td>
    `;

    if (sub === 'artilharia') {
      colCount = 15;
      thead = `<tr>
        ${baseHead}
        ${thSort('gols', 'Gols', sk, so)}
        ${thSort('gols_jogo', 'Méd. Gols/J', sk, so)}
        ${thSort('gol_vitoria', 'Gol da Vitória', sk, so, 'Jogos em que o clube venceu por 1 gol de diferença e o gol decisivo foi dele')}
        ${thSort('gol_pontuacao', 'Gol da Pontuação', sk, so, 'Jogos em que o clube venceu ou empatou e ele marcou o último gol da partida')}
        ${thSort('doublete', 'Doublete (2)', sk, so)}
        ${thSort('hat_trick', 'Hat-trick (3)', sk, so)}
        ${thSort('poker_trick', 'Poker (4)', sk, so)}
        ${thSort('manita', 'Manita (5)', sk, so)}
        ${thSort('gols_6_mais', '6+', sk, so)}
      </tr>`;
      tbody = itens.map((r, idx) => `<tr>
        ${baseCols(r, idx)}
        <td><strong style="color:var(--df-orange);font-size:14px;">${fmtInt(r.gols)}</strong></td>
        <td><strong>${r.gols_jogo != null ? fmtNum(r.gols_jogo, 2) : '—'}</strong></td>
        <td style="color:var(--df-win);font-weight:800;">${fmtInt(r.gol_vitoria)}</td>
        <td style="color:var(--df-chart-2);font-weight:800;">${fmtInt(r.gol_pontuacao)}</td>
        <td>${fmtInt(r.doublete)}</td>
        <td>${fmtInt(r.hat_trick)}</td>
        <td>${fmtInt(r.poker_trick)}</td>
        <td>${fmtInt(r.manita)}</td>
        <td>${fmtInt(r.gols_6_mais)}</td>
      </tr>`).join('');
    } else { // jogadores / assistencias
      colCount = 15;
      thead = `<tr>
        ${baseHead}
        ${thSort('assistencias', 'Assistências', sk, so)}
        ${thSort('assistencias_jogo', 'Méd. Assist./J', sk, so)}
        ${thSort('passes_decisivos', 'Passes Decis.', sk, so)}
        ${thSort('passes_decisivos_jogo', 'Méd. P. Dec./J', sk, so)}
        ${thSort('assist_2', '2 Assist.', sk, so)}
        ${thSort('assist_3', '3 Assist.', sk, so)}
        ${thSort('assist_4', '4 Assist.', sk, so)}
        ${thSort('assist_5', '5 Assist.', sk, so)}
        ${thSort('assist_6_mais', '6+', sk, so)}
      </tr>`;
      tbody = itens.map((r, idx) => `<tr>
        ${baseCols(r, idx)}
        <td><strong style="color:var(--df-orange);font-size:14px;">${fmtInt(r.assistencias)}</strong></td>
        <td><strong>${r.assistencias_jogo != null ? fmtNum(r.assistencias_jogo, 2) : '—'}</strong></td>
        <td style="color:var(--df-chart-2);font-weight:700;">${fmtInt(r.passes_decisivos)}</td>
        <td>${r.passes_decisivos_jogo != null ? fmtNum(r.passes_decisivos_jogo, 2) : '—'}</td>
        <td>${fmtInt(r.assist_2)}</td>
        <td>${fmtInt(r.assist_3)}</td>
        <td>${fmtInt(r.assist_4)}</td>
        <td>${fmtInt(r.assist_5)}</td>
        <td>${fmtInt(r.assist_6_mais)}</td>
      </tr>`).join('');
    }
  } else { // tecnicos
    const baseHead = `
      <th>#</th>
      ${thSort('nome_tecnico', 'Técnico', sk, so)}
      ${thSort('pais', 'País', sk, so)}
      ${thSort('clube', 'Clube Atual', sk, so)}
      ${thSort('idade', 'Idade', sk, so)}
      ${thSort('jogos', 'Jogos', sk, so)}
    `;
    const baseCols = (r, idx) => `
      <td><span class="sm-rank-num">${r.rank}</span></td>
      <td>
        <a class="sm-cell-player" href="/tecnico/${r.id_tecnico}">
          ${avatarJogador(r.url_foto, r.nome_tecnico, 'xs')}
          <div><strong>${esc(r.nome_tecnico)}</strong></div>
        </a>
      </td>
      <td><span style="display:inline-flex;align-items:center;gap:6px;">${r.pais ? bandeiraPais(r.pais, 'xs') : ''}<span>${esc(r.pais || '—')}</span></span></td>
      <td>${renderClubeCellComMais(r, idx)}</td>
      <td>${r.idade != null ? `${r.idade}a` : '—'}</td>
      <td><strong>${fmtInt(r.jogos)}</strong></td>
    `;

    if (sub === 'desempenho') {
      colCount = 26;
      thead = `<tr>
        ${baseHead}
        ${thSort('jogos_por_clube', 'Jogos/Clube', sk, so)}
        ${thSort('pontos', 'Pontos', sk, so)}
        ${thSort('ppg', 'Pts/Jogo', sk, so)}
        ${thSort('pontos_por_clube', 'Pts/Clube', sk, so)}
        ${thSort('vitorias', 'Vitórias', sk, so)}
        ${thSort('pct_vitorias', '% Vit.', sk, so)}
        ${thSort('vitorias_por_clube', 'Vit./Clube', sk, so)}
        ${thSort('empates', 'Empates', sk, so)}
        ${thSort('pct_empates', '% Emp.', sk, so)}
        ${thSort('empates_por_clube', 'Emp./Clube', sk, so)}
        ${thSort('derrotas', 'Derrotas', sk, so)}
        ${thSort('pct_derrotas', '% Der.', sk, so)}
        ${thSort('derrotas_por_clube', 'Der./Clube', sk, so)}
        ${thSort('gols_pro', 'Gols Pró', sk, so)}
        ${thSort('gols_pro_jogo', 'Méd. GP', sk, so)}
        ${thSort('gols_pro_clube', 'GP/Clube', sk, so)}
        ${thSort('gols_contra', 'Gols Sofr.', sk, so)}
        ${thSort('gols_contra_jogo', 'Méd. GS', sk, so)}
        ${thSort('gols_contra_clube', 'GS/Clube', sk, so)}
        ${thSort('saldo_gols', 'Saldo', sk, so)}
      </tr>`;
      tbody = itens.map((r, idx) => `<tr>
        ${baseCols(r, idx)}
        <td>${fmtNum(r.jogos_por_clube, 1)}</td>
        <td><strong style="color:var(--df-orange)">${fmtInt(r.pontos)}</strong></td>
        <td><strong>${r.ppg != null ? fmtNum(r.ppg, 2) : '—'}</strong></td>
        <td>${fmtNum(r.pontos_por_clube, 1)}</td>
        <td style="color:var(--df-win);font-weight:700;">${fmtInt(r.vitorias)}</td>
        <td>${r.pct_vitorias != null ? `${fmtNum(r.pct_vitorias, 1)}%` : '—'}</td>
        <td>${fmtNum(r.vitorias_por_clube, 1)}</td>
        <td class="df-muted">${fmtInt(r.empates)}</td>
        <td class="df-muted">${r.pct_empates != null ? `${fmtNum(r.pct_empates, 1)}%` : '—'}</td>
        <td class="df-muted">${fmtNum(r.empates_por_clube, 1)}</td>
        <td style="color:var(--df-loss);">${fmtInt(r.derrotas)}</td>
        <td class="df-muted">${r.pct_derrotas != null ? `${fmtNum(r.pct_derrotas, 1)}%` : '—'}</td>
        <td class="df-muted">${fmtNum(r.derrotas_por_clube, 1)}</td>
        <td><strong>${fmtInt(r.gols_pro)}</strong></td>
        <td>${r.gols_pro_jogo != null ? fmtNum(r.gols_pro_jogo, 2) : '—'}</td>
        <td>${fmtNum(r.gols_pro_clube, 1)}</td>
        <td class="df-muted">${fmtInt(r.gols_contra)}</td>
        <td class="df-muted">${r.gols_contra_jogo != null ? fmtNum(r.gols_contra_jogo, 2) : '—'}</td>
        <td class="df-muted">${fmtNum(r.gols_contra_clube, 1)}</td>
        <td style="color:${r.saldo_gols > 0 ? 'var(--df-win)' : r.saldo_gols < 0 ? 'var(--df-loss)' : 'var(--df-muted)'};font-weight:800;">${fmtSignedInt(r.saldo_gols)}</td>
      </tr>`).join('');
    } else { // tecnicos / gols
      colCount = 10;
      thead = `<tr>
        ${baseHead}
        ${thSort('clean_sheets', 'Clean Sheets', sk, so)}
        ${thSort('clean_goals', 'Clean Goals', sk, so)}
        ${thSort('jog_distintos_gol', 'Marcadores Dist.', sk, so)}
        ${thSort('media_gols_atacante', 'Méd. Gol/Atac.', sk, so)}
      </tr>`;
      tbody = itens.map((r, idx) => `<tr>
        ${baseCols(r, idx)}
        <td style="color:#38d9d9;font-weight:700;">${fmtInt(r.clean_sheets)} <small class="df-muted">(${r.clean_sheets_pct != null ? `${fmtNum(r.clean_sheets_pct, 0)}%` : '—'})</small></td>
        <td style="color:var(--df-loss);">${fmtInt(r.clean_goals)} <small class="df-muted">(${r.clean_goals_pct != null ? `${fmtNum(r.clean_goals_pct, 0)}%` : '—'})</small></td>
        <td><strong style="color:var(--df-orange)">${fmtInt(r.jog_distintos_gol)}</strong></td>
        <td><strong>${r.media_gols_atacante != null ? fmtNum(r.media_gols_atacante, 2) : '—'}</strong></td>
      </tr>`).join('');
    }
  }

  slot.innerHTML = `
    <div class="table-wrap">
      <table class="data-table sm-table-compact">
        <thead>${thead}</thead>
        <tbody>
          ${itens.length ? tbody : `<tr><td colspan="${colCount}" style="text-align:center;padding:30px;" class="df-muted">Nenhum registro encontrado para os filtros selecionados.</td></tr>`}
        </tbody>
      </table>
    </div>
    ${renderPaginacao(data)}
  `;

  // Eventos de ordenação nos cabeçalhos
  slot.querySelectorAll('[data-rsort]').forEach(th => th.addEventListener('click', () => {
    const col = th.dataset.rsort;
    const isText = ['clube', 'pais', 'nome_jogador', 'posicao', 'nome_tecnico'].includes(col);
    if (sk === col) {
      state.ordem = so === 'desc' ? 'asc' : 'desc';
    } else {
      state.ordenar = col;
      state.ordem = isText ? 'asc' : 'desc';
    }
    state.pagina = 1;
    carregar();
  }));

  // Eventos de paginação
  slot.querySelectorAll('[data-pag]').forEach(btn => btn.addEventListener('click', () => {
    if (btn.disabled) return;
    state.pagina = Number(btn.dataset.pag) || 1;
    carregar();
    slot.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));

  // Popover flutuante "+N" outros clubes (Jogadores & Técnicos)
  let pop = document.getElementById('sm-rkg-clubes-popover');
  if (!pop) {
    pop = document.createElement('div');
    pop.id = 'sm-rkg-clubes-popover';
    pop.className = 'sm-clubes-popover';
    pop.hidden = true;
    document.body.appendChild(pop);
  }
  let hideT = null;
  const hidePop = () => { hideT = setTimeout(() => { pop.hidden = true; }, 140); };
  pop.onmouseenter = () => clearTimeout(hideT);
  pop.onmouseleave = hidePop;

  slot.querySelectorAll('[data-outros-idx]').forEach(badge => {
    const show = () => {
      clearTimeout(hideT);
      const row = itens[Number(badge.dataset.outrosIdx)];
      const lista = row?.outros_clubes || [];
      if (!lista.length) return;
      pop.innerHTML = `
        <div class="sm-clubes-pop-title">Outros clubes (${lista.length})</div>
        ${lista.map(cl => `
          <a class="sm-clubes-pop-row" href="/clube/${cl.id_clube}">
            <span class="sm-cell-club">${escudoClube(cl.url_escudo, cl.clube, 'xs')} <strong>${esc(cl.clube)}</strong></span>
          </a>`).join('')}`;
      pop.hidden = false;
      const rect = badge.getBoundingClientRect();
      const pw = pop.offsetWidth || 230;
      const ph = pop.offsetHeight || 110;
      let left = rect.left;
      if (left + pw > window.innerWidth - 12) left = Math.max(12, window.innerWidth - pw - 12);
      let top = rect.bottom + 6;
      if (top + ph > window.innerHeight - 12) top = Math.max(12, rect.top - ph - 6);
      pop.style.left = `${left}px`;
      pop.style.top = `${top}px`;
    };
    badge.addEventListener('mouseenter', show);
    badge.addEventListener('focus', show);
    badge.addEventListener('mouseleave', hidePop);
    badge.addEventListener('blur', hidePop);
  });
}

async function carregar() {
  const mySeq = ++reqSeq;
  if (!shellMontado) montarShell();
  const slot = root.querySelector('#rkg-table-slot');
  if (slot && !ultimoPayload) {
    slot.innerHTML = '<div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Carregando ranking…</div>';
  }
  try {
    const qs = new URLSearchParams();
    qs.set('aba', state.aba);
    qs.set('subaba', state.subaba);
    qs.set('modo_tempo', state.modo_tempo);
    if (state.periodo) qs.set('periodo', state.periodo);
    if (state.pais) qs.set('pais', state.pais);
    if (state.campeonato_id) qs.set('campeonato_id', state.campeonato_id);
    if (state.clube) qs.set('clube', state.clube);
    if (state.posicao) qs.set('posicao', state.posicao);
    if (state.busca) qs.set('busca', state.busca);
    if (state.min_jogos !== '') qs.set('min_jogos', state.min_jogos);
    if (state.ordenar) qs.set('ordenar', state.ordenar);
    qs.set('ordem', state.ordem);
    qs.set('pagina', String(state.pagina));

    const res = await fetch(`/api/ranking?${qs.toString()}`);
    if (!res.ok) throw new Error(`Erro HTTP ${res.status}`);
    const data = await res.json();
    if (mySeq !== reqSeq) return;

    syncControls(data);
    renderTabela(data);
  } catch (err) {
    if (mySeq !== reqSeq) return;
    if (slot) slot.innerHTML = `<div class="df-error"><h3>Erro ao carregar rankings</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
