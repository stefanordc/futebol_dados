/* Futebol em Dados — Laboratório de Estatísticas (Atletas, Clubes & Técnicos)
 * Ordenação clicável em todos os cabeçalhos (maior→menor e menor→maior) + filtros dedicados por aba.
 */
import {
  esc, fmtNum, fmtInt, ratingClass,
  avatarJogador, escudoClube, badgeIdade, bandeiraPais
} from './ui.js';

const root = document.getElementById('conteudo');
const state = {
  aba: 'atletas', // 'atletas' | 'clubes' | 'tecnicos'
  bloco: 'ofensivo', // 'ofensivo' | 'criacao' | 'progressao' | 'defesa' | 'fisico'
  campeonato_id: '',
  temporada: '',
  // Filtros Atletas
  posicao: '',
  busca_jogador: '',
  busca_clube_atleta: '',
  so_sub23: false,
  min_minutos: '180',
  // Filtros Clubes
  busca_clube: '',
  pais_clube: '',
  // Filtros Técnicos
  busca_tecnico: '',
  busca_clube_tec: '',
  nacionalidade_tec: '',
  // Ordenação local da tabela ativa
  sortKey: '',
  sortDir: 'desc', // 'desc' | 'asc'
};

let ligasCache = [];
let paisesCache = [];
let lastPayload = null;
let reqSeq = 0;

function compareValues(va, vb, dir) {
  const nullA = va === null || va === undefined || va === '' || Number.isNaN(va);
  const nullB = vb === null || vb === undefined || vb === '' || Number.isNaN(vb);
  if (nullA && nullB) return 0;
  if (nullA) return 1; // nulos sempre no final
  if (nullB) return -1;

  let cmp = 0;
  if (typeof va === 'number' && typeof vb === 'number') {
    cmp = va - vb;
  } else {
    cmp = String(va).localeCompare(String(vb), 'pt-BR', { sensitivity: 'base' });
  }
  return dir === 'asc' ? cmp : -cmp;
}

function sortRows(rows, colDefs) {
  if (!state.sortKey) return rows;
  const def = colDefs.find(c => c.key === state.sortKey);
  if (!def) return rows;
  return [...rows].sort((a, b) => compareValues(def.val(a), def.val(b), state.sortDir));
}

function thSort(col) {
  const active = state.sortKey === col.key;
  const arrow = !active ? '↕' : (state.sortDir === 'desc' ? '↓' : '↑');
  return `<th class="sm-th-sort ${active ? 'is-sorted' : ''}" data-sort-key="${esc(col.key)}" title="Clique para ordenar por ${esc(col.label)}">${esc(col.label)}<span class="sm-sort-arrow">${arrow}</span></th>`;
}

