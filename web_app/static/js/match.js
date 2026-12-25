/* Futebol em Dados — Raio-X da Partida */
import {
  esc, fmtNum, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade,
  svgShotmapSofascore, legendaShotmap
} from './ui.js';

const root = document.getElementById('conteudo');
const idJogo = Number(location.pathname.split('/').filter(Boolean).pop());
let periodoAtivo = 'Completo';
let filtroShot = 'todos';

const STATS_SHOW = [
  ['rating', 'Rating Médio', 2],
  ['posse_bola_pct', 'Posse de Bola (%)', 0],
  ['xg', 'Gols Esperados (xG)', 2],
  ['xgot', 'xG no Gol (xGOT)', 2],
  ['total_finalizacoes', 'Finalizações Totais', 0],
  ['finalizacoes_no_gol', 'Finalizações no Gol', 0],
  ['grandes_chances_criadas', 'Grandes Chances', 0],
  ['total_passes', 'Passes Totais', 0],
  ['passes_certos', 'Passes Certos', 0],
  ['passes_terco_final_certos', 'Passes Certos Terço Final', 0],
  ['dribles_certos', 'Dribles Certos', 0],
  ['desarmes', 'Desarmes', 0],
  ['interceptacoes', 'Interceptações', 0],
  ['recuperacoes_bola', 'Recuperações de Bola', 0],
  ['cortes', 'Cortes', 0],
  ['escanteios', 'Escanteios', 0],
  ['faltas_cometidas', 'Faltas Cometidas', 0],
  ['distancia_percorrida_km', 'Distância Percorrida (km)', 1],
  ['sprints', 'Sprints', 0],
];

