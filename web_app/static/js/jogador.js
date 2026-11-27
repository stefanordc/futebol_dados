/* ScoutMatch — Dossiê Completo do Atleta & Projeção de Carreira */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade, badgeTendencia,
  svgRadar, svgCurvaProjecao, svgShotmapSofascore, legendaShotmap, montarEditorNome
} from './ui.js';

const root = document.getElementById('conteudo');
const idJogador = Number(location.pathname.split('/').filter(Boolean).pop());
let temporadaAtiva = new URLSearchParams(location.search).get('temporada') || '';

function metricTile(label, val, sub = '') {
  return `<div class="sm-metric-tile"><span>${esc(label)}</span><strong>${val}</strong>${sub ? `<small>${esc(sub)}</small>` : ''}</div>`;
}

function render(data) {
  const a = data.perfil;
  document.title = `${a.nome_jogador} | ScoutMatch`;
  const corTier = a.tier?.cor || '#4ad7a0';
  const radarAxes = a.radar.map(r => r.label);
  const radarVals = a.radar.map(r => r.valor);
  const p90 = a.p90 || {};
  const fins = data.finalizacoes || [];
  const golsShot = fins.filter(f => f.desfecho === 'Gol').length;
  const xgShot = fins.reduce((s, f) => s + Number(f.xg || 0), 0);

  root.innerHTML = `
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        <div class="sm-photo-badge">
          ${avatarJogador(a.url_foto, a.nome_jogador, 'xl')}
          <img class="sm-crest-pin" style="width:32px;height:32px;" src="${esc(a.url_escudo || '')}" alt="${esc(a.clube || '')}">
        </div>
        <div class="sm-hero-title">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:4px;">
            <span class="sm-tier-pill" style="color:${corTier}">${esc(a.tier?.label || '')}</span>
            <span class="df-count">${esc(a.arquetipo)}</span>
            ${badgeIdade(a.idade)}
          </div>
          <div id="sm-nome-jogador-slot"></div>
          <div class="sm-hero-sub">
            <a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'sm')} ${esc(a.clube || '—')}</a>
            <span>·</span>
            <a class="sm-cell-club" href="/liga/${a.id_campeonato}">${logoLiga(a.url_liga, a.campeonato, 'xs')} ${esc(a.campeonato || '')} (${a.divisao}ª Div.)</a>
            <span>·</span>
            <span>${esc(a.posicao)}</span>
            ${a.nacionalidade ? `<span>· ${esc(a.nacionalidade)}</span>` : ''}
            ${a.altura_cm ? `<span>· ${a.altura_cm} cm</span>` : ''}
            ${a.data_nascimento ? `<span>· Nasc. ${fmtDate(a.data_nascimento)}</span>` : ''}
            ${a.valor_mercado ? `<span>· Mercado: <strong>${fmtMoney(a.valor_mercado, a.moeda_mercado)}</strong></span>` : ''}
          </div>
          <div style="margin-top:10px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            ${badgeTendencia(a.tendencia, a.delta_rating)}
            <a class="df-secondary-btn" style="min-height:34px;padding:6px 12px;font-size:12px;" href="/comparar?a=${a.id_jogador}">Comparar com outro atleta</a>
          </div>
        </div>
      </div>

      <div class="sm-hero-gauges">
        <div class="sm-gauge-box">
          <span>Score Atual</span>
          <strong>${fmtNum(a.score_atual, 1)}</strong>
          <small>Confiança ${fmtInt(a.confianca_amostra)}%</small>
        </div>
        <div class="sm-gauge-box" style="border-color:${corTier}">
          <span>Teto Projetado</span>
          <strong style="color:${corTier}">${fmtNum(a.potencial, 1)}</strong>
          <small>+${fmtNum(a.margem_evolucao, 1)} pts de margem</small>
        </div>
        <div class="sm-gauge-box">
          <span>Rating Médio</span>
          <strong class="${ratingClass(a.rating)}" style="background:none;padding:0;font-size:30px;">${fmtNum(a.rating, 2)}</strong>
          <small>${a.jogos} jogos · ${fmtInt(a.minutos)}'</small>
        </div>
      </div>
    </section>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Projeção de Carreira (Curva Etária)</h2>
            <small>Evolução esperada do score (0–100) da idade atual até o auge competitivo</small>
          </div>
          <span class="df-count">Pico estimado: ${a.posicao === 'Goleiro' ? '27–28a' : '25–26a'}</span>
        </div>
        ${svgCurvaProjecao(a.curva_projecao, corTier)}
        <div style="display:flex;gap:16px;flex-wrap:wrap;justify-content:center;font-size:11px;color:var(--df-muted);margin-top:6px;">
          <span><strong style="color:#ff762e">●</strong> Momento atual (${a.idade ?? '—'}a)</span>
          <span><strong style="color:${corTier}">━</strong> Curva esperada</span>
          <span><strong style="color:${corTier};opacity:.45">■</strong> Banda conservador ↔ teto</span>
        </div>
        <div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--df-border-soft);display:grid;gap:10px;">
          <div>
            <strong style="font-size:12px;color:var(--df-secondary);">Pontos Fortes (Percentis da Posição)</strong>
            <div class="sm-tags-row">
              ${a.pontos_fortes?.length ? a.pontos_fortes.map(p => `<span class="sm-tag-good">✓ ${esc(p)}</span>`).join('') : '<span class="df-muted">Perfil equilibrado sem extremos acima de 64</span>'}
            </div>
          </div>
          <div>
            <strong style="font-size:12px;color:var(--df-secondary);">Áreas de Desenvolvimento</strong>
            <div class="sm-tags-row">
              ${a.pontos_evoluir?.length ? a.pontos_evoluir.map(p => `<span class="sm-tag-warn">▲ ${esc(p)}</span>`).join('') : '<span class="sm-tag-good">Sem fragilidades críticas abaixo de 45</span>'}
            </div>
          </div>
        </div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Radar de Percentis (${esc(a.posicao)})</h2>
            <small>Escala rigorosa por posição (50 média · 80+ elite · 90+ nível mundial · ajustado por amostra)</small>
          </div>
        </div>
        ${svgRadar(radarAxes, [{ name: a.nome_jogador, values: radarVals, color: '#ff762e' }], 320)}
      </section>
    </div>

    <section class="sm-card" style="margin-bottom:16px;">
      <div class="sm-card-head">
        <div>
          <h2>Métricas de Desempenho (por 90 minutos & Totais)</h2>
          <small>Titular em ${a.jogos_titular}/${a.jogos} partidas (${fmtNum(a.pct_titular, 0)}%)</small>
        </div>
      </div>
      <div class="sm-metric-grid">
        ${metricTile('Gols / 90', fmtNum(p90.gols, 2), `${a.gols} gols totais`)}
        ${metricTile('xG / 90', fmtNum(p90.xg, 2), `${fmtNum(a.xg, 2)} xG total`)}
        ${metricTile('Assistências / 90', fmtNum(p90.assistencias, 2), `${a.assistencias} assist. totais`)}
        ${metricTile('xA / 90', fmtNum(p90.xa, 2), `${fmtNum(a.xa, 2)} xA total`)}
        ${metricTile('Passes Decisivos / 90', fmtNum(p90.passes_decisivos, 2), `${a.passes_decisivos} totais`)}
        ${metricTile('Passes Certos / 90', fmtNum(p90.passes_certos, 1), `${fmtNum(p90.acerto_passe_pct, 1)}% acerto`)}
        ${metricTile('Dribles Certos / 90', fmtNum(p90.dribles_certos, 2), `${a.dribles_certos} totais`)}
        ${metricTile('Conduções Prog. / 90', fmtNum(p90.conducoes_progressivas, 2), `${fmtNum(p90.progressao_m, 0)} m/90`)}
        ${metricTile('Desarmes / 90', fmtNum(p90.desarmes, 2), `${a.desarmes} totais`)}
        ${metricTile('Interceptações / 90', fmtNum(p90.interceptacoes, 2), `${a.interceptacoes} totais`)}
        ${metricTile('Recuperações / 90', fmtNum(p90.recuperacoes_bola, 2), `${a.recuperacoes_bola} totais`)}
        ${metricTile('Duelos Ganhos / 90', fmtNum(p90.duelos_ganhos, 2), `${fmtNum(p90.pct_duelos, 1)}% efic.`)}
        ${p90.distancia_km != null ? metricTile('Distância / 90', `${fmtNum(p90.distancia_km, 2)} km`, p90.sprints != null ? `${fmtNum(p90.sprints, 1)} sprints/90` : '') : ''}
        ${p90.vel_max_kmh != null ? metricTile('Velocidade Máx.', `${fmtNum(p90.vel_max_kmh, 1)} km/h`, 'Pico registrado') : ''}
        ${a.posicao === 'Goleiro' ? metricTile('Defesas / 90', fmtNum(p90.defesas, 2), `${a.defesas_goleiro} totais`) : ''}
        ${a.posicao === 'Goleiro' ? metricTile('Gols Evitados', fmtNum(a.gols_evitados, 2), `${fmtNum(p90.gols_evitados, 2)} / 90`) : ''}
      </div>
    </section>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Mapa de Finalizações</h2>
            <small>${fins.length} chutes registrados · ${golsShot} gols · ${fmtNum(xgShot, 2)} xG acumulado</small>
          </div>
        </div>
        ${fins.length ? `${svgShotmapSofascore(fins)}${legendaShotmap()}` : '<div class="df-empty"><p>Sem finalizações registradas no mapa para este filtro.</p></div>'}
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Atletas Similares (Scouting)</h2>
            <small>Perfis mais próximos na mesma posição (mínimo 18.000 minutos na base)</small>
          </div>
        </div>
        ${!data.similares?.length ? '<div class="df-muted">Nenhum atleta da posição atingiu 18.000 minutos na base ainda.</div>' : `
          <div style="display:grid;gap:10px;">
            ${data.similares.map(s => `
              <div style="display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border-soft);">
                <a href="/jogador/${s.id_jogador}" style="display:flex;align-items:center;gap:11px;flex:1;min-width:0;">
                  ${avatarJogador(s.url_foto, s.nome_jogador, 'sm')}
                  <div style="min-width:0;">
                    <strong style="display:block;font-size:13px;">${esc(s.nome_jogador)}</strong>
                    <small style="display:inline-flex;align-items:center;gap:5px;color:var(--df-muted);font-size:11px;">
                      ${escudoClube(s.url_escudo, s.clube, 'xs')} ${esc(s.clube || '')} · ${s.idade != null ? `${Math.floor(s.idade)}a` : ''} · ${fmtInt(s.minutos)} min · Pot ${fmtNum(s.potencial, 1)}
                    </small>
                  </div>
                </a>
                <span class="sm-search-pot">${fmtNum(s.similaridade_pct, 0)}% igual</span>
                <a class="df-pill" href="/comparar?a=${a.id_jogador}&b=${s.id_jogador}" style="min-height:28px;padding:4px 9px;font-size:11px;">Comparar</a>
              </div>`).join('')}
          </div>
        `}
      </section>
    </div>

    ${data.por_temporada?.length ? `
      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div><h2>Histórico por Temporada</h2><small>Clique em uma temporada para filtrar as partidas e o mapa de finalizações</small></div>
          ${temporadaAtiva ? `<button type="button" class="df-pill" id="btn-todas-temps">Ver todas as temporadas</button>` : ''}
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Temporada</th><th>Campeonato</th><th>Clube</th><th>Idade</th><th>Jogos</th><th>Titular</th><th>Min</th><th>Rating</th><th>Gols</th><th>Assist.</th><th>xG</th><th>xA</th></tr></thead>
            <tbody>
              ${data.por_temporada.map(t => `
                <tr data-temp-row="${esc(t.temporada)}" style="cursor:pointer;${temporadaAtiva === t.temporada ? 'background:var(--df-accent-soft);' : ''}">
                  <td><strong>${esc(t.temporada)}</strong></td>
                  <td><span class="sm-cell-club">${logoLiga(t.url_liga, t.campeonato, 'xs')} ${esc(t.campeonato)}</span></td>
                  <td><a class="sm-cell-club" href="/clube/${t.id_clube}">${escudoClube(t.url_escudo, t.clube, 'xs')} ${esc(t.clube)}</a></td>
                  <td>${t.idade_media != null ? `${Math.floor(t.idade_media)}a` : '—'}</td>
                  <td>${t.jogos}</td>
                  <td>${t.titular}</td>
                  <td>${fmtInt(t.minutos)}'</td>
                  <td><span class="sm-rate ${ratingClass(t.rating)}">${fmtNum(t.rating, 2)}</span></td>
                  <td><strong>${t.gols}</strong></td>
                  <td>${t.assistencias}</td>
                  <td>${fmtNum(t.xg, 2)}</td>
                  <td>${fmtNum(t.xa, 2)}</td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </section>
    ` : ''}

    <section class="sm-card">
      <div class="sm-card-head">
        <div><h2>Últimas Partidas ${temporadaAtiva ? `(${esc(temporadaAtiva)})` : ''}</h2><small>Desempenho individual jogo a jogo</small></div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Data</th><th>Competição</th><th>Adversário</th><th>Placar</th><th>Min</th><th>Rating</th><th>G</th><th>A</th><th>xG</th><th>Passes Dec.</th><th>Dribles</th><th>Desarmes</th><th>Dist.</th></tr></thead>
          <tbody>
            ${(data.partidas || []).map(p => `
              <tr>
                <td class="df-muted">${fmtDate(p.data_partida)}</td>
                <td>${esc(p.campeonato)} <span class="df-muted">${esc(p.temporada)}</span></td>
                <td>
                  <a class="sm-cell-club" href="/jogo/${p.id_jogo}">
                    ${escudoClube(p.escudo_adversario, p.adversario, 'xs')}
                    <span>${p.mando === 'Casa' ? 'vs' : '@'} ${esc(p.adversario || '—')}</span>
                  </a>
                </td>
                <td><a href="/jogo/${p.id_jogo}"><strong>${p.gols_mandante ?? '—'} × ${p.gols_visitante ?? '—'}</strong></a></td>
                <td>${p.minutos_jogados}' ${p.titular === 'Sim' ? '' : '<span class="df-muted">(Res)</span>'}</td>
                <td><span class="sm-rate ${ratingClass(p.rating)}">${fmtNum(p.rating, 2)}</span></td>
                <td><strong>${p.gols}</strong></td>
                <td>${p.assistencias}</td>
                <td>${fmtNum(p.xg, 2)}</td>
                <td>${p.passes_decisivos}</td>
                <td>${p.dribles_certos}</td>
                <td>${p.desarmes}</td>
                <td>${p.distancia_km != null ? `${fmtNum(p.distancia_km, 1)} km` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>
    </section>
  `;

  montarEditorNome(root.querySelector('#sm-nome-jogador-slot'), {
    nomeAtual: a.nome_jogador,
    endpoint: `/api/jogador/${a.id_jogador}/nome`,
    rotulo: 'nome do atleta',
    onSalvo: novo => {
      a.nome_jogador = novo;
      document.title = `${novo} | ScoutMatch`;
    },
  });

  root.querySelectorAll('[data-temp-row]').forEach(tr => tr.addEventListener('click', ev => {
    if (ev.target.closest('a')) return;
    temporadaAtiva = tr.dataset.tempRow;
    carregar();
  }));
  root.querySelector('#btn-todas-temps')?.addEventListener('click', () => {
    temporadaAtiva = '';
    carregar();
  });
}

async function carregar() {
  try {
    const q = temporadaAtiva ? `?temporada=${encodeURIComponent(temporadaAtiva)}` : '';
    const res = await fetch(`/api/jogador/${idJogador}${q}`);
    if (!res.ok) throw new Error('Atleta não encontrado no BigQuery.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar atleta</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