function getAtletasCols() {
  const base = [
    { key: 'nome', label: 'Atleta', val: a => a.nome_jogador || '', render: a => `<a class="sm-cell-player" href="/jogador/${a.id_jogador}">${avatarJogador(a.url_foto, a.nome_jogador, 'xs')}<div><strong>${esc(a.nome_jogador)}</strong><small>${esc(a.posicao || '')}</small></div></a>` },
    { key: 'clube', label: 'Clube', val: a => a.clube || '', render: a => `<a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'xs')} ${esc(a.clube || '—')}</a>` },
    { key: 'idade', label: 'Idade', val: a => a.idade != null ? Number(a.idade) : null, render: a => badgeIdade(a.idade) },
    { key: 'minutos', label: 'Min', val: a => Number(a.minutos ?? 0), render: a => `${fmtInt(a.minutos)}'` },
    { key: 'rating', label: 'Rating', val: a => a.rating != null ? Number(a.rating) : null, render: a => `<span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span>` },
    { key: 'potencial', label: 'Projeção', val: a => a.potencial != null ? Number(a.potencial) : null, render: a => `<strong style="color:${a.tier?.cor || '#4ad7a0'}">${fmtNum(a.potencial, 1)}</strong>` },
  ];

  let extra = [];
  if (state.bloco === 'ofensivo') {
    extra = [
      { key: 'gols', label: 'Gols', val: a => Number(a.gols ?? 0), render: a => fmtInt(a.gols) },
      { key: 'gols_p90', label: 'G/90', val: a => a.p90?.gols ?? null, render: a => fmtNum(a.p90?.gols, 2) },
      { key: 'xg_p90', label: 'xG/90', val: a => a.p90?.xg ?? null, render: a => fmtNum(a.p90?.xg, 2) },
      { key: 'ga_p90', label: 'G+A/90', val: a => a.p90?.ga ?? null, render: a => fmtNum(a.p90?.ga, 2) },
      { key: 'chutes_p90', label: 'Chutes/90', val: a => a.p90?.finalizacoes ?? null, render: a => fmtNum(a.p90?.finalizacoes, 2) },
      { key: 'no_gol_p90', label: 'No Gol/90', val: a => a.p90?.finalizacoes_no_gol ?? null, render: a => fmtNum(a.p90?.finalizacoes_no_gol, 2) },
    ];
  } else if (state.bloco === 'criacao') {
    extra = [
      { key: 'assistencias', label: 'Assist.', val: a => Number(a.assistencias ?? 0), render: a => fmtInt(a.assistencias) },
      { key: 'a_p90', label: 'A/90', val: a => a.p90?.assistencias ?? null, render: a => fmtNum(a.p90?.assistencias, 2) },
      { key: 'xa_p90', label: 'xA/90', val: a => a.p90?.xa ?? null, render: a => fmtNum(a.p90?.xa, 2) },
      { key: 'kp_p90', label: 'P. Dec./90', val: a => a.p90?.passes_decisivos ?? null, render: a => fmtNum(a.p90?.passes_decisivos, 2) },
      { key: 'passes_p90', label: 'Passes/90', val: a => a.p90?.passes_certos ?? null, render: a => fmtNum(a.p90?.passes_certos, 1) },
      { key: 'acerto_pct', label: 'Acerto %', val: a => a.p90?.acerto_passe_pct ?? null, render: a => `${fmtNum(a.p90?.acerto_passe_pct, 1)}%` },
    ];
  } else if (state.bloco === 'progressao') {
    extra = [
      { key: 'dribles_p90', label: 'Dribles/90', val: a => a.p90?.dribles_certos ?? null, render: a => fmtNum(a.p90?.dribles_certos, 2) },
      { key: 'cprog_p90', label: 'Cond. Prog./90', val: a => a.p90?.conducoes_progressivas ?? null, render: a => fmtNum(a.p90?.conducoes_progressivas, 2) },
      { key: 'progm_p90', label: 'Prog. (m/90)', val: a => a.p90?.progressao_m ?? null, render: a => fmtNum(a.p90?.progressao_m, 0) },
      { key: 'ptf_p90', label: 'P. Terço Fin.', val: a => a.p90?.passes_terco_final ?? null, render: a => fmtNum(a.p90?.passes_terco_final, 1) },
      { key: 'acoes_p90', label: 'Ações Bola/90', val: a => a.p90?.acoes_com_bola ?? null, render: a => fmtNum(a.p90?.acoes_com_bola, 1) },
    ];
  } else if (state.bloco === 'defesa') {
    extra = [
      { key: 'desarmes_p90', label: 'Desarmes/90', val: a => a.p90?.desarmes ?? null, render: a => fmtNum(a.p90?.desarmes, 2) },
      { key: 'interc_p90', label: 'Intercep./90', val: a => a.p90?.interceptacoes ?? null, render: a => fmtNum(a.p90?.interceptacoes, 2) },
      { key: 'recup_p90', label: 'Recup./90', val: a => a.p90?.recuperacoes_bola ?? null, render: a => fmtNum(a.p90?.recuperacoes_bola, 2) },
      { key: 'cortes_p90', label: 'Cortes/90', val: a => a.p90?.cortes ?? null, render: a => fmtNum(a.p90?.cortes, 2) },
      { key: 'duelos_p90', label: 'Duelos/90', val: a => a.p90?.duelos_ganhos ?? null, render: a => fmtNum(a.p90?.duelos_ganhos, 2) },
      { key: 'pct_duelos', label: 'Efic. Duelos', val: a => a.p90?.pct_duelos ?? null, render: a => `${fmtNum(a.p90?.pct_duelos, 1)}%` },
    ];
  } else {
    extra = [
      { key: 'dist_p90', label: 'Dist. (km/90)', val: a => a.p90?.distancia_km ?? null, render: a => a.p90?.distancia_km != null ? fmtNum(a.p90.distancia_km, 2) : '—' },
      { key: 'sprints_p90', label: 'Sprints/90', val: a => a.p90?.sprints ?? null, render: a => a.p90?.sprints != null ? fmtNum(a.p90.sprints, 1) : '—' },
      { key: 'vel_max', label: 'Vel. Máx. km/h', val: a => a.p90?.vel_max_kmh ?? null, render: a => a.p90?.vel_max_kmh != null ? fmtNum(a.p90.vel_max_kmh, 1) : '—' },
      { key: 'jogos', label: 'Jogos', val: a => Number(a.jogos ?? 0), render: a => fmtInt(a.jogos) },
    ];
  }

  return [...base, ...extra];
}

