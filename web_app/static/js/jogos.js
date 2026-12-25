/* Futebol em Dados — Central de Partidas */
import { esc, fmtDate, escudoClube, logoLiga } from './ui.js';

const root = document.getElementById('conteudo');
const state = { campeonato_id: '', temporada: '', busca: '' };
let ligasCache = [];

function render(data) {
  if (!ligasCache.length) ligasCache = data.ligas || [];
  const ligaSel = ligasCache.find(l => String(l.id_campeonato) === String(state.campeonato_id));
  const temps = ligaSel ? (ligaSel.temporadas || []) : [...new Set(ligasCache.flatMap(l => l.temporadas || []))].sort().reverse();

  // Agrupar jogos por data + campeonato
  const grupos = [];
  const map = new Map();
  for (const j of (data.jogos || [])) {
    const k = `${j.data_partida}|${j.id_campeonato}|${j.temporada}`;
    if (!map.has(k)) {
      const g = { data: j.data_partida, id_campeonato: j.id_campeonato, campeonato: j.campeonato, pais: j.pais, divisao: j.divisao, temporada: j.temporada, logo: j.logo_liga, jogos: [] };
      map.set(k, g);
      grupos.push(g);
    }
    map.get(k).jogos.push(j);
  }

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> CENTRAL DE PARTIDAS</div>
        <h1>Jogos & Análises de Campo</h1>
        <p>Clique em qualquer partida para abrir estatísticas coletivas, mapa de finalizações e atuação individual dos atletas.</p>
      </div>
      <div class="df-intro-tag">${data.total} partida(s) listadas</div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field">
        <label for="j-liga">Campeonato</label>
        <select id="j-liga">
          <option value="">Todos</option>
          ${ligasCache.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${esc(l.pais)} · ${l.divisao}ª Div.)</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="j-temp">Temporada</label>
        <select id="j-temp">
          <option value="">Todas</option>
          ${temps.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field sm-field-grow">
        <label for="j-busca">Buscar clube ou campeonato</label>
        <input id="j-busca" type="search" value="${esc(state.busca)}" placeholder="Ex: Palmeiras, Flamengo, Galatasaray...">
      </div>
    </section>

    ${!grupos.length ? '<div class="df-empty"><h3>Nenhuma partida encontrada</h3><p>Ajuste os filtros acima.</p></div>' : grupos.map(g => `
      <section class="sm-card" style="padding:0;overflow:hidden;margin-bottom:14px;">
        <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 16px;background:var(--df-raised);border-bottom:1px solid var(--df-border-soft);">
          <a href="/liga/${g.id_campeonato}" class="sm-cell-club">
            ${logoLiga(g.logo, g.campeonato, 'sm')}
            <span>${esc(g.campeonato)}</span>
            <span class="df-muted" style="font-weight:500;">· ${esc(g.pais)} · ${g.divisao}ª Div. · ${esc(g.temporada)}</span>
          </a>
          <span class="df-count">${fmtDate(g.data)}</span>
        </div>
        ${g.jogos.map(j => `
          <a class="sm-match-card" href="/jogo/${j.id_jogo}">
            <span class="df-muted sm-hide-sm" style="font-size:11px;">${esc(j.fase_rodada || j.hora_brasilia || '')}</span>
            <span class="sm-team-r"><span>${esc(j.mandante)}</span>${escudoClube(j.escudo_mandante, j.mandante, 'sm')}</span>
            <span class="sm-score-pill">${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</span>
            <span class="sm-team-l">${escudoClube(j.escudo_visitante, j.visitante, 'sm')}<span>${esc(j.visitante)}</span></span>
            <span class="df-muted sm-hide-sm" style="font-size:11px;text-align:right;">Raio-X →</span>
          </a>`).join('')}
      </section>
    `).join('')}
  `;

  root.querySelector('#j-liga').addEventListener('change', ev => { state.campeonato_id = ev.target.value; state.temporada = ''; carregar(); });
  root.querySelector('#j-temp').addEventListener('change', ev => { state.temporada = ev.target.value; carregar(); });
  let t;
  const inp = root.querySelector('#j-busca');
  inp.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { state.busca = inp.value.trim(); carregar(); }, 260); });
}

async function carregar() {
  try {
    const p = new URLSearchParams({ limite: '100' });
    if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
    if (state.temporada) p.set('temporada', state.temporada);
    if (state.busca) p.set('busca', state.busca);
    const res = await fetch(`/api/jogos?${p}`);
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar jogos</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();