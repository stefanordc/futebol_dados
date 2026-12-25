/* Futebol em Dados — Clubes & Índice de Oportunidade Sub-23 */
import { esc, fmtNum, ratingClass, escudoClube } from './ui.js';

const root = document.getElementById('conteudo');
const state = { campeonato_id: '', temporada: '', busca: '' };
let ligasCache = [];

function render(data) {
  if (!ligasCache.length) ligasCache = data.ligas || [];
  const ligaSel = ligasCache.find(l => String(l.id_campeonato) === String(state.campeonato_id));
  const temps = ligaSel ? (ligaSel.temporadas || []) : [...new Set(ligasCache.flatMap(l => l.temporadas || []))].sort().reverse();

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> CLUBES & DESENVOLVIMENTO DE BASE</div>
        <h1>Clubes & Aproveitamento de Jovens</h1>
        <p>Desempenho coletivo, intensidade física e quanto espaço cada clube oferece a atletas Sub-23.</p>
      </div>
      <div class="df-intro-tag">${data.total} clube(s)</div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field">
        <label for="c-liga">Campeonato</label>
        <select id="c-liga">
          <option value="">Todos</option>
          ${ligasCache.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${esc(l.pais)} · ${l.divisao}ª Div.)</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="c-temp">Temporada</label>
        <select id="c-temp">
          <option value="">Todas</option>
          ${temps.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field sm-field-grow">
        <label for="c-busca">Buscar clube</label>
        <input id="c-busca" type="search" value="${esc(state.busca)}" placeholder="Nome do clube...">
      </div>
    </section>

    <section class="sm-cards-grid">
      ${(data.clubes || []).map(c => `
        <a class="sm-entity-card" href="/clube/${c.id_clube}">
          <div style="display:flex;align-items:center;gap:14px;">
            ${escudoClube(c.url_escudo, c.clube, 'lg')}
            <div style="min-width:0;flex:1;">
              <h3 style="margin:0 0 3px;font-size:17px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(c.clube)}</h3>
              <div class="df-muted" style="font-size:12px;">${esc(c.campeonato || '')} · ${esc(c.pais || '')} · ${c.divisao || 1}ª Div.</div>
            </div>
            <span class="sm-rate ${ratingClass(c.rating_medio)}">${fmtNum(c.rating_medio, 2)}</span>
          </div>

          <div class="sm-talent-scores">
            <div class="sm-mini-kpi"><span>Idade Méd.</span><strong>${c.idade_media ? `${fmtNum(c.idade_media, 1)}a` : '—'}</strong></div>
            <div class="sm-mini-kpi"><span>Min Sub-23</span><strong style="color:var(--df-win)">${c.pct_min_sub23 != null ? `${fmtNum(c.pct_min_sub23, 0)}%` : '—'}</strong></div>
            <div class="sm-mini-kpi"><span>xG / jogo</span><strong>${fmtNum(c.xg_jogo, 2)}</strong></div>
          </div>

          <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--df-muted);border-top:1px solid var(--df-border-soft);padding-top:10px;">
            <span>${c.sub23_usados || 0} jovens Sub-23 utilizados (${c.elenco_usado || 0} total)</span>
            <span>${c.jogos} jogos</span>
          </div>
        </a>`).join('')}
    </section>
  `;

  root.querySelector('#c-liga').addEventListener('change', ev => { state.campeonato_id = ev.target.value; state.temporada = ''; carregar(); });
  root.querySelector('#c-temp').addEventListener('change', ev => { state.temporada = ev.target.value; carregar(); });
  let t;
  const inp = root.querySelector('#c-busca');
  inp.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { state.busca = inp.value.trim(); carregar(); }, 260); });
}

async function carregar() {
  try {
    const p = new URLSearchParams();
    if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
    if (state.temporada) p.set('temporada', state.temporada);
    if (state.busca) p.set('busca', state.busca);
    const res = await fetch(`/api/clubes?${p}`);
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar clubes</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