function getClubesCols() {
  return [
    { key: 'clube', label: 'Clube', val: c => c.clube || '', render: c => `<a class="sm-cell-club" href="/clube/${c.id_clube}">${escudoClube(c.url_escudo, c.clube, 'sm')} ${esc(c.clube)}</a>` },
    { key: 'pais', label: 'País', val: c => c.pais || c.pais_liga || '', render: c => `<span style="display:inline-flex;align-items:center;gap:6px;">${bandeiraPais(c.pais || c.pais_liga, 'xs')} ${esc(c.pais || c.pais_liga || '—')}</span>` },
    { key: 'campeonato', label: 'Campeonato', val: c => c.campeonato || '', render: c => `${esc(c.campeonato || '')} (${c.divisao || 1}ª)` },
    { key: 'jogos', label: 'Jogos', val: c => Number(c.jogos ?? 0), render: c => fmtInt(c.jogos) },
    { key: 'rating_medio', label: 'Rating', val: c => c.rating_medio != null ? Number(c.rating_medio) : null, render: c => `<span class="sm-rate ${ratingClass(c.rating_medio)}">${fmtNum(c.rating_medio, 2)}</span>` },
    { key: 'posse_media', label: 'Posse %', val: c => c.posse_media != null ? Number(c.posse_media) : null, render: c => c.posse_media != null ? `${fmtNum(c.posse_media, 1)}%` : '—' },
    { key: 'xg_jogo', label: 'xG / j', val: c => c.xg_jogo != null ? Number(c.xg_jogo) : null, render: c => fmtNum(c.xg_jogo, 2) },
    { key: 'km_jogo', label: 'km / j', val: c => c.km_jogo != null ? Number(c.km_jogo) : null, render: c => c.km_jogo != null ? fmtNum(c.km_jogo, 1) : '—' },
    { key: 'sprints_jogo', label: 'Sprints / j', val: c => c.sprints_jogo != null ? Number(c.sprints_jogo) : null, render: c => c.sprints_jogo != null ? fmtInt(c.sprints_jogo) : '—' },
    { key: 'idade_media', label: 'Idade Méd.', val: c => c.idade_media != null ? Number(c.idade_media) : null, render: c => c.idade_media ? `${fmtNum(c.idade_media, 1)}a` : '—' },
    { key: 'pct_min_sub23', label: 'Min Sub-23', val: c => c.pct_min_sub23 != null ? Number(c.pct_min_sub23) : null, render: c => `<strong style="color:var(--df-win)">${c.pct_min_sub23 != null ? `${fmtNum(c.pct_min_sub23, 1)}%` : '—'}</strong>` },
  ];
}

