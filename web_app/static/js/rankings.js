/* Futebol em Dados — Página Rankings (Todas as métricas Coletivas & Individuais · 20 linhas/página) */
import {
  esc, fmtNum, fmtInt, fmtMoney, ratingClass,
  avatarJogador, escudoClube, badgeIdade
} from './ui.js';

const root = document.getElementById('conteudo');

const state = {
  escopo: 'coletivo', // 'coletivo' | 'individual'
  metrica: 'xg_diff',
  ordem: '',
  campeonato_id: '',
  temporada: '',
  clube_id: '',
  posicao: '',
  jogador: '',
  faixa_etaria: 'todas',
  min_minutos: '450',
  min_jogos: '5',
  apenas_treino: false,
  pagina: 1,
};

function fmtValorMetrica(val, formato) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  const n = Number(val);
  if (formato === 'int') return fmtInt(n);
  if (formato === 'money') return fmtMoney(n, 'EUR');
  if (formato === 'pct') return `${fmtNum(n, 1)}%`;
  if (formato === 'ratio') return `${fmtNum(n, 2)}x`;
  if (formato === 'dec1') return fmtNum(n, 1);
  if (formato === 'dec2') return fmtNum(n, 2);
  if (formato === 'dec3') return fmtNum(n, 3);
  if (formato === 'signed1') return `${n > 0 ? '+' : ''}${fmtNum(n, 1)}`;
  if (formato === 'signed2') return `${n > 0 ? '+' : ''}${fmtNum(n, 2)}`;
  return fmtNum(n, 2);
}

function corValorMetrica(val, formato) {
  const n = Number(val);
  if (!Number.isFinite(n)) return '';
  if (formato === 'signed1' || formato === 'signed2') {
    return n > 0.01 ? 'var(--df-win)' : n < -0.01 ? 'var(--df-loss)' : 'var(--df-text)';
  }
  if (formato === 'ratio') {
    return n >= 1.08 ? 'var(--df-win)' : n <= 0.90 ? 'var(--df-loss)' : 'var(--df-text)';
  }
  return 'var(--df-orange)';
}

function renderPaginacao(data) {
  const pag = data.pagina || 1;
  const totalPag = data.total_paginas || 1;
  const total = data.total || 0;
  const porPag = data.por_pagina || 20;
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
  for (let p = start; p <= end; p++) {
    addBtn(p, String(p), p === pag);
  }
  if (end < totalPag) {
    if (end < totalPag - 1) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
    addBtn(totalPag, String(totalPag), pag === totalPag);
  }
  addBtn(Math.min(totalPag, pag + 1), 'Próxima →', false, pag >= totalPag);

  return `
    <div class="sm-pagination">
      <div class="df-muted" style="font-size:12px;">
        Mostrando <strong>${fmtInt(ini)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> registro(s) · Página ${pag} de ${totalPag} (${porPag} por página)
      </div>
      <div class="sm-pagination-btns">${botoes.join('')}</div>
    </div>`;
}

function agruparCatalogo(catalogo) {
  const mapa = new Map();
  for (const m of catalogo || []) {
    if (!mapa.has(m.cat)) mapa.set(m.cat, []);
    mapa.get(m.cat).push(m);
  }
  return [...mapa.entries()];
}

