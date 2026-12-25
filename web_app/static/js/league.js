/* Futebol em Dados — Página da Liga (Classificação, Artilharia & Melhores Sub-23) */
import {
  esc, fmtNum, fmtInt, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade
} from './ui.js';

const root = document.getElementById('conteudo');
const idCamp = Number(location.pathname.split('/').filter(Boolean).pop());
let tempAtiva = new URLSearchParams(location.search).get('temporada') || '';

function render(data) {
  const l = data.liga;
  document.title = `${l.campeonato} (${data.temporada || ''}) | Futebol em Dados`;
  const temps = l.temporadas || [];

  root.innerHTML = `
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        ${logoLiga(l.url_logo, l.campeonato, 'xl')}
        <div class="sm-hero-title">
          <div style="display:flex;gap:8px;margin-bottom:4px;">
            <span class="df-count">${l.divisao}ª Divisão</span>
            <span class="df-count">${esc(l.pais)} · ${esc(l.continente || '')}</span>
          </div>
          <h1>${esc(l.campeonato)}</h1>
          <div class="sm-hero-sub">
            <span>${fmtInt(l.total_jogos)} jogos na base · ${fmtInt(l.atletas_sub23)} jovens Sub-23 monitorados</span>
          </div>
        </div>
      </div>

      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
        ${temps.map(t => `<button type="button" class="df-pill ${data.temporada === t ? 'active' : ''}" data-temp="${esc(t)}">${esc(t)}</button>`).join('')}
      </div>
    </section>

    <section class="sm-card" style="margin-bottom:16px;">
      <div class="sm-card-head">
        <div><h2>Classificação & Aproveitamento da Base (${esc(data.temporada || '')})</h2><small>Pontos, desempenho coletivo, média de idade e % de minutos dados a atletas Sub-23</small></div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>#</th><th>Clube</th><th>Pts</th><th>J</th><th>V</th><th>E</th><th>D</th><th>GP</th><th>GC</th><th>SG</th><th>xG</th><th>Posse</th><th>Rating</th><th>Idade Méd.</th><th>Min Sub-23</th></tr></thead>
          <tbody>
            ${(data.classificacao || []).map(c => `
              <tr>
                <td class="df-muted"><strong>${c.posicao_tabela}</strong></td>
                <td>
                  <a class="sm-cell-club" href="/clube/${c.id_clube}?temporada=${encodeURIComponent(data.temporada || '')}">
                    ${escudoClube(c.url_escudo, c.clube, 'sm')}
                    <span>${esc(c.clube)}</span>
                  </a>
                </td>
                <td><strong style="font-size:14px;color:var(--df-orange)">${c.pontos}</strong></td>
                <td>${c.jogos}</td>
                <td>${c.vitorias}</td>
                <td>${c.empates}</td>
                <td>${c.derrotas}</td>
                <td>${c.gols_pro}</td>
                <td>${c.gols_contra}</td>
                <td>${c.saldo_gols > 0 ? `+${c.saldo_gols}` : c.saldo_gols}</td>
                <td>${fmtNum(c.xg_pro, 1)}</td>
                <td>${c.posse_media != null ? `${fmtNum(c.posse_media, 1)}%` : '—'}</td>
                <td><span class="sm-rate ${ratingClass(c.rating_medio)}">${fmtNum(c.rating_medio, 2)}</span></td>
                <td>${c.idade_media ? `${fmtNum(c.idade_media, 1)}a` : '—'}</td>
                <td>
                  <span class="sm-bar-track" style="width:55px;"><span class="sm-bar-fill" style="width:${Math.min(100, c.pct_min_sub23 || 0)}%;background:var(--df-win)"></span></span>
                  <strong style="color:var(--df-win)">${c.pct_min_sub23 != null ? `${fmtNum(c.pct_min_sub23, 1)}%` : '—'}</strong>
                </td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>
    </section>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div><h2>Melhores Jovens Sub-23 da Liga</h2><small>Ordenados pelo Índice de Projeção de Carreira</small></div>
        </div>
        ${!data.destaques_sub23?.length ? '<div class="df-muted">Sem atletas Sub-23 com 180+ minutos nesta temporada.</div>' : `
          <div style="display:grid;gap:9px;">
            ${data.destaques_sub23.map(a => `
              <a href="/jogador/${a.id_jogador}" style="display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border-soft);">
                <div class="sm-photo-badge">
                  ${avatarJogador(a.url_foto, a.nome_jogador, 'sm')}
                  <img class="sm-crest-pin" style="width:18px;height:18px;" src="${esc(a.url_escudo || '')}" alt="${esc(a.clube)}">
                </div>
                <div style="flex:1;min-width:0;">
                  <strong style="display:block;font-size:13px;">${esc(a.nome_jogador)}</strong>
                  <small style="color:var(--df-muted);font-size:11px;">${esc(a.clube)} · ${esc(a.posicao)} · ${badgeIdade(a.idade)}</small>
                </div>
                <div style="text-align:right;">
                  <div style="font-size:13px;font-weight:900;color:${a.tier?.cor || '#4ad7a0'}">Pot ${fmtNum(a.potencial, 1)}</div>
                  <div style="font-size:11px;color:var(--df-muted);">Rat ${fmtNum(a.rating, 2)} · ${a.gols}G ${a.assistencias}A</div>
                </div>
              </a>`).join('')}
          </div>
        `}
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div><h2>Artilharia (${esc(data.temporada || '')})</h2><small>Principais goleadores da temporada</small></div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Atleta</th><th>Clube</th><th>Gols</th><th>Assist.</th><th>xG</th><th>Rating</th></tr></thead>
            <tbody>
              ${(data.artilheiros || []).map(a => `
                <tr>
                  <td>
                    <a class="sm-cell-player" href="/jogador/${a.id_jogador}">
                      ${avatarJogador(a.url_foto, a.nome_jogador, 'xs')}
                      <div><strong>${esc(a.nome_jogador)}</strong><small>${esc(a.posicao || '')}${a.idade != null ? ` · ${Math.floor(a.idade)}a` : ''}</small></div>
                    </a>
                  </td>
                  <td><a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'xs')} ${esc(a.clube)}</a></td>
                  <td><strong style="font-size:14px;">${a.gols}</strong></td>
                  <td>${a.assistencias}</td>
                  <td>${fmtNum(a.xg, 2)}</td>
                  <td><span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span></td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <section class="sm-card">
      <div class="sm-card-head"><div><h2>Últimas Partidas</h2><small>${esc(l.campeonato)} ${esc(data.temporada || '')}</small></div></div>
      ${(data.ultimos_jogos || []).map(j => `
        <a class="sm-match-card" href="/jogo/${j.id_jogo}">
          <span class="df-muted sm-hide-sm" style="font-size:11px;">${fmtDate(j.data_partida)}</span>
          <span class="sm-team-r"><span>${esc(j.mandante)}</span>${escudoClube(j.escudo_mandante, j.mandante, 'sm')}</span>
          <span class="sm-score-pill">${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</span>
          <span class="sm-team-l">${escudoClube(j.escudo_visitante, j.visitante, 'sm')}<span>${esc(j.visitante)}</span></span>
          <span class="df-muted sm-hide-sm" style="font-size:11px;text-align:right;">${esc(j.fase_rodada || '')}</span>
        </a>`).join('')}
    </section>
  `;

  root.querySelectorAll('[data-temp]').forEach(btn => btn.addEventListener('click', () => {
    tempAtiva = btn.dataset.temp;
    carregar();
  }));
}

async function carregar() {
  try {
    const q = tempAtiva ? `?temporada=${encodeURIComponent(tempAtiva)}` : '';
    const res = await fetch(`/api/liga/${idCamp}${q}`);
    if (!res.ok) throw new Error('Campeonato não encontrado.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar liga</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