function getTecnicosCols() {
  return [
    { key: 'nome_tecnico', label: 'Técnico', val: t => t.nome_tecnico || '', render: t => `<a class="sm-cell-player" href="/tecnico/${t.id_tecnico}">${avatarJogador(t.url_foto, t.nome_tecnico, 'xs')}<strong>${esc(t.nome_tecnico)}</strong></a>` },
    { key: 'nacionalidade', label: 'Nacionalidade', val: t => t.nacionalidade || '', render: t => `<span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">${bandeiraPais(t.nacionalidade, 'xs')} ${esc(t.nacionalidade || '—')}</span>` },
    { key: 'clube', label: 'Último Clube', val: t => t.clube || '', render: t => `<a class="sm-cell-club" href="/clube/${t.id_clube}">${escudoClube(t.url_escudo, t.clube, 'xs')} ${esc(t.clube || '—')}</a>` },
    { key: 'formacao_preferida', label: 'Formação', val: t => t.formacao_preferida || '', render: t => t.formacao_preferida ? `<span class="df-count" style="white-space:nowrap;">${esc(t.formacao_preferida)}</span>` : '<span class="df-muted">—</span>' },
    { key: 'jogos', label: 'Jogos', val: t => Number(t.jogos ?? 0), render: t => `<strong>${fmtInt(t.jogos)}</strong>` },
    { key: 'vitorias', label: 'Vitórias', val: t => Number(t.vitorias ?? 0), render: t => `<span style="color:var(--df-win);font-weight:700;">${fmtInt(t.vitorias)}</span>` },
    { key: 'empates', label: 'Empates', val: t => Number(t.empates ?? 0), render: t => `<span class="df-muted">${fmtInt(t.empates)}</span>` },
    { key: 'derrotas', label: 'Derrotas', val: t => Number(t.derrotas ?? 0), render: t => `<span style="color:var(--df-loss);">${fmtInt(t.derrotas)}</span>` },
    { key: 'gols_pro', label: 'Gols Marcados', val: t => Number(t.gols_pro ?? 0), render: t => `<strong>${fmtInt(t.gols_pro)}</strong>` },
    { key: 'gols_contra', label: 'Gols Sofridos', val: t => Number(t.gols_contra ?? 0), render: t => `<span class="df-muted">${fmtInt(t.gols_contra)}</span>` },
    { key: 'aproveitamento_pct', label: 'Aprov. %', val: t => t.aproveitamento_pct != null ? Number(t.aproveitamento_pct) : null, render: t => `<strong style="color:var(--df-orange)">${fmtNum(t.aproveitamento_pct, 1)}%</strong>` },
    { key: 'idade_media_escalada', label: 'Idade Méd.', val: t => t.idade_media_escalada != null ? Number(t.idade_media_escalada) : null, render: t => t.idade_media_escalada ? fmtNum(t.idade_media_escalada, 1) : '—' },
    { key: 'pct_min_sub23', label: 'Min Sub-23', val: t => t.pct_min_sub23 != null ? Number(t.pct_min_sub23) : null, render: t => `<strong style="color:var(--df-win)">${t.pct_min_sub23 != null ? `${fmtNum(t.pct_min_sub23, 1)}%` : '—'}</strong>` },
  ];
}

function renderTabelaGenerica(itens, cols, emptyMsg) {
  const sorted = sortRows(itens, cols);
  if (!sorted.length) {
    return `<div class="df-empty"><h3>Nenhum resultado encontrado</h3><p>${esc(emptyMsg)}</p></div>`;
  }
  return `
    <div class="df-muted" style="font-size:11.5px;margin-bottom:10px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;">
      <span>Exibindo <strong>${fmtInt(sorted.length)}</strong> registro(s)</span>
      <span>Clique no título de qualquer coluna para ordenar (maior → menor / menor → maior)</span>
    </div>
    <div class="table-wrap">
      <table class="data-table sm-table-compact">
        <thead><tr><th>#</th>${cols.map(thSort).join('')}</tr></thead>
        <tbody>
          ${sorted.map((row, i) => `
            <tr>
              <td class="df-muted">${i + 1}</td>
              ${cols.map(col => `<td>${col.render(row)}</td>`).join('')}
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

function renderTabelaAtual() {
  const slot = root.querySelector('#sm-stats-table-slot');
  if (!slot || !lastPayload) return;

  if (state.aba === 'atletas') {
    const cols = getAtletasCols();
    slot.innerHTML = `
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;">
        ${[['ofensivo', 'Ofensivo'], ['criacao', 'Criação & Passes'], ['progressao', 'Dribles & Progressão'], ['defesa', 'Defesa & Duelos'], ['fisico', 'Dados Físicos']].map(([k, l]) =>
          `<button type="button" class="df-pill ${state.bloco === k ? 'active' : ''}" data-bloco="${k}">${l}</button>`
        ).join('')}
      </div>
      ${renderTabelaGenerica(lastPayload.itens || [], cols, 'Ajuste o nome do jogador, clube, posição ou filtros acima.')}`;
    slot.querySelectorAll('[data-bloco]').forEach(b => b.addEventListener('click', () => {
      state.bloco = b.dataset.bloco;
      state.sortKey = '';
      carregar();
    }));
  } else if (state.aba === 'clubes') {
    const cols = getClubesCols();
    slot.innerHTML = renderTabelaGenerica(lastPayload.clubes || [], cols, 'Ajuste o clube, país, campeonato ou temporada.');
  } else {
    const cols = getTecnicosCols();
    slot.innerHTML = renderTabelaGenerica(lastPayload.itens || [], cols, 'Ajuste o nome do treinador, clube ou nacionalidade.');
  }

  slot.querySelectorAll('th[data-sort-key]').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.sortKey;
      if (state.sortKey === k) {
        state.sortDir = state.sortDir === 'desc' ? 'asc' : 'desc';
      } else {
        state.sortKey = k;
        state.sortDir = 'desc';
      }
      renderTabelaAtual();
    });
  });
}

