/* Futebol em Dados — Inteligência de Dados Físicos (Correlação Corrida × Vitória + Zonas Individuais) */
import {
  esc, fmtNum, fmtInt,
  avatarJogador, escudoClube, logoLiga, badgeIdade
} from './ui.js';

const root = document.getElementById('conteudo');

const state = {
  aba: 'coletivo', // 'coletivo' | 'individual'
  campeonato_id: '',
  temporada: '',
  clube_id: '',
  posicao: '',
  busca: '',
  min_minutos: '270',
  ordenar_col: 'pct_vitoria_correu_mais',
  ordenar_ind: 'distancia_km_p90',
  ordem: 'desc',
  pagina: 1,
};

function renderPaginacao(data) {
  const pag = data.pagina || 1;
  const totalPag = data.total_paginas || 1;
  const total = data.total || 0;
  const porPag = data.por_pagina || 20;
  const ini = total ? (pag - 1) * porPag + 1 : 0;
  const fim = Math.min(total, pag * porPag);
  return `
    <div class="sm-pagination">
      <div class="df-muted" style="font-size:12px;">Mostrando <strong>${fmtInt(ini)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> · Página ${pag}/${totalPag}</div>
      <div class="sm-pagination-btns">
        <button type="button" class="df-pill" data-pag="${Math.max(1, pag - 1)}" ${pag <= 1 ? 'disabled' : ''}>← Anterior</button>
        <button type="button" class="df-pill" data-pag="${Math.min(totalPag, pag + 1)}" ${pag >= totalPag ? 'disabled' : ''}>Próxima →</button>
      </div>
    </div>`;
}

function svgComparacaoCorrida(r) {
  const barras = [
    { label: 'Correu MAIS que o adversário', v: r.pct_vitoria_correu_mais || 0, cor: '#4ad7a0', sub: `${fmtNum(r.ppg_correu_mais, 2)} pts/j` },
    { label: 'Correu MENOS que o adversário', v: r.pct_vitoria_correu_menos || 0, cor: '#ff7385', sub: `${fmtNum(r.ppg_correu_menos, 2)} pts/j` },
    { label: 'Deu MAIS sprints que o adversário', v: r.pct_vitoria_mais_sprints || 0, cor: '#ff762e', sub: `${fmtNum(r.ppg_mais_sprints, 2)} pts/j` },
    { label: 'Deu MENOS sprints que o adversário', v: r.pct_vitoria_menos_sprints || 0, cor: '#98a7ba', sub: '' },
  ];
  return `
    <div style="display:grid;gap:12px;">
      ${barras.map(b => `
        <div style="display:grid;gap:5px;">
          <div style="display:flex;justify-content:space-between;font-size:12.5px;gap:8px;">
            <span><strong>${esc(b.label)}</strong></span>
            <span><strong style="color:${b.cor}">${fmtNum(b.v, 1)}% vitórias</strong>${b.sub ? ` <span class="df-muted">(${b.sub})</span>` : ''}</span>
          </div>
          <div class="sm-zone-bar" style="height:12px;">
            <span style="width:${Math.min(100, b.v)}%;background:${b.cor};"></span>
          </div>
        </div>`).join('')}
    </div>`;
}