function renderTabelaTime(titulo, escudo, jogadores) {
  return `
    <section class="sm-card">
      <div class="sm-card-head">
        <div class="sm-cell-club" style="font-size:16px;">${escudoClube(escudo, titulo, 'md')} <span>${esc(titulo)}</span></div>
        <span class="df-count">${jogadores.length} atletas em campo</span>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Atleta</th><th>Pos</th><th>Idade</th><th>Min</th><th>Rating</th><th>G</th><th>A</th><th>xG</th><th>Passes</th><th>Drib.</th><th>Des.</th><th>km</th></tr></thead>
          <tbody>
            ${jogadores.map(j => `
              <tr>
                <td>
                  <a class="sm-cell-player" href="/jogador/${j.id_jogador}">
                    ${avatarJogador(j.url_foto, j.nome_jogador, 'xs')}
                    <div>
                      <strong>${esc(j.nome_jogador)} ${j.capitao === 'Sim' ? '<span style="color:var(--df-draw)">©</span>' : ''}</strong>
                      <small>${j.titular === 'Sim' ? 'Titular' : 'Reserva'}${j.potencial ? ` · Pot ${fmtNum(j.potencial, 1)}` : ''}</small>
                    </div>
                  </a>
                </td>
                <td class="df-muted">${esc((j.posicao || '').slice(0, 3))}</td>
                <td>${badgeIdade(j.idade_na_partida)}</td>
                <td>${j.minutos_jogados}'</td>
                <td><span class="sm-rate ${ratingClass(j.rating)}">${fmtNum(j.rating, 2)}</span></td>
                <td><strong>${j.gols}</strong></td>
                <td>${j.assistencias}</td>
                <td>${fmtNum(j.xg, 2)}</td>
                <td>${j.passes_certos}/${j.total_passes}</td>
                <td>${j.dribles_certos}</td>
                <td>${j.desarmes}</td>
                <td>${j.distancia_km != null ? fmtNum(j.distancia_km, 1) : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>
    </section>`;
}

function render(data) {
  const j = data.jogo;
  document.title = `${j.mandante} ${j.gols_mandante ?? ''}×${j.gols_visitante ?? ''} ${j.visitante} | Futebol em Dados`;

  const periodos = [...new Set((data.coletivas || []).map(c => c.periodo).filter(Boolean))];
  if (periodos.length && !periodos.includes(periodoAtivo)) periodoAtivo = periodos[0];

  const colCasa = (data.coletivas || []).find(c => c.periodo === periodoAtivo && c.mando === 'Casa') || {};
  const colFora = (data.coletivas || []).find(c => c.periodo === periodoAtivo && c.mando === 'Fora') || {};

  const tecCasa = (data.tecnicos || []).find(t => t.mando === 'Casa');
  const tecFora = (data.tecnicos || []).find(t => t.mando === 'Fora');

  const jogCasa = (data.jogadores || []).filter(p => p.mando === 'Casa');
  const jogFora = (data.jogadores || []).filter(p => p.mando === 'Fora');

  const sub23Destaque = (data.jogadores || [])
    .filter(p => p.idade_na_partida != null && p.idade_na_partida <= 23.0 && p.rating != null)
    .sort((a, b) => Number(b.rating) - Number(a.rating))
    .slice(0, 4);

  const finsFiltradas = (data.finalizacoes || []).filter(f =>
    filtroShot === 'todos' ? true : f.mando === filtroShot
  );

  root.innerHTML = `
    <section class="match-hero" style="margin-bottom:18px;text-align:center;">
      <div style="display:flex;justify-content:center;align-items:center;gap:8px;margin-bottom:14px;font-size:13px;color:var(--df-muted);">
        <a href="/liga/${j.id_campeonato}" class="sm-cell-club">${logoLiga(j.logo_liga, j.campeonato, 'xs')} ${esc(j.campeonato)} (${esc(j.pais)} · ${j.divisao || 1}ª Div.)</a>
        <span>· ${esc(j.temporada)} · ${esc(j.fase_rodada || '')} · ${fmtDate(j.data_partida)} ${esc(j.hora_brasilia || '')}</span>
      </div>

      <div style="display:grid;grid-template-columns:1fr auto 1fr;gap:20px;align-items:center;max-width:780px;margin:0 auto;">
        <a href="/clube/${j.id_mandante}" style="display:grid;justify-items:center;gap:8px;">
          ${escudoClube(j.escudo_mandante, j.mandante, 'xl')}
          <strong style="font-size:18px;">${esc(j.mandante)}</strong>
          ${j.formacao_mandante ? `<span class="df-count">${esc(j.formacao_mandante)}</span>` : ''}
        </a>

        <div>
          <div class="score-big">${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</div>
          ${j.gols_mandante_1t != null ? `<div class="df-muted" style="font-size:12px;">1T: ${j.gols_mandante_1t}–${j.gols_visitante_1t} · 2T: ${j.gols_mandante_2t ?? 0}–${j.gols_visitante_2t ?? 0}</div>` : ''}
        </div>

        <a href="/clube/${j.id_visitante}" style="display:grid;justify-items:center;gap:8px;">
          ${escudoClube(j.escudo_visitante, j.visitante, 'xl')}
          <strong style="font-size:18px;">${esc(j.visitante)}</strong>
          ${j.formacao_visitante ? `<span class="df-count">${esc(j.formacao_visitante)}</span>` : ''}
        </a>
      </div>

      <div style="margin-top:16px;display:flex;justify-content:center;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--df-muted);">
        ${j.estadio ? `<span>Estádio: <strong style="color:var(--df-secondary)">${esc(j.estadio)}</strong></span>` : ''}
        ${j.arbitro ? `<span>Árbitro: <strong style="color:var(--df-secondary)">${esc(j.arbitro)}</strong></span>` : ''}
        ${tecCasa ? `<span style="display:inline-flex;align-items:center;gap:6px;">${avatarJogador(tecCasa.url_foto, tecCasa.nome_tecnico, 'xs')} ${esc(tecCasa.nome_tecnico)}</span>` : ''}
        ${tecFora ? `<span style="display:inline-flex;align-items:center;gap:6px;">${avatarJogador(tecFora.url_foto, tecFora.nome_tecnico, 'xs')} ${esc(tecFora.nome_tecnico)}</span>` : ''}
      </div>
    </section>

    ${sub23Destaque.length ? `
      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div><h2>Jovens em Destaque na Partida (Sub-23)</h2><small>Melhores avaliações individuais entre atletas de até 23 anos neste jogo</small></div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;">
          ${sub23Destaque.map(p => `
            <a href="/jogador/${p.id_jogador}" style="display:flex;align-items:center;gap:12px;padding:12px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border-soft);">
              <div class="sm-photo-badge">
                ${avatarJogador(p.url_foto, p.nome_jogador, 'md')}
                <img class="sm-crest-pin" style="width:20px;height:20px;" src="${esc(p.url_escudo || '')}" alt="${esc(p.clube)}">
              </div>
              <div style="min-width:0;flex:1;">
                <strong style="display:block;font-size:13px;">${esc(p.nome_jogador)}</strong>
                <div style="font-size:11px;color:var(--df-muted);">${badgeIdade(p.idade_na_partida)} · ${p.gols}G ${p.assistencias}A</div>
              </div>
              <span class="sm-rate ${ratingClass(p.rating)}">${fmtNum(p.rating, 2)}</span>
            </a>`).join('')}
        </div>
      </section>
    ` : ''}

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <h2>Estatísticas Coletivas</h2>
          <div style="display:flex;gap:5px;">
            ${periodos.map(p => `<button type="button" class="df-pill ${periodoAtivo === p ? 'active' : ''}" data-per="${esc(p)}">${esc(p === '1' ? '1º Tempo' : p === '2' ? '2º Tempo' : p)}</button>`).join('')}
          </div>
        </div>
        ${STATS_SHOW.filter(([k]) => colCasa[k] != null || colFora[k] != null).map(([k, lbl, d]) => {
          const a = Number(colCasa[k] ?? 0), b = Number(colFora[k] ?? 0);
          const tot = Math.max(a + b, 0.01);
          return `
            <div class="sm-cmp-bar-row">
              <div class="sm-cmp-val-l" style="color:${a >= b ? '#ff762e' : 'var(--df-secondary)'}">${colCasa[k] == null ? '—' : fmtNum(a, d)}</div>
              <div class="sm-cmp-bar-left"><div style="width:${(a / tot) * 100}%;background:#ff762e;border-radius:999px;"></div></div>
              <div class="sm-cmp-label">${esc(lbl)}</div>
              <div class="sm-cmp-bar-right"><div style="width:${(b / tot) * 100}%;background:#75bef5;border-radius:999px;"></div></div>
              <div class="sm-cmp-val-r" style="color:${b >= a ? '#75bef5' : 'var(--df-secondary)'}">${colFora[k] == null ? '—' : fmtNum(b, d)}</div>
            </div>`;
        }).join('')}
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div><h2>Mapa de Finalizações</h2><small>${finsFiltradas.length} finalizações</small></div>
          <div style="display:flex;gap:5px;">
            ${[['todos', 'Ambos'], ['Casa', j.mandante], ['Fora', j.visitante]].map(([v, l]) =>
              `<button type="button" class="df-pill ${filtroShot === v ? 'active' : ''}" data-shot="${esc(v)}">${esc(l)}</button>`
            ).join('')}
          </div>
        </div>
        ${finsFiltradas.length ? `${svgShotmapSofascore(finsFiltradas)}${legendaShotmap()}` : '<div class="df-empty"><p>Sem mapa de finalizações para esta partida.</p></div>'}
      </section>
    </div>

    <div class="sm-grid-2">
      ${renderTabelaTime(j.mandante, j.escudo_mandante, jogCasa)}
      ${renderTabelaTime(j.visitante, j.escudo_visitante, jogFora)}
    </div>
  `;

  root.querySelectorAll('[data-per]').forEach(btn => btn.addEventListener('click', () => { periodoAtivo = btn.dataset.per; render(data); }));
  root.querySelectorAll('[data-shot]').forEach(btn => btn.addEventListener('click', () => { filtroShot = btn.dataset.shot; render(data); }));
}

(async () => {
  try {
    const res = await fetch(`/api/jogo/${idJogo}`);
    if (!res.ok) throw new Error('Partida não encontrada no BigQuery.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar partida</h3><p>${esc(err.message)}</p></div>`;
  }
})();
