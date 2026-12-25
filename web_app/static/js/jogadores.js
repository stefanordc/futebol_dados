/* Futebol em Dados — Catálogo Completo de Jogadores (50 por página)
 * Filtros: Nome, Nacionalidade, Posição, Clube Atual e Clube com Passagem.
 */
import {
  esc, fmtNum, fmtInt, ratingClass,
  avatarJogador, escudoClube, badgeIdade, bandeiraPais, fmtAltura
} from './ui.js';

const root = document.getElementById('conteudo');

const state = {
  nome: '',
  nacionalidade: '',
  posicao: '',
  clube_atual: '',
  clube_passagem: '',
  ordenar: 'jogos',
  ordem: 'desc',
  pagina: 1,
  por_pagina: 50,
};

let filtrosOpts = { nacionalidades: [], posicoes: [], clubes: [] };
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
        Mostrando <strong>${fmtInt(ini)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> jogador(es) · Página <strong>${pag}</strong> de ${fmtInt(totalPag)} (${porPag} por página)
      </div>
      <div class="sm-pagination-btns">${botoes.join('')}</div>
    </div>`;
}

function montarShell() {
  shellMontado = true;
  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> BASE COMPLETA DE ATLETAS</div>
        <h1>Jogadores</h1>
        <p>Pesquise todos os jogadores da base por nome, nacionalidade, posição, clube atual ou qualquer clube com passagem histórica.</p>
      </div>
      <div class="df-intro-tag" id="jog-total-badge">— jogador(es)</div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field sm-field-grow">
        <label for="j-nome">Nome do jogador</label>
        <input id="j-nome" type="search" value="${esc(state.nome)}" placeholder="Ex: Cristiano Ronaldo, Neymar...">
      </div>
      <div class="sm-field">
        <label for="j-nac">Nacionalidade</label>
        <input id="j-nac" type="search" list="dl-jog-nacs" value="${esc(state.nacionalidade)}" placeholder="Ex: Brasil, Argentina...">
        <datalist id="dl-jog-nacs"></datalist>
      </div>
      <div class="sm-field">
        <label for="j-pos">Posição</label>
        <select id="j-pos">
          <option value="">Todas</option>
          ${['Atacante', 'Meio-campista', 'Defensor', 'Goleiro'].map(p => `<option value="${p}">${p}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field sm-field-grow">
        <label for="j-cl-atual">Clube atual</label>
        <input id="j-cl-atual" type="search" list="dl-jog-clubes" value="${esc(state.clube_atual)}" placeholder="Ex: Real Madrid, Flamengo...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="j-cl-pass">Clube com passagem</label>
        <input id="j-cl-pass" type="search" list="dl-jog-clubes" value="${esc(state.clube_passagem)}" placeholder="Ex: Manchester United (qualquer época)">
        <datalist id="dl-jog-clubes"></datalist>
      </div>
      <div>
        <button type="button" class="df-secondary-btn" id="j-limpar" style="min-height:40px;padding:0 14px;font-size:12px;">Limpar</button>
      </div>
    </section>

    <section class="sm-card" id="jog-tabela-slot">
      <div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Carregando jogadores…</div>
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
  bindDebounced('#j-nome', 'nome');
  bindDebounced('#j-nac', 'nacionalidade');
  bindDebounced('#j-cl-atual', 'clube_atual');
  bindDebounced('#j-cl-pass', 'clube_passagem');

  root.querySelector('#j-pos').addEventListener('change', ev => {
    state.posicao = ev.target.value;
    state.pagina = 1;
    carregar();
  });

  root.querySelector('#j-limpar').addEventListener('click', () => {
    state.nome = '';
    state.nacionalidade = '';
    state.posicao = '';
    state.clube_atual = '';
    state.clube_passagem = '';
    state.pagina = 1;
    root.querySelector('#j-nome').value = '';
    root.querySelector('#j-nac').value = '';
    root.querySelector('#j-pos').value = '';
    root.querySelector('#j-cl-atual').value = '';
    root.querySelector('#j-cl-pass').value = '';
    carregar();
  });
}

function popularDatalists(filtros) {
  if (!filtros) return;
  if (filtros.nacionalidades?.length && !filtrosOpts.nacionalidades.length) {
    filtrosOpts.nacionalidades = filtros.nacionalidades;
    const dl = root.querySelector('#dl-jog-nacs');
    if (dl) dl.innerHTML = filtros.nacionalidades.map(n => `<option value="${esc(n)}"></option>`).join('');
  }
  if (filtros.clubes?.length && !filtrosOpts.clubes.length) {
    filtrosOpts.clubes = filtros.clubes;
    const dl = root.querySelector('#dl-jog-clubes');
    if (dl) dl.innerHTML = filtros.clubes.map(c => `<option value="${esc(c)}"></option>`).join('');
  }
}

