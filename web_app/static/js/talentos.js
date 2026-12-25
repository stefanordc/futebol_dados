/* Futebol em Dados — Central de Talentos & Projeção de Carreira (Home) */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, badgeIdade, badgeTendencia, badgePapelModelo
} from './ui.js';

const root = document.getElementById('conteudo');

const state = {
  faixa: 'jovens', // 'sub21' | '22_25' | 'jovens' | '26_plus' | 'todas'
  apenas_treino: false,
  posicao: '',
  campeonato_id: '',
  temporada: '',
  nacionalidade: '',
  min_minutos: '180',
  ordenar: 'potencial',
  ordem: 'desc',
  busca: '',
};

let cacheFiltros = null;
let cmpSelecao = [];

function qs() {
  const p = new URLSearchParams();
  if (state.faixa === 'todas') {
    p.set('todas_idades', 'true');
  } else {
    p.set('faixa_etaria', state.faixa);
  }
  if (state.apenas_treino) p.set('apenas_treino', 'true');
  if (state.posicao) p.set('posicao', state.posicao);
  if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
  if (state.temporada) p.set('temporada', state.temporada);
  if (state.nacionalidade) p.set('nacionalidade', state.nacionalidade);
  if (state.min_minutos) p.set('min_minutos', state.min_minutos);
  if (state.busca) p.set('busca', state.busca);
  p.set('ordenar', state.ordenar);
  p.set('ordem', state.ordem);
  p.set('limite', '120');
  return p.toString();
}

function renderCardPromessa(a) {
  const corTier = a.tier?.cor || '#4ad7a0';
  const xgDiff = a.avancadas?.xg_diff;
  const corXg = xgDiff != null ? (xgDiff >= 0 ? 'var(--df-win)' : 'var(--df-loss)') : 'var(--df-muted)';
  return `
    <a class="sm-talent-card" href="/jogador/${a.id_jogador}">
      <div class="sm-talent-top">
        <div class="sm-photo-badge">
          ${avatarJogador(a.url_foto, a.nome_jogador, 'lg')}
          <img class="sm-crest-pin" src="${esc(a.url_escudo || '')}" alt="${esc(a.clube || '')}">
        </div>
        <div class="sm-talent-meta">
          <h3>${esc(a.nome_jogador)}</h3>
          <div class="sm-talent-club">
            <span>${esc(a.clube || '—')}</span> · <span>${esc(a.posicao || '')}</span>
          </div>
          <div style="margin-top:6px;display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
            ${badgeIdade(a.idade)}
            <span class="sm-tier-pill" style="color:${corTier}">${esc(a.tier?.label || '')}</span>
          </div>
        </div>
      </div>

      <div class="sm-talent-scores">
        <div class="sm-mini-kpi">
          <span>Atual</span>
          <strong>${fmtNum(a.score_atual, 1)}</strong>
        </div>
        <div class="sm-mini-kpi">
          <span>Projeção</span>
          <strong style="color:${corTier}">${fmtNum(a.potencial, 1)}</strong>
        </div>
        <div class="sm-mini-kpi">
          <span>Efic. xG</span>
          <strong style="color:${corXg}">${xgDiff != null ? `${xgDiff > 0 ? '+' : ''}${fmtNum(xgDiff, 1)}` : '—'}</strong>
        </div>
      </div>

      <div style="font-size:12px;color:var(--df-secondary);display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;">
        <span><strong>${esc(a.arquetipo)}</strong></span>
        <span>${a.gols}G · ${a.assistencias}A · ${fmtInt(a.minutos)}'</span>
      </div>

      <div class="sm-talent-foot">
        ${badgeTendencia(a.tendencia, a.delta_rating)}
        <span>${fmtMoney(a.valor_mercado, a.moeda_mercado)}</span>
      </div>
    </a>`;
}