function renderColetivo(data) {
  const r = data.resumo_global || {};
  const deltaKm = r.delta_vitoria_corrida ?? 0;
  const deltaSpr = r.delta_vitoria_sprints ?? 0;
  const cols = [
    ['jogos_fisicos', 'Jogos'],
    ['km_jogo', 'km / j'],
    ['diff_km_jogo', 'Dif. km'],
    ['sprints_jogo', 'Sprints / j'],
    ['pct_jogos_correu_mais', '% Correu +'],
    ['pct_vitoria_correu_mais', '% Vit. Correndo +'],
    ['aprov_correu_mais', 'Aprov. Correndo +'],
    ['delta_vitoria_corrida', 'Δ Vit. (+ vs -)'],
    ['pct_vitoria_mais_sprints', '% Vit. + Sprints'],
  ];

  return `
    <section class="df-kpis" style="margin-bottom:18px;">
      <div class="df-kpi">
        <div class="df-kpi-label">% Vitórias Correndo Mais</div>
        <div class="df-kpi-value" style="color:var(--df-win)">${fmtNum(r.pct_vitoria_correu_mais, 1)}%</div>
        <div class="df-kpi-foot">${fmtNum(r.pct_empate_correu_mais, 1)}% E · ${fmtNum(r.pct_derrota_correu_mais, 1)}% D · ${fmtNum(r.ppg_correu_mais, 2)} pts/j</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Impacto de Correr Mais vs Menos</div>
        <div class="df-kpi-value" style="color:${deltaKm >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${deltaKm > 0 ? '+' : ''}${fmtNum(deltaKm, 1)} pp</div>
        <div class="df-kpi-foot">Correndo menos: ${fmtNum(r.pct_vitoria_correu_menos, 1)}% vitórias (${fmtNum(r.ppg_correu_menos, 2)} pts/j)</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">% Vitórias com Mais Sprints</div>
        <div class="df-kpi-value" style="color:var(--df-orange)">${fmtNum(r.pct_vitoria_mais_sprints, 1)}%</div>
        <div class="df-kpi-foot">${deltaSpr > 0 ? '+' : ''}${fmtNum(deltaSpr, 1)} pp vs menos sprints (${fmtNum(r.pct_vitoria_menos_sprints, 1)}%)</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Base Física Pareada</div>
        <div class="df-kpi-value">${fmtInt(r.jogos_analisados)}</div>
        <div class="df-kpi-foot">Média ${fmtNum(r.media_km, 1)} km/j · Vitórias ${fmtNum(r.km_vitorias, 1)} km vs Derrotas ${fmtNum(r.km_derrotas, 1)} km</div>
      </div>
    </section>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Correr Mais = Vencer Mais?</h2>
            <small>Taxa de vitórias comparando volume de corrida e sprints contra o adversário direto</small>
          </div>
        </div>
        ${svgComparacaoCorrida(r)}
        <div style="margin-top:16px;padding-top:12px;border-top:1px solid var(--df-border-soft);display:grid;grid-template-columns:repeat(3,1fr);gap:10px;text-align:center;">
          <div class="sm-mini-kpi"><span>km em Vitórias</span><strong>${fmtNum(r.km_vitorias, 1)}</strong></div>
          <div class="sm-mini-kpi"><span>km em Empates</span><strong>${fmtNum(r.km_empates, 1)}</strong></div>
          <div class="sm-mini-kpi"><span>km em Derrotas</span><strong>${fmtNum(r.km_derrotas, 1)}</strong></div>
        </div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Intensidade Física por Campeonato</h2>
            <small>Distância média, sprints e % de vitórias correndo mais por liga</small>
          </div>
        </div>
        ${!(data.por_liga || []).length ? '<div class="df-muted">Sem dados por liga neste recorte.</div>' : `
          <div class="table-wrap" style="max-height:290px;overflow:auto;">
            <table class="data-table">
              <thead><tr><th>Campeonato</th><th>Jogos</th><th>km/j</th><th>Sprints/j</th><th>% Vit. Correu +</th><th>% Vit. + Sprints</th></tr></thead>
              <tbody>
                ${data.por_liga.map(l => `
                  <tr>
                    <td><a class="sm-cell-club" href="/liga/${l.id_campeonato}">${logoLiga(l.url_logo, l.campeonato, 'xs')} ${esc(l.campeonato)}</a></td>
                    <td>${fmtInt(l.jogos)}</td>
                    <td><strong>${fmtNum(l.km_medio, 1)}</strong></td>
                    <td>${fmtNum(l.sprints_medio, 0)}</td>
                    <td><strong style="color:var(--df-win)">${fmtNum(l.pct_vit_correu_mais, 1)}%</strong></td>
                    <td><strong style="color:var(--df-orange)">${fmtNum(l.pct_vit_mais_sprints, 1)}%</strong></td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>`}
      </section>
    </div>

    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <h2>Desempenho Físico × Vitória por Clube</h2>
          <small>Clique no cabeçalho das colunas para reordenar · 20 clubes por página</small>
        </div>
        <span class="df-count">${fmtInt(data.total)} clube(s) com dados físicos</span>
      </div>
      ${!(data.clubes || []).length ? '<div class="df-empty"><h3>Sem dados físicos coletivos neste filtro</h3><p>Tente ampliar o campeonato ou temporada.</p></div>' : `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Clube</th>
                <th>Campeonato</th>
                ${cols.map(([k, l]) => `<th class="sortable" data-sort="${k}">${l}${state.ordenar_col === k ? (state.ordem === 'desc' ? ' ↓' : ' ↑') : ''}</th>`).join('')}
              </tr>
            </thead>
            <tbody>
              ${data.clubes.map((c, idx) => {
                const rank = (data.pagina - 1) * data.por_pagina + idx + 1;
                const dVit = c.delta_vitoria_corrida;
                const corDelta = dVit != null ? (dVit >= 0 ? 'var(--df-win)' : 'var(--df-loss)') : 'var(--df-muted)';
                return `
                  <tr>
                    <td class="df-muted">${rank}</td>
                    <td><a class="sm-cell-club" href="/clube/${c.id_clube}">${escudoClube(c.url_escudo, c.clube, 'sm')} ${esc(c.clube)}</a></td>
                    <td class="df-muted">${esc(c.campeonato || '—')}</td>
                    <td>${c.jogos_fisicos}</td>
                    <td><strong>${fmtNum(c.km_jogo, 1)}</strong></td>
                    <td style="color:${(c.diff_km_jogo ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${c.diff_km_jogo > 0 ? '+' : ''}${fmtNum(c.diff_km_jogo, 2)}</td>
                    <td>${fmtNum(c.sprints_jogo, 0)}</td>
                    <td>${fmtNum(c.pct_jogos_correu_mais, 1)}% <span class="df-muted">(${c.jogos_correu_mais}j)</span></td>
                    <td><strong style="color:var(--df-win)">${c.pct_vitoria_correu_mais != null ? `${fmtNum(c.pct_vitoria_correu_mais, 1)}%` : '—'}</strong> <span class="df-muted">(${c.vitorias_correu_mais}V)</span></td>
                    <td>${c.aprov_correu_mais != null ? `${fmtNum(c.aprov_correu_mais, 1)}%` : '—'}</td>
                    <td><strong style="color:${corDelta}">${dVit != null ? `${dVit > 0 ? '+' : ''}${fmtNum(dVit, 1)} pp` : '—'}</strong></td>
                    <td><strong style="color:var(--df-orange)">${c.pct_vitoria_mais_sprints != null ? `${fmtNum(c.pct_vitoria_mais_sprints, 1)}%` : '—'}</strong></td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
        ${renderPaginacao(data)}
      `}
    </section>
  `;
}

function renderIndividual(data) {
  const bms = data.benchmarks_posicao || [];
  const cols = [
    ['distancia_km_p90', 'Dist. km/90'],
    ['hsr_km_p90', 'Alta Vel. (HSR)/90'],
    ['sprint_km_p90', 'Sprint km/90'],
    ['sprints_p90', 'Sprints/90'],
    ['corridas_alta_int_p90', 'Corr. Alta Int./90'],
    ['vel_max_kmh', 'Vel. Máx. km/h'],
  ];

  return `
    ${bms.length ? `
      <section class="df-kpis" style="margin-bottom:18px;">
        ${bms.map(b => `
          <div class="df-kpi">
            <div class="df-kpi-label">Referência · ${esc(b.posicao)}</div>
            <div class="df-kpi-value">${fmtNum(b.distancia_km_p90, 2)} <span style="font-size:15px;font-weight:700;">km/90</span></div>
            <div class="df-kpi-foot">HSR ${fmtNum(b.hsr_km_p90, 2)} km · ${fmtNum(b.sprints_p90, 1)} sprints/90 · Máx ${fmtNum(b.vel_max_media, 1)} km/h</div>
          </div>`).join('')}
      </section>` : ''}

    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <h2>Raio-X Físico Individual & Zonas de Velocidade</h2>
          <small>Distância percorrida, alta velocidade (HSR), sprints e distribuição por zonas de esforço (20 atletas/página)</small>
        </div>
        <div class="sm-shot-legend" style="margin:0;">
          <span><i style="background:#5b677d"></i>Caminhando</span>
          <span><i style="background:#75bef5"></i>Trotando</span>
          <span><i style="background:#4ad7a0"></i>Correndo</span>
          <span><i style="background:#f2bf63"></i>Alta Vel. (HSR)</span>
          <span><i style="background:#ff762e"></i>Sprint</span>
        </div>
      </div>

      ${!(data.atletas || []).length ? '<div class="df-empty"><h3>Nenhum atleta encontrado com dados físicos</h3><p>Reduza o filtro de minutos mínimos ou amplie o recorte.</p></div>' : `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Atleta</th>
                <th>Clube</th>
                <th>Idade</th>
                <th>Min</th>
                ${cols.map(([k, l]) => `<th class="sortable" data-sort="${k}">${l}${state.ordenar_ind === k ? (state.ordem === 'desc' ? ' ↓' : ' ↑') : ''}</th>`).join('')}
                <th style="min-width:165px;">Zonas de Velocidade</th>
              </tr>
            </thead>
            <tbody>
              ${data.atletas.map((a, idx) => {
                const rank = (data.pagina - 1) * data.por_pagina + idx + 1;
                const z = a.zonas_pct;
                return `
                  <tr>
                    <td class="df-muted">${rank}</td>
                    <td>
                      <a class="sm-cell-player" href="/jogador/${a.id_jogador}">
                        ${avatarJogador(a.url_foto, a.nome_jogador, 'xs')}
                        <div><strong>${esc(a.nome_jogador)}</strong><small>${esc(a.posicao)}</small></div>
                      </a>
                    </td>
                    <td><a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'xs')} ${esc(a.clube || '—')}</a></td>
                    <td>${badgeIdade(a.idade)}</td>
                    <td>${fmtInt(a.minutos)}' <span class="df-muted">(${a.jogos_fisicos}j)</span></td>
                    <td><strong>${fmtNum(a.distancia_km_p90, 2)}</strong></td>
                    <td><strong style="color:var(--df-draw)">${fmtNum(a.hsr_km_p90, 2)}</strong></td>
                    <td><strong style="color:var(--df-orange)">${fmtNum(a.sprint_km_p90, 2)}</strong></td>
                    <td>${fmtNum(a.sprints_p90, 1)}</td>
                    <td>${fmtNum(a.corridas_alta_int_p90, 1)}</td>
                    <td><strong>${a.vel_max_kmh != null ? `${fmtNum(a.vel_max_kmh, 1)}` : '—'}</strong></td>
                    <td>
                      ${z ? `
                        <div class="sm-zone-bar" title="Caminhando ${z.caminhando}% · Trotando ${z.trotando}% · Correndo ${z.correndo}% · Alta Vel. ${z.alta_vel}% · Sprint ${z.sprint}%">
                          <span style="width:${z.caminhando}%;background:#5b677d;"></span>
                          <span style="width:${z.trotando}%;background:#75bef5;"></span>
                          <span style="width:${z.correndo}%;background:#4ad7a0;"></span>
                          <span style="width:${z.alta_vel}%;background:#f2bf63;"></span>
                          <span style="width:${z.sprint}%;background:#ff762e;"></span>
                        </div>
                        <small class="df-muted" style="font-size:10px;">HSR+Sprint: ${fmtNum(z.alta_vel + z.sprint, 1)}%</small>
                      ` : '<span class="df-muted">—</span>'}
                    </td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
        ${renderPaginacao(data)}
      `}
    </section>
  `;
}

function render(data) {
  const f = data.filtros || { ligas: [], temporadas: [], clubes: [], posicoes: [] };

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> PERFORMANCE FÍSICA · TRACKING DATA</div>
        <h1>Análise de Dados Físicos</h1>
        <p>Descubra o impacto real de correr e dar mais sprints que o adversário nos resultados coletivos e explore perfis físicos individuais.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="df-pill ${state.aba === 'coletivo' ? 'active' : ''}" data-aba="coletivo">Coletivo · Corrida × Vitória</button>
        <button type="button" class="df-pill ${state.aba === 'individual' ? 'active' : ''}" data-aba="individual">Individual · Atletas & Zonas</button>
      </div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field">
        <label for="f-liga">Campeonato</label>
        <select id="f-liga">
          <option value="">Todos</option>
          ${f.ligas.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${esc(l.pais)})</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="f-temp">Temporada</label>
        <select id="f-temp">
          <option value="">Todas</option>
          ${f.temporadas.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field">
        <label for="f-clube">Clube</label>
        <select id="f-clube">
          <option value="">Todos</option>
          ${f.clubes.map(c => `<option value="${c.id_clube}" ${String(state.clube_id) === String(c.id_clube) ? 'selected' : ''}>${esc(c.clube)}</option>`).join('')}
        </select>
      </div>
      ${state.aba === 'individual' ? `
        <div class="sm-field">
          <label for="f-pos">Posição</label>
          <select id="f-pos">
            <option value="">Todas</option>
            ${f.posicoes.map(p => `<option value="${esc(p)}" ${state.posicao === p ? 'selected' : ''}>${esc(p)}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field">
          <label for="f-min">Mín. Minutos</label>
          <select id="f-min">
            ${[['90', '90+'], ['270', '270+'], ['450', '450+'], ['900', '900+']].map(([v, l]) => `<option value="${v}" ${state.min_minutos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field sm-field-grow">
          <label for="f-busca">Jogador</label>
          <input id="f-busca" type="search" value="${esc(state.busca)}" placeholder="Buscar jogador ou clube...">
        </div>
      ` : ''}
    </section>

    ${state.aba === 'coletivo' ? renderColetivo(data) : renderIndividual(data)}
  `;

  root.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
    if (state.aba === b.dataset.aba) return;
    state.aba = b.dataset.aba;
    state.pagina = 1;
    state.ordem = 'desc';
    carregar();
  }));

  root.querySelector('#f-liga')?.addEventListener('change', ev => {
    state.campeonato_id = ev.target.value;
    state.temporada = '';
    state.clube_id = '';
    state.pagina = 1;
    carregar();
  });

  for (const [id, key] of [['f-temp', 'temporada'], ['f-clube', 'clube_id'], ['f-pos', 'posicao'], ['f-min', 'min_minutos']]) {
    root.querySelector(`#${id}`)?.addEventListener('change', ev => {
      state[key] = ev.target.value;
      state.pagina = 1;
      carregar();
    });
  }

  let tB;
  const fBusca = root.querySelector('#f-busca');
  fBusca?.addEventListener('input', () => {
    clearTimeout(tB);
    tB = setTimeout(() => { state.busca = fBusca.value.trim(); state.pagina = 1; carregar(); }, 300);
  });

  root.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {
    const c = th.dataset.sort;
    const key = state.aba === 'coletivo' ? 'ordenar_col' : 'ordenar_ind';
    if (state[key] === c) state.ordem = state.ordem === 'desc' ? 'asc' : 'desc';
    else { state[key] = c; state.ordem = 'desc'; }
    state.pagina = 1;
    carregar();
  }));

  root.querySelectorAll('[data-pag]').forEach(b => b.addEventListener('click', () => {
    const p = Number(b.dataset.pag);
    if (!p || p === state.pagina) return;
    state.pagina = p;
    carregar();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }));
}

async function carregar() {
  const p = new URLSearchParams();
  if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
  if (state.temporada) p.set('temporada', state.temporada);
  if (state.clube_id) p.set('clube_id', state.clube_id);
  p.set('ordem', state.ordem);
  p.set('pagina', String(state.pagina));

  let url;
  if (state.aba === 'coletivo') {
    p.set('ordenar', state.ordenar_col);
    url = `/api/fisico/coletivo?${p}`;
  } else {
    if (state.posicao) p.set('posicao', state.posicao);
    if (state.busca) p.set('busca', state.busca);
    p.set('min_minutos', state.min_minutos);
    p.set('ordenar', state.ordenar_ind);
    url = `/api/fisico/individual?${p}`;
  }

  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar dados físicos</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