function renderTabela(data) {
  const badge = root.querySelector('#jog-total-badge');
  if (badge) badge.textContent = `${fmtInt(data.total)} jogador(es)`;

  const slot = root.querySelector('#jog-tabela-slot');
  const itens = data.itens || [];
  if (!itens.length) {
    slot.innerHTML = `<div class="df-empty"><h3>Nenhum jogador encontrado</h3><p>Ajuste o nome, nacionalidade, posição, clube atual ou clube com passagem.</p></div>`;
    return;
  }

  const offset = ((data.pagina || 1) - 1) * (data.por_pagina || 50);

  slot.innerHTML = `
    ${state.clube_passagem ? `<div style="margin-bottom:12px;font-size:12.5px;color:var(--df-secondary);">Exibindo jogadores com passagem por <strong style="color:var(--df-orange)">${esc(state.clube_passagem)}</strong> (independente do clube atual).</div>` : ''}
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>#</th>
            ${thSort('nome_jogador', 'Jogador')}
            ${thSort('clube_atual', 'Clube Atual')}
            ${thSort('nacionalidade', 'Nacionalidade')}
            ${thSort('posicao', 'Posição')}
            ${thSort('idade', 'Idade')}
            ${thSort('altura_cm', 'Altura')}
            ${thSort('jogos', 'Jogos')}
            ${thSort('gols', 'Gols')}
            ${thSort('assistencias', 'Assist.')}
            ${thSort('rating', 'Rating')}
          </tr>
        </thead>
        <tbody>
          ${itens.map((j, idx) => {
            const ehGk = (j.posicao || '').toLowerCase() === 'goleiro';
            const golsCell = ehGk
              ? (j.gols > 0
                  ? `<strong>${fmtInt(j.gols)}</strong> <small class="df-muted">(${fmtInt(j.gols_sofridos)} GS)</small>`
                  : `<span style="color:var(--df-loss);font-weight:700;" title="Gols sofridos">${fmtInt(j.gols_sofridos)} GS</span>`)
              : `<strong>${fmtInt(j.gols)}</strong>`;
            return `
              <tr>
                <td class="df-muted">${fmtInt(offset + idx + 1)}</td>
                <td>
                  <a class="sm-cell-player" href="/jogador/${j.id_jogador}">
                    ${avatarJogador(j.url_foto, j.nome_jogador, 'xs')}
                    <div>
                      <strong>${esc(j.nome_jogador)}</strong>
                      ${j.jogos_selecao > 0
                        ? `<small style="color:var(--df-win);">${bandeiraPais(j.nacionalidade, 'xs')} ${fmtInt(j.jogos_selecao)} jogos pela seleção</small>`
                        : `<small>${fmtInt(j.minutos)}' jogados</small>`}
                    </div>
                  </a>
                </td>
                <td>
                  ${j.id_clube_atual
                    ? `<a class="sm-cell-club" href="/clube/${j.id_clube_atual}">${escudoClube(j.url_escudo_atual, j.clube_atual, 'xs')} ${esc(j.clube_atual || '—')}</a>`
                    : '<span class="df-muted">—</span>'}
                </td>
                <td>
                  <span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">
                    ${bandeiraPais(j.nacionalidade, 'xs')} ${esc(j.nacionalidade || '—')}
                  </span>
                </td>
                <td>${esc(j.posicao || '—')}</td>
                <td>${j.idade != null ? badgeIdade(j.idade) : '—'}</td>
                <td class="df-muted">${j.altura_cm ? `${j.altura_cm} cm` : '—'}</td>
                <td><strong>${fmtInt(j.jogos)}</strong></td>
                <td>${golsCell}</td>
                <td>${fmtInt(j.assistencias)}</td>
                <td>${j.rating != null ? `<span class="sm-rate ${ratingClass(j.rating)}">${fmtNum(j.rating, 2)}</span>` : '—'}</td>
              </tr>`;
          }).join('')}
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
  const slot = root.querySelector('#jog-tabela-slot');
  if (slot) {
    if (slot.querySelector('table')) {
      slot.style.opacity = '0.55';
    } else {
      slot.innerHTML = '<div class="loading df-loading-state" style="padding:40px;border-radius:12px;text-align:center;">Buscando jogadores…</div>';
    }
  }
  try {
    const p = new URLSearchParams({
      ordenar: state.ordenar,
      ordem: state.ordem,
      pagina: String(state.pagina),
      por_pagina: String(state.por_pagina),
      incluir_filtros: filtrosOpts.clubes.length ? 'false' : 'true',
    });
    if (state.nome) p.set('nome', state.nome);
    if (state.nacionalidade) p.set('nacionalidade', state.nacionalidade);
    if (state.posicao) p.set('posicao', state.posicao);
    if (state.clube_atual) p.set('clube_atual', state.clube_atual);
    if (state.clube_passagem) p.set('clube_passagem', state.clube_passagem);

    const res = await fetch(`/api/jogadores?${p}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (mySeq !== reqSeq) return;
    if (slot) slot.style.opacity = '';
    popularDatalists(data.filtros);
    renderTabela(data);
  } catch (err) {
    if (mySeq !== reqSeq) return;
    if (slot) {
      slot.style.opacity = '';
      slot.innerHTML = `<div class="df-error"><h3>Erro ao carregar jogadores</h3><p>${esc(err.message)}</p></div>`;
    }
  }
}

carregar();
