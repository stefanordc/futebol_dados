/* Futebol em Dados — Catálogo Completo de Técnicos (50 por página) */
import {
  esc, fmtNum, fmtInt,
  avatarJogador, escudoClube, bandeiraPais
} from './ui.js';

const root = document.getElementById('conteudo');

const state = {
  nome: '',
  clube: '',
  nacionalidade: '',
  campeonato_id: '',
  temporada: '',
  ordenar: 'jogos',
  ordem: 'desc',
  pagina: 1,
  por_pagina: 50,
};

let ligasCache = [];
let shellMontado = false;
let reqSeq = 0;

function thSort(key, label) {
  const active = state.ordenar === key;
  const arrow = !active ? '↕' : (state.ordem === 'desc' ? '↓' : '↑');
  return `<th class="sm-th-sort ${active ? 'is-sorted' : ''}" data-sort="${esc(key)}" title="Clique para ordenar por ${esc(label)}">${esc(label)}<span class="sm-sort-arrow">${arrow}</span></th>`;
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
        Mostrando <strong>${fmtInt(ini)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> técnico(s) · Página <strong>${pag}</strong> de ${fmtInt(totalPag)} (${porPag} por página)
      </div>
      <div class="sm-pagination-btns">${botoes.join('')}</div>
    </div>`;
}

function montarShell() {
  shellMontado = true;
  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> BASE COMPLETA DE TREINADORES</div>
        <h1>Técnicos</h1>
        <p>Explore treinadores, aproveitamento, gols, média de idade escalada e utilização de atletas Sub-23.</p>
      </div>
      <div class="df-intro-tag" id="tec-total-badge">— técnico(s)</div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field sm-field-grow">
        <label for="t-nome">Nome do treinador</label>
        <input id="t-nome" type="search" value="${esc(state.nome)}" placeholder="Ex: Pep Guardiola, Abel Ferreira...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="t-clube">Clube</label>
        <input id="t-clube" type="search" value="${esc(state.clube)}" placeholder="Ex: Manchester City, Palmeiras...">
      </div>
      <div class="sm-field">
        <label for="t-nac">Nacionalidade</label>
        <input id="t-nac" type="search" value="${esc(state.nacionalidade)}" placeholder="Ex: Brasil, Espanha, Portugal...">
      </div>
      <div class="sm-field">
        <label for="t-liga">Campeonato</label>
        <select id="t-liga"><option value="">Todos</option></select>
      </div>
      <div class="sm-field">
        <label for="t-temp">Temporada</label>
        <select id="t-temp"><option value="">Todas</option></select>
      </div>
      <div>
        <button type="button" class="df-secondary-btn" id="t-limpar" style="min-height:40px;padding:0 14px;font-size:12px;">Limpar</button>
      </div>
    </section>

    <section class="sm-card" id="tec-tabela-slot">
      <div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Carregando técnicos…</div>
    </section>
  `;

  const bindDebounced = (sel, key) => {
    const el = root.querySelector(sel);
    let t;
    el.addEventListener('input', () => {
      clearTimeout(t);
      t = setTimeout(() => {
        state[key] = el.value.trim();
        state.pagina = 1;
        carregar();
      }, 260);
    });
  };
  bindDebounced('#t-nome', 'nome');
  bindDebounced('#t-clube', 'clube');
  bindDebounced('#t-nac', 'nacionalidade');

  root.querySelector('#t-liga').addEventListener('change', ev => {
    state.campeonato_id = ev.target.value;
    state.temporada = '';
    state.pagina = 1;
    atualizarSelectTemps();
    carregar();
  });
  root.querySelector('#t-temp').addEventListener('change', ev => {
    state.temporada = ev.target.value;
    state.pagina = 1;
    carregar();
  });
  root.querySelector('#t-limpar').addEventListener('click', () => {
    state.nome = '';
    state.clube = '';
    state.nacionalidade = '';
    state.campeonato_id = '';
    state.temporada = '';
    state.pagina = 1;
    root.querySelector('#t-nome').value = '';
    root.querySelector('#t-clube').value = '';
    root.querySelector('#t-nac').value = '';
    root.querySelector('#t-liga').value = '';
    atualizarSelectTemps();
    carregar();
  });
}

function atualizarSelectTemps() {
  const selTemp = root.querySelector('#t-temp');
  if (!selTemp) return;
  const ligaSel = ligasCache.find(l => String(l.id_campeonato) === String(state.campeonato_id));
  const temps = ligaSel ? (ligaSel.temporadas || []) : [...new Set(ligasCache.flatMap(l => l.temporadas || []))].sort().reverse();
  selTemp.innerHTML = `<option value="">Todas</option>` + temps.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('');
}

function renderTabela(data) {
  const badge = root.querySelector('#tec-total-badge');
  if (badge) badge.textContent = `${fmtInt(data.total)} técnico(s)`;

  const slot = root.querySelector('#tec-tabela-slot');
  const itens = data.itens || [];
  if (!itens.length) {
    slot.innerHTML = `<div class="df-empty"><h3>Nenhum técnico encontrado</h3><p>Ajuste o nome do treinador, clube, nacionalidade ou filtros.</p></div>`;
    return;
  }

  const offset = ((data.pagina || 1) - 1) * (data.por_pagina || 50);
  slot.innerHTML = `
    <div class="table-wrap">
      <table class="data-table sm-table-compact">
        <thead>
          <tr>
            <th>#</th>
            ${thSort('nome_tecnico', 'Técnico')}
            ${thSort('nacionalidade', 'Nacionalidade')}
            ${thSort('clube', 'Último Clube')}
            ${thSort('formacao_preferida', 'Formação')}
            ${thSort('jogos', 'Jogos')}
            ${thSort('vitorias', 'Vitórias')}
            ${thSort('empates', 'Empates')}
            ${thSort('derrotas', 'Derrotas')}
            ${thSort('gols_pro', 'Gols Marcados')}
            ${thSort('gols_contra', 'Gols Sofridos')}
            ${thSort('aproveitamento_pct', 'Aprov. %')}
            ${thSort('idade_media_escalada', 'Idade Méd.')}
            ${thSort('pct_min_sub23', 'Min Sub-23')}
          </tr>
        </thead>
        <tbody>
          ${itens.map((t, idx) => `
            <tr>
              <td class="df-muted">${fmtInt(offset + idx + 1)}</td>
              <td><a class="sm-cell-player" href="/tecnico/${t.id_tecnico}">${avatarJogador(t.url_foto, t.nome_tecnico, 'xs')}<strong>${esc(t.nome_tecnico)}</strong></a></td>
              <td><span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">${bandeiraPais(t.nacionalidade, 'xs')} ${esc(t.nacionalidade || '—')}</span></td>
              <td><a class="sm-cell-club" href="/clube/${t.id_clube}">${escudoClube(t.url_escudo, t.clube, 'xs')} ${esc(t.clube || '—')}</a></td>
              <td>${t.formacao_preferida ? `<span class="df-count" style="white-space:nowrap;">${esc(t.formacao_preferida)}</span>` : '<span class="df-muted">—</span>'}</td>
              <td><strong>${fmtInt(t.jogos)}</strong></td>
              <td style="color:var(--df-win);font-weight:700;">${fmtInt(t.vitorias)}</td>
              <td class="df-muted">${fmtInt(t.empates)}</td>
              <td style="color:var(--df-loss);">${fmtInt(t.derrotas)}</td>
              <td><strong>${fmtInt(t.gols_pro)}</strong></td>
              <td class="df-muted">${fmtInt(t.gols_contra)}</td>
              <td><strong style="color:var(--df-orange)">${fmtNum(t.aproveitamento_pct, 1)}%</strong></td>
              <td>${t.idade_media_escalada ? fmtNum(t.idade_media_escalada, 1) : '—'}</td>
              <td><strong style="color:var(--df-win)">${t.pct_min_sub23 != null ? `${fmtNum(t.pct_min_sub23, 1)}%` : '—'}</strong></td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>
    ${renderPaginacao(data)}
  `;

  slot.querySelectorAll('th[data-sort]').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.sort;
      if (state.ordenar === k) {
        state.ordem = state.ordem === 'desc' ? 'asc' : 'desc';
      } else {
        state.ordenar = k;
        state.ordem = 'desc';
      }
      state.pagina = 1;
      carregar();
    });
  });

  slot.querySelectorAll('[data-pag]').forEach(btn => {
    btn.addEventListener('click', () => {
      const p = Number(btn.dataset.pag);
      if (p && p !== state.pagina) {
        state.pagina = p;
        carregar();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    });
  });
}

async function carregar() {
  const mySeq = ++reqSeq;
  if (!shellMontado) montarShell();
  const slot = root.querySelector('#tec-tabela-slot');
  if (slot) {
    if (slot.querySelector('table')) {
      slot.style.opacity = '0.55';
    } else {
      slot.innerHTML = '<div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Buscando técnicos…</div>';
    }
  }
  try {
    const p = new URLSearchParams({
      ordenar: state.ordenar,
      ordem: state.ordem,
      pagina: String(state.pagina),
      por_pagina: String(state.por_pagina),
    });
    if (state.nome) p.set('nome', state.nome);
    if (state.clube) p.set('clube', state.clube);
    if (state.nacionalidade) p.set('nacionalidade', state.nacionalidade);
    if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
    if (state.temporada) p.set('temporada', state.temporada);

    const res = await fetch(`/api/tecnicos?${p}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (mySeq !== reqSeq) return;
    if (slot) slot.style.opacity = '';

    if (!ligasCache.length && data.ligas?.length) {
      ligasCache = data.ligas;
      const selLiga = root.querySelector('#t-liga');
      if (selLiga) {
        selLiga.innerHTML = `<option value="">Todos</option>` + ligasCache.map(l => `<option value="${l.id_campeonato}">${esc(l.campeonato)} (${l.divisao}ª Div.)</option>`).join('');
      }
      atualizarSelectTemps();
    }

    renderTabela(data);
  } catch (err) {
    if (mySeq !== reqSeq) return;
    if (slot) {
      slot.style.opacity = '';
      slot.innerHTML = `<div class="df-error"><h3>Erro ao carregar técnicos</h3><p>${esc(err.message)}</p></div>`;
    }
  }
}

carregar();