function render(data) {
  if (!cacheFiltros) cacheFiltros = data.filtros;
  const k = data.kpis || {};
  const f = cacheFiltros || { posicoes: [], nacionalidades: [], temporadas: [], ligas: [] };

  const faixas = [
    ['sub21', 'Jovens (< 21a)'],
    ['22_25', 'Jovens (22–25a)'],
    ['jovens', 'Todos Jovens (≤ 25a)'],
    ['26_plus', 'Experientes (26+ · Inspiração)'],
    ['todas', 'Todas as idades'],
  ];

  const colsSort = [
    ['potencial', 'Projeção'],
    ['score_atual', 'Score Atual'],
    ['rating', 'Rating'],
    ['idade', 'Idade'],
    ['minutos', 'Min'],
    ['ga_p90', 'G+A/90'],
    ['xg_diff', 'Efic. xG'],
    ['valor_mercado', 'Mercado'],
  ];

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> FUTEBOL EM DADOS · INTELIGÊNCIA DE FUTEBOL</div>
        <h1>Scouting Profissional & Projeção por Pares (±1 ano)</h1>
        <p>Estatísticas avançadas, projeção de carreira baseada em atletas semelhantes na mesma idade (±1 ano) e simulador de transferências.</p>
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        <div class="df-intro-tag">Última partida: ${fmtDate(k.ultima_data)}</div>
        <a class="df-secondary-btn" href="/rankings">Rankings</a>
        <a class="df-secondary-btn" href="/fisico">Dados Físicos</a>
        <a class="df-primary-btn" href="/comparar">Comparar Atletas</a>
      </div>
    </section>

    <section class="df-kpis" aria-label="Indicadores gerais">
      <div class="df-kpi">
        <div class="df-kpi-label">Jovens (&lt; 21a e 22–25a)</div>
        <div class="df-kpi-value" style="color:var(--df-win)">${fmtInt((k.total_sub21 || 0) + (k.total_22_25 || 0))}</div>
        <div class="df-kpi-foot">${fmtInt(k.total_sub21)} Sub-21 · ${fmtInt(k.total_22_25)} entre 22–25a</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Base de Treino (900+ min)</div>
        <div class="df-kpi-value" style="color:var(--df-orange)">${fmtInt(k.total_em_treino)}</div>
        <div class="df-kpi-foot">${fmtInt(k.total_26_plus)} experientes (26+ · inspiração) · ${fmtInt(k.total_atletas)} totais</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Partidas & Clubes</div>
        <div class="df-kpi-value">${fmtInt(k.total_jogos)}</div>
        <div class="df-kpi-foot">${fmtInt(k.total_clubes)} clubes em ${fmtInt(k.total_campeonatos)} campeonatos</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Valor Médio Jovens</div>
        <div class="df-kpi-value">${fmtMoney(k.valor_medio_sub23)}</div>
        <div class="df-kpi-foot">Valor de mercado estimado (EUR)</div>
      </div>
    </section>

    <section class="sm-filter-bar" aria-label="Filtros de scouting">
      <div class="sm-field">
        <label>Faixa Etária do Projeto</label>
        <div style="display:flex;gap:5px;flex-wrap:wrap;">
          ${faixas.map(([v, lbl]) => `<button type="button" class="df-pill ${state.faixa === v ? 'active' : ''}" data-faixa="${v}">${lbl}</button>`).join('')}
        </div>
      </div>

      <div class="sm-field">
        <label>Lado do Modelo</label>
        <button type="button" class="df-pill ${state.apenas_treino ? 'active' : ''}" id="f-treino">${state.apenas_treino ? '✓ Treino (900+ min)' : 'Todos (Treino + Teste)'}</button>
      </div>

      <div class="sm-field">
        <label for="f-pos">Posição</label>
        <select id="f-pos">
          <option value="">Todas</option>
          ${f.posicoes.map(p => `<option value="${esc(p)}" ${state.posicao === p ? 'selected' : ''}>${esc(p)}</option>`).join('')}
        </select>
      </div>

      <div class="sm-field">
        <label for="f-liga">Campeonato</label>
        <select id="f-liga">
          <option value="">Todos</option>
          ${f.ligas.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${esc(l.pais)} · ${l.divisao}ª Div.)</option>`).join('')}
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
        <label for="f-nac">Nacionalidade</label>
        <select id="f-nac">
          <option value="">Todas</option>
          ${f.nacionalidades.map(n => `<option value="${esc(n)}" ${state.nacionalidade === n ? 'selected' : ''}>${esc(n)}</option>`).join('')}
        </select>
      </div>

      <div class="sm-field">
        <label for="f-min">Mín. Minutos</label>
        <select id="f-min">
          ${[['0', 'Qualquer'], ['90', '90+ min'], ['180', '180+ min'], ['450', '450+ min'], ['900', '900+ (Treino)']].map(([v, l]) => `<option value="${v}" ${state.min_minutos === v ? 'selected' : ''}>${l}</option>`).join('')}
        </select>
      </div>

      <div class="sm-field sm-field-grow">
        <label for="f-busca">Filtrar por nome, clube ou arquétipo</label>
        <input id="f-busca" type="search" value="${esc(state.busca)}" placeholder="Ex: Estêvão, Vitão, Endrick, Real Madrid, Armador...">
      </div>
    </section>

    ${data.destaques?.length ? `
      <div class="sm-card-head" style="margin-bottom:12px;">
        <div>
          <div class="df-overline">MAIOR TETO PROJETADO NO RECORTE</div>
          <h2 style="margin:4px 0 0;font-size:20px;">Destaques do Scouting</h2>
        </div>
        <span class="df-count">${fmtInt(data.total_filtrado)} atleta(s) encontrados</span>
      </div>
      <section class="sm-spotlight-grid">
        ${data.destaques.map(renderCardPromessa).join('')}
      </section>
    ` : ''}

    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <h2>Painel de Scouting & Projeção de Carreira</h2>
          <small>Clique no atleta para abrir o dossiê com pares históricos na mesma idade (±1 ano) e simulador de transferência</small>
        </div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          ${cmpSelecao.length ? `<a class="df-primary-btn" href="/comparar?a=${cmpSelecao[0]}${cmpSelecao[1] ? `&b=${cmpSelecao[1]}` : ''}">Comparar selecionados (${cmpSelecao.length}/2)</a>` : ''}
        </div>
      </div>

      ${!data.itens?.length ? `<div class="df-empty"><h3>Nenhum atleta encontrado</h3><p>Tente reduzir o filtro de minutos mínimos ou ampliar a faixa etária.</p></div>` : `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Atleta</th>
                <th>Clube</th>
                <th>Posição</th>
                ${colsSort.map(([c, l]) => `<th class="sortable" data-sort="${c}">${l}${state.ordenar === c ? (state.ordem === 'desc' ? ' ↓' : ' ↑') : ''}</th>`).join('')}
                <th>Modelo</th>
                <th>Evolução</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${data.itens.map((a, idx) => {
                const cor = a.tier?.cor || '#4ad7a0';
                const sel = cmpSelecao.includes(a.id_jogador);
                const xgDiff = a.avancadas?.xg_diff;
                const corXg = xgDiff != null ? (xgDiff >= 0 ? 'var(--df-win)' : 'var(--df-loss)') : 'var(--df-muted)';
                return `
                  <tr>
                    <td class="df-muted">${idx + 1}</td>
                    <td>
                      <a class="sm-cell-player" href="/jogador/${a.id_jogador}">
                        ${avatarJogador(a.url_foto, a.nome_jogador, 'sm')}
                        <div>
                          <strong>${esc(a.nome_jogador)}</strong>
                          <small>${esc(a.nacionalidade || '')} · ${esc(a.arquetipo)}</small>
                        </div>
                      </a>
                    </td>
                    <td>
                      <a class="sm-cell-club" href="/clube/${a.id_clube}">
                        ${escudoClube(a.url_escudo, a.clube, 'sm')}
                        <span>${esc(a.clube || '—')}</span>
                      </a>
                    </td>
                    <td>${esc(a.posicao)}</td>
                    <td>
                      <span class="sm-bar-track"><span class="sm-bar-fill" style="width:${a.potencial}%;background:${cor}"></span></span>
                      <strong style="color:${cor}">${fmtNum(a.potencial, 1)}</strong>
                    </td>
                    <td><strong>${fmtNum(a.score_atual, 1)}</strong></td>
                    <td><span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span></td>
                    <td>${badgeIdade(a.idade)}</td>
                    <td>${fmtInt(a.minutos)}' <span class="df-muted">(${a.jogos}j)</span></td>
                    <td><strong>${fmtNum(a.p90.ga, 2)}</strong> <span class="df-muted">(${a.gols}+${a.assistencias})</span></td>
                    <td><strong style="color:${corXg}">${xgDiff != null ? `${xgDiff > 0 ? '+' : ''}${fmtNum(xgDiff, 1)}` : '—'}</strong></td>
                    <td>${fmtMoney(a.valor_mercado, a.moeda_mercado)}</td>
                    <td>${badgePapelModelo(a.papel_modelo)}</td>
                    <td>${badgeTendencia(a.tendencia, a.delta_rating)}</td>
                    <td>
                      <button type="button" class="df-pill ${sel ? 'active' : ''}" data-cmp="${a.id_jogador}" title="Selecionar para comparar">${sel ? '✓ Sel.' : '+ Comp.'}</button>
                    </td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
      `}
    </section>
  `;

  root.querySelectorAll('[data-faixa]').forEach(btn => btn.addEventListener('click', () => {
    state.faixa = btn.dataset.faixa;
    carregar();
  }));

  root.querySelector('#f-treino')?.addEventListener('click', () => {
    state.apenas_treino = !state.apenas_treino;
    carregar();
  });

  for (const [id, key] of [['f-pos', 'posicao'], ['f-liga', 'campeonato_id'], ['f-temp', 'temporada'], ['f-nac', 'nacionalidade'], ['f-min', 'min_minutos']]) {
    root.querySelector(`#${id}`)?.addEventListener('change', ev => {
      state[key] = ev.target.value;
      carregar();
    });
  }

  let buscaTimer;
  const fBusca = root.querySelector('#f-busca');
  fBusca?.addEventListener('input', () => {
    clearTimeout(buscaTimer);
    buscaTimer = setTimeout(() => { state.busca = fBusca.value.trim(); carregar(); }, 280);
  });

  root.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {
    const c = th.dataset.sort;
    if (state.ordenar === c) {
      state.ordem = state.ordem === 'desc' ? 'asc' : 'desc';
    } else {
      state.ordenar = c;
      state.ordem = c === 'idade' ? 'asc' : 'desc';
    }
    carregar();
  }));

  root.querySelectorAll('[data-cmp]').forEach(btn => btn.addEventListener('click', () => {
    const id = Number(btn.dataset.cmp);
    if (cmpSelecao.includes(id)) {
      cmpSelecao = cmpSelecao.filter(x => x !== id);
    } else {
      if (cmpSelecao.length >= 2) cmpSelecao.shift();
      cmpSelecao.push(id);
    }
    if (cmpSelecao.length === 2) {
      window.DF?.toast('2 atletas selecionados! Clique em "Comparar selecionados" no topo da tabela.');
    }
    render(data);
  }));
}

async function carregar() {
  try {
    const res = await fetch(`/api/talentos?${qs()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    render(data);
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar dados do BigQuery</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