function renderShellFiltros() {
  const ligaSel = ligasCache.find(l => String(l.id_campeonato) === String(state.campeonato_id));
  const temps = ligaSel ? (ligaSel.temporadas || []) : [...new Set(ligasCache.flatMap(l => l.temporadas || []))].sort().reverse();

  let filtrosExtras = '';
  if (state.aba === 'atletas') {
    filtrosExtras = `
      <div class="sm-field sm-field-grow">
        <label for="s-busca-jog">Nome do jogador</label>
        <input id="s-busca-jog" type="search" value="${esc(state.busca_jogador)}" placeholder="Pesquisar jogador...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="s-busca-cl-at">Clube</label>
        <input id="s-busca-cl-at" type="search" value="${esc(state.busca_clube_atleta)}" placeholder="Pesquisar clube...">
      </div>
      <div class="sm-field">
        <label for="s-pos">Posição</label>
        <select id="s-pos">
          <option value="">Todas</option>
          ${['Atacante', 'Meio-campista', 'Defensor', 'Goleiro'].map(p => `<option value="${p}" ${state.posicao === p ? 'selected' : ''}>${p}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="s-min">Mín. Minutos</label>
        <select id="s-min">
          ${[['0', 'Todos'], ['90', '90+'], ['180', '180+'], ['450', '450+'], ['900', '900+']].map(([v, l]) => `<option value="${v}" ${state.min_minutos === v ? 'selected' : ''}>${l}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label>Recorte Etário</label>
        <button type="button" class="df-pill ${state.so_sub23 ? 'active' : ''}" id="s-u23">${state.so_sub23 ? '✓ Apenas Sub-23' : 'Todos (filtrar Sub-23)'}</button>
      </div>`;
  } else if (state.aba === 'clubes') {
    filtrosExtras = `
      <div class="sm-field sm-field-grow">
        <label for="s-clube-busca">Clube</label>
        <input id="s-clube-busca" type="search" value="${esc(state.busca_clube)}" placeholder="Pesquisar clube...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="s-clube-pais">País</label>
        <input id="s-clube-pais" type="search" list="dl-paises-clubes" value="${esc(state.pais_clube)}" placeholder="Pesquisar país...">
        <datalist id="dl-paises-clubes">
          ${paisesCache.map(p => `<option value="${esc(p)}"></option>`).join('')}
        </datalist>
      </div>`;
  } else {
    filtrosExtras = `
      <div class="sm-field sm-field-grow">
        <label for="s-tec-nome">Nome do treinador</label>
        <input id="s-tec-nome" type="search" value="${esc(state.busca_tecnico)}" placeholder="Pesquisar treinador...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="s-tec-clube">Clube</label>
        <input id="s-tec-clube" type="search" value="${esc(state.busca_clube_tec)}" placeholder="Pesquisar clube...">
      </div>
      <div class="sm-field sm-field-grow">
        <label for="s-tec-nac">Nacionalidade</label>
        <input id="s-tec-nac" type="search" list="dl-paises-clubes" value="${esc(state.nacionalidade_tec)}" placeholder="Pesquisar nacionalidade...">
        <datalist id="dl-paises-clubes">
          ${paisesCache.map(p => `<option value="${esc(p)}"></option>`).join('')}
        </datalist>
      </div>`;
  }

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> LABORATÓRIO DE DADOS</div>
        <h1>Estatísticas Avançadas</h1>
        <p>Explore indicadores ofensivos, criativos, defensivos, físicos e aproveitamento de jovens talentos.</p>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        ${[['atletas', 'Atletas'], ['clubes', 'Clubes'], ['tecnicos', 'Técnicos']].map(([k, l]) =>
          `<button type="button" class="df-pill ${state.aba === k ? 'active' : ''}" data-aba="${k}">${l}</button>`
        ).join('')}
      </div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field">
        <label for="s-liga">Campeonato</label>
        <select id="s-liga">
          <option value="">Todos</option>
          ${ligasCache.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${l.divisao}ª Div.)</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="s-temp">Temporada</label>
        <select id="s-temp">
          <option value="">Todas</option>
          ${temps.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>
      ${filtrosExtras}
    </section>

    <section class="sm-card" id="sm-stats-table-slot">
      <div class="loading df-loading-state" style="padding:36px;border-radius:12px;text-align:center;">Carregando tabela…</div>
    </section>
  `;

  root.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
    state.aba = b.dataset.aba;
    state.sortKey = '';
    state.sortDir = 'desc';
    renderShellFiltros();
    carregar(false);
  }));

  root.querySelector('#s-liga').addEventListener('change', ev => {
    state.campeonato_id = ev.target.value;
    state.temporada = '';
    renderShellFiltros();
    carregar(false);
  });
  root.querySelector('#s-temp').addEventListener('change', ev => { state.temporada = ev.target.value; carregar(false); });
  root.querySelector('#s-pos')?.addEventListener('change', ev => { state.posicao = ev.target.value; carregar(false); });
  root.querySelector('#s-min')?.addEventListener('change', ev => { state.min_minutos = ev.target.value; carregar(false); });
  root.querySelector('#s-u23')?.addEventListener('click', () => {
    state.so_sub23 = !state.so_sub23;
    const btn = root.querySelector('#s-u23');
    btn.classList.toggle('active', state.so_sub23);
    btn.textContent = state.so_sub23 ? '✓ Apenas Sub-23' : 'Todos (filtrar Sub-23)';
    carregar(false);
  });

  const bindDebounced = (sel, prop) => {
    const el = root.querySelector(sel);
    if (!el) return;
    let timer;
    el.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        state[prop] = el.value.trim();
        carregar(false);
      }, 240);
    });
  };
  bindDebounced('#s-busca-jog', 'busca_jogador');
  bindDebounced('#s-busca-cl-at', 'busca_clube_atleta');
  bindDebounced('#s-clube-busca', 'busca_clube');
  bindDebounced('#s-clube-pais', 'pais_clube');
  bindDebounced('#s-tec-nome', 'busca_tecnico');
  bindDebounced('#s-tec-clube', 'busca_clube_tec');
  bindDebounced('#s-tec-nac', 'nacionalidade_tec');
}

async function carregar(rebuildShell = true) {
  const mySeq = ++reqSeq;
  try {
    if (!ligasCache.length) {
      const rl = await fetch('/api/ligas');
      ligasCache = (await rl.json()).ligas || [];
      paisesCache = [...new Set(ligasCache.map(l => l.pais).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
    }
    if (rebuildShell) renderShellFiltros();

    const slot = root.querySelector('#sm-stats-table-slot');
    if (slot) {
      slot.innerHTML = '<div class="loading df-loading-state" style="padding:36px;border-radius:12px;text-align:center;">Atualizando dados…</div>';
    }

    const p = new URLSearchParams();
    if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
    if (state.temporada) p.set('temporada', state.temporada);

    let payload;
    if (state.aba === 'atletas') {
      if (state.so_sub23) p.set('idade_max', '23');
      else p.set('todas_idades', 'true');
      if (state.posicao) p.set('posicao', state.posicao);
      if (state.busca_jogador) p.set('busca_jogador', state.busca_jogador);
      if (state.busca_clube_atleta) p.set('busca_clube', state.busca_clube_atleta);
      p.set('min_minutos', state.min_minutos);
      p.set('limite', '250');
      const ordMap = { ofensivo: 'ga_p90', criacao: 'assistencias_p90', progressao: 'score_atual', defesa: 'score_atual', fisico: 'score_atual' };
      p.set('ordenar', ordMap[state.bloco] || 'rating');
      payload = await (await fetch(`/api/talentos?${p}`)).json();
    } else if (state.aba === 'clubes') {
      if (state.busca_clube) p.set('busca', state.busca_clube);
      if (state.pais_clube) p.set('pais', state.pais_clube);
      payload = await (await fetch(`/api/clubes?${p}`)).json();
      if (payload.paises?.length) {
        paisesCache = [...new Set([...paisesCache, ...payload.paises])].sort((a, b) => a.localeCompare(b, 'pt-BR'));
        const dl = root.querySelector('#dl-paises-clubes');
        if (dl) dl.innerHTML = paisesCache.map(x => `<option value="${esc(x)}"></option>`).join('');
      }
    } else {
      if (state.busca_tecnico) p.set('busca_tecnico', state.busca_tecnico);
      if (state.busca_clube_tec) p.set('busca_clube', state.busca_clube_tec);
      if (state.nacionalidade_tec) p.set('nacionalidade', state.nacionalidade_tec);
      payload = await (await fetch(`/api/stats/tecnicos?${p}`)).json();
    }

    if (mySeq !== reqSeq) return;
    lastPayload = payload;
    renderTabelaAtual();
  } catch (err) {
    if (mySeq !== reqSeq) return;
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar estatísticas</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar(true);
