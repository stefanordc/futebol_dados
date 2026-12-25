/* Futebol em Dados — Campeonatos & Divisões */
import { esc, fmtInt, fmtDate, logoLiga } from './ui.js';

const root = document.getElementById('conteudo');

(async () => {
  try {
    const res = await fetch('/api/ligas');
    const data = await res.json();
    const ligas = data.ligas || [];

    root.innerHTML = `
      <section class="df-intro">
        <div>
          <div class="df-eyebrow"><span class="df-live-indicator"></span> COMPETIÇÕES NO BIGQUERY</div>
          <h1>Campeonatos & Divisões</h1>
          <p>Competições ativas na base, temporadas coletadas e volume de jovens talentos monitorados.</p>
        </div>
        <div class="df-intro-tag">${ligas.length} campeonato(s)</div>
      </section>

      ${!ligas.length ? '<div class="df-empty"><h3>Nenhum campeonato encontrado</h3></div>' : `
        <section class="sm-cards-grid">
          ${ligas.map(l => `
            <a class="sm-entity-card" href="/liga/${l.id_campeonato}">
              <div style="display:flex;align-items:center;gap:14px;">
                ${logoLiga(l.url_logo, l.campeonato, 'lg')}
                <div style="min-width:0;flex:1;">
                  <div style="display:flex;gap:6px;align-items:center;margin-bottom:4px;">
                    <span class="df-count">${l.divisao}ª Divisão</span>
                    <span class="df-muted" style="font-size:11px;">${esc(l.continente || '')}</span>
                  </div>
                  <h2 style="margin:0;font-size:18px;">${esc(l.campeonato)}</h2>
                  <div class="df-muted" style="font-size:12px;">${esc(l.pais || '')}</div>
                </div>
              </div>

              <div class="sm-talent-scores">
                <div class="sm-mini-kpi"><span>Jogos</span><strong>${fmtInt(l.total_jogos)}</strong></div>
                <div class="sm-mini-kpi"><span>Atletas</span><strong>${fmtInt(l.total_atletas)}</strong></div>
                <div class="sm-mini-kpi"><span>Sub-23</span><strong style="color:var(--df-win)">${fmtInt(l.atletas_sub23)}</strong></div>
              </div>

              <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;color:var(--df-muted);border-top:1px solid var(--df-border-soft);padding-top:10px;">
                <span>Temporadas: <strong style="color:var(--df-secondary)">${(l.temporadas || []).join(', ') || '—'}</strong></span>
                <span>Até ${fmtDate(l.ultimo_jogo)}</span>
              </div>
            </a>`).join('')}
        </section>
      `}
    `;
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar campeonatos</h3><p>${esc(err.message)}</p></div>`;
  }
})();