function renderTabelaColetivo(data) {
  const m = data.metrica;
  const maxEsc = Math.max(0.01, Number(data.escala_max || 1));
  const itens = data.itens || [];
  if (!itens.length) {
    return '<div class="df-empty"><h3>Nenhum clube encontrado</h3><p>Ajuste os filtros de campeonato, temporada, clube ou mínimo de jogos.</p></div>';
  }
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Clube</th>
            <th>Campeonato</th>
            <th>Jogos</th>
            <th>V-E-D</th>
            <th style="min-width:190px;color:var(--df-orange);">${esc(m.label)} ${data.ordem === 'desc' ? '↓' : '↑'}</th>
            <th>Gols Pró</th>
            <th>xG Pró</th>
            <th>Efic. xG</th>
            <th>Saldo xG/j</th>
            <th>xPTS/j</th>
            <th>Posse</th>
            <th>Rating</th>
          </tr>
        </thead>
        <tbody>
          ${itens.map(c => {
            const val = c.valor_metrica;
            const pctBar = Math.min(100, Math.max(4, Math.abs(Number(val || 0)) / maxEsc * 100));
            const corVal = corValorMetrica(val, m.formato);
            const corXg = (c.xg_diff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)';
            return `
              <tr>
                <td><span class="sm-rank-num">${c.rank}</span></td>
                <td>
                  <a class="sm-cell-club" href="/clube/${c.id_clube}">
                    ${escudoClube(c.url_escudo, c.clube, 'sm')}
                    <span>${esc(c.clube)}</span>
                  </a>
                </td>
                <td class="df-muted">${esc(c.campeonato || '—')} (${c.divisao || 1}ª)</td>
                <td>${c.jogos}</td>
                <td class="df-muted">${c.vitorias}-${c.empates}-${c.derrotas}</td>
                <td>
                  <div style="display:flex;align-items:center;gap:8px;">
                    <span class="sm-bar-track"><span class="sm-bar-fill" style="width:${pctBar.toFixed(0)}%;background:${corVal}"></span></span>
                    <strong style="color:${corVal};font-size:13.5px;">${fmtValorMetrica(val, m.formato)}</strong>
                  </div>
                </td>
                <td>${c.gols_pro}</td>
                <td>${c.xg_pro != null ? fmtNum(c.xg_pro, 1) : '—'}</td>
                <td><strong style="color:${corXg}">${c.xg_diff != null ? `${c.xg_diff > 0 ? '+' : ''}${fmtNum(c.xg_diff, 1)}` : '—'}</strong>${c.xg_eficiencia != null ? ` <span class="df-muted">(${fmtNum(c.xg_eficiencia, 2)}x)</span>` : ''}</td>
                <td>${c.xg_saldo_jogo != null ? `${c.xg_saldo_jogo > 0 ? '+' : ''}${fmtNum(c.xg_saldo_jogo, 2)}` : '—'}</td>
                <td>${c.xpts_jogo != null ? fmtNum(c.xpts_jogo, 2) : '—'}</td>
                <td>${c.posse_media != null ? `${fmtNum(c.posse_media, 1)}%` : '—'}</td>
                <td><span class="sm-rate ${ratingClass(c.rating_medio)}">${fmtNum(c.rating_medio, 2)}</span></td>
              </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;
}

function renderTabelaIndividual(data) {
  const m = data.metrica;
  const maxEsc = Math.max(0.01, Number(data.escala_max || 1));
  const itens = data.itens || [];
  if (!itens.length) {
    return '<div class="df-empty"><h3>Nenhum atleta encontrado</h3><p>Tente reduzir o filtro de minutos mínimos ou alterar os filtros selecionados.</p></div>';
  }
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Jogador</th>
            <th>Clube</th>
            <th>Posição</th>
            <th>Idade / Faixa</th>
            <th>Min (J)</th>
            <th style="min-width:190px;color:var(--df-orange);">${esc(m.label)} ${data.ordem === 'desc' ? '↓' : '↑'}</th>
            <th>Rating</th>
            <th>Gols</th>
            <th>xG</th>
            <th>Efic. xG</th>
            <th>Assist.</th>
          </tr>
        </thead>
        <tbody>
          ${itens.map(a => {
            const val = a.valor_metrica;
            const pctBar = Math.min(100, Math.max(4, Math.abs(Number(val || 0)) / maxEsc * 100));
            const corVal = corValorMetrica(val, m.formato);
            const corXg = (a.xg_diff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)';
            return `
              <tr>
                <td><span class="sm-rank-num">${a.rank}</span></td>
                <td>
                  <a class="sm-cell-player" href="/jogador/${a.id_jogador}">
                    ${avatarJogador(a.url_foto, a.nome_jogador, 'xs')}
                    <div>
                      <strong>${esc(a.nome_jogador)}</strong>
                      <small>${esc(a.campeonato || '')}${a.em_treino ? ' · Treino 900+' : ' · Teste'}</small>
                    </div>
                  </a>
                </td>
                <td>
                  <a class="sm-cell-club" href="/clube/${a.id_clube}">
                    ${escudoClube(a.url_escudo, a.clube, 'xs')}
                    <span>${esc(a.clube || '—')}</span>
                  </a>
                </td>
                <td>${esc(a.posicao)}</td>
                <td>${badgeIdade(a.idade)}</td>
                <td>${fmtInt(a.minutos)}' <span class="df-muted">(${a.jogos}j)</span></td>
                <td>
                  <div style="display:flex;align-items:center;gap:8px;">
                    <span class="sm-bar-track"><span class="sm-bar-fill" style="width:${pctBar.toFixed(0)}%;background:${corVal}"></span></span>
                    <strong style="color:${corVal};font-size:13.5px;">${fmtValorMetrica(val, m.formato)}</strong>
                  </div>
                </td>
                <td><span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span></td>
                <td><strong>${a.gols}</strong></td>
                <td>${a.xg != null ? fmtNum(a.xg, 1) : '—'}</td>
                <td><strong style="color:${corXg}">${a.xg_diff != null ? `${a.xg_diff > 0 ? '+' : ''}${fmtNum(a.xg_diff, 1)}` : '—'}</strong></td>
                <td>${a.assistencias}</td>
              </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;
}

function render(data) {
  const f = data.filtros || { ligas: [], temporadas: [], clubes: [], posicoes: [] };
  const grupos = agruparCatalogo(data.catalogo_metricas);
  const m = data.metrica || {};

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> CENTRAL DE RANKINGS · BIGQUERY</div>
        <h1>Rankings Completos</h1>
        <p>Todas as métricas coletivas e individuais do site em formato de ranking, paginadas em 20 linhas por página.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <button type="button" class="df-pill ${state.escopo === 'coletivo' ? 'active' : ''}" data-escopo="coletivo">Coletivo (Clubes)</button>
        <button type="button" class="df-pill ${state.escopo === 'individual' ? 'active' : ''}" data-escopo="individual">Individual (Jogadores)</button>
      </div>
    </section>

    <section class="sm-filter-bar" aria-label="Filtros do ranking">
      <div class="sm-field" style="min-width:260px;flex:1.2;">
        <label for="r-metrica">Métrica do Ranking (${data.catalogo_metricas?.length || 0} disponíveis)</label>
        <select id="r-metrica">
          ${grupos.map(([cat, lista]) => `
            <optgroup label="${esc(cat)}">
              ${lista.map(opt => `<option value="${esc(opt.chave)}" ${opt.chave === m.chave ? 'selected' : ''}>${esc(opt.label)}</option>`).join('')}
            </optgroup>`).join('')}
        </select>
      </div>

      <div class="sm-field" style="min-width:130px;">
        <label for="r-ordem">Ordenação</label>
        <select id="r-ordem">
          <option value="desc" ${data.ordem === 'desc' ? 'selected' : ''}>Maior → Menor</option>
          <option value="asc" ${data.ordem === 'asc' ? 'selected' : ''}>Menor → Maior</option>
        </select>
      </div>

      <div class="sm-field">
        <label for="r-liga">Campeonato</label>
        <select id="r-liga">
          <option value="">Todos</option>
          ${f.ligas.map(l => `<option value="${l.id_campeonato}" ${String(state.campeonato_id) === String(l.id_campeonato) ? 'selected' : ''}>${esc(l.campeonato)} (${esc(l.pais)} · ${l.divisao}ª)</option>`).join('')}
        </select>
      </div>

      <div class="sm-field">
        <label for="r-temp">Temporada</label>
        <select id="r-temp">
          <option value="">Todas</option>
          ${f.temporadas.map(t => `<option value="${esc(t)}" ${state.temporada === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>

      <div class="sm-field">
        <label for="r-clube">Clube</label>
        <select id="r-clube">
          <option value="">Todos</option>
          ${f.clubes.map(c => `<option value="${c.id_clube}" ${String(state.clube_id) === String(c.id_clube) ? 'selected' : ''}>${esc(c.clube)}</option>`).join('')}
        </select>
      </div>

      ${state.escopo === 'coletivo' ? `
        <div class="sm-field" style="min-width:110px;">
          <label for="r-minj">Mín. Jogos</label>
          <select id="r-minj">
            ${[['1', '1+'], ['5', '5+'], ['10', '10+'], ['20', '20+'], ['38', '38+']].map(([v, l]) => `<option value="${v}" ${state.min_jogos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
        </div>
      ` : `
        <div class="sm-field">
          <label for="r-pos">Posição</label>
          <select id="r-pos">
            <option value="">Todas</option>
            ${f.posicoes.map(p => `<option value="${esc(p)}" ${state.posicao === p ? 'selected' : ''}>${esc(p)}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field">
          <label for="r-faixa">Faixa Etária</label>
          <select id="r-faixa">
            <option value="todas" ${state.faixa_etaria === 'todas' ? 'selected' : ''}>Todas as idades</option>
            <option value="sub21" ${state.faixa_etaria === 'sub21' ? 'selected' : ''}>Jovens (&lt; 21 anos)</option>
            <option value="22_25" ${state.faixa_etaria === '22_25' ? 'selected' : ''}>Jovens (22–25 anos)</option>
            <option value="jovens" ${state.faixa_etaria === 'jovens' ? 'selected' : ''}>Todos Jovens (≤ 25 anos)</option>
            <option value="26_plus" ${state.faixa_etaria === '26_plus' ? 'selected' : ''}>Experientes (26+ · Inspiração)</option>
          </select>
        </div>
        <div class="sm-field" style="min-width:125px;">
          <label for="r-minm">Mín. Minutos</label>
          <select id="r-minm">
            ${[['0', 'Qualquer'], ['180', '180+ min'], ['450', '450+ min'], ['900', '900+ (Treino)'], ['1800', '1.800+ min']].map(([v, l]) => `<option value="${v}" ${state.min_minutos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field sm-field-grow">
          <label for="r-jog">Jogador</label>
          <input id="r-jog" type="search" value="${esc(state.jogador)}" placeholder="Filtrar por nome do jogador...">
        </div>
      `}
    </section>

    <section class="sm-card">
      <div class="sm-card-head">
        <div>
          <div class="df-overline">${esc(m.cat || '')} · ${state.escopo === 'coletivo' ? 'RANKING COLETIVO' : 'RANKING INDIVIDUAL'}</div>
          <h2 style="margin-top:4px;">${esc(m.label || '')}</h2>
          <small>${esc(m.desc || '')}</small>
        </div>
        <span class="df-count">${fmtInt(data.total)} no ranking</span>
      </div>

      ${state.escopo === 'coletivo' ? renderTabelaColetivo(data) : renderTabelaIndividual(data)}
      ${renderPaginacao(data)}
    </section>
  `;

  root.querySelectorAll('[data-escopo]').forEach(btn => btn.addEventListener('click', () => {
    const novo = btn.dataset.escopo;
    if (novo === state.escopo) return;
    state.escopo = novo;
    state.metrica = 'xg_diff';
    state.ordem = '';
    state.pagina = 1;
    carregar();
  }));

  root.querySelector('#r-metrica')?.addEventListener('change', ev => {
    state.metrica = ev.target.value;
    state.ordem = '';
    state.pagina = 1;
    carregar();
  });

  root.querySelector('#r-ordem')?.addEventListener('change', ev => {
    state.ordem = ev.target.value;
    state.pagina = 1;
    carregar();
  });

  root.querySelector('#r-liga')?.addEventListener('change', ev => {
    state.campeonato_id = ev.target.value;
    state.temporada = '';
    state.clube_id = '';
    state.pagina = 1;
    carregar();
  });

  for (const [id, key] of [
    ['r-temp', 'temporada'], ['r-clube', 'clube_id'], ['r-pos', 'posicao'],
    ['r-faixa', 'faixa_etaria'], ['r-minm', 'min_minutos'], ['r-minj', 'min_jogos'],
  ]) {
    root.querySelector(`#${id}`)?.addEventListener('change', ev => {
      state[key] = ev.target.value;
      state.pagina = 1;
      carregar();
    });
  }

  let tBusca;
  const inpJog = root.querySelector('#r-jog');
  inpJog?.addEventListener('input', () => {
    clearTimeout(tBusca);
    tBusca = setTimeout(() => {
      state.jogador = inpJog.value.trim();
      state.pagina = 1;
      carregar();
    }, 320);
  });

  root.querySelectorAll('[data-pag]').forEach(btn => btn.addEventListener('click', () => {
    const p = Number(btn.dataset.pag);
    if (!p || p === state.pagina) return;
    state.pagina = p;
    carregar();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }));
}

async function carregar() {
  const p = new URLSearchParams();
  p.set('escopo', state.escopo);
  if (state.metrica) p.set('metrica', state.metrica);
  if (state.ordem) p.set('ordem', state.ordem);
  if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
  if (state.temporada) p.set('temporada', state.temporada);
  if (state.clube_id) p.set('clube_id', state.clube_id);
  if (state.escopo === 'coletivo') {
    p.set('min_jogos', state.min_jogos);
  } else {
    if (state.posicao) p.set('posicao', state.posicao);
    if (state.jogador) p.set('jogador', state.jogador);
    if (state.faixa_etaria) p.set('faixa_etaria', state.faixa_etaria);
    p.set('min_minutos', state.min_minutos);
  }
  p.set('pagina', String(state.pagina));

  try {
    const res = await fetch(`/api/rankings?${p}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar rankings</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
