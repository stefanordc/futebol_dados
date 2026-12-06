/* ScoutMatch — Laboratório de Estatísticas (Atletas, Clubes & Técnicos) */
import {
  esc, fmtNum, fmtInt, ratingClass,
  avatarJogador, escudoClube, badgeIdade
} from './ui.js';

const root = document.getElementById('conteudo');
const state = {
  aba: 'atletas', // 'atletas' | 'clubes' | 'tecnicos'
  bloco: 'ofensivo', // 'ofensivo' | 'criacao' | 'progressao' | 'defesa' | 'fisico'
  campeonato_id: '',
  temporada: '',
  posicao: '',
  so_sub23: false,
  min_minutos: '180',
};
let ligasCache = [];

async function carregar() {
  try {
    if (!ligasCache.length) {
      const rl = await fetch('/api/ligas');
      ligasCache = (await rl.json()).ligas || [];
    }

    const p = new URLSearchParams();
    if (state.campeonato_id) p.set('campeonato_id', state.campeonato_id);
    if (state.temporada) p.set('temporada', state.temporada);

    let payload;
    if (state.aba === 'atletas') {
      if (state.so_sub23) p.set('idade_max', '23');
      else p.set('todas_idades', 'true');
      if (state.posicao) p.set('posicao', state.posicao);
      p.set('min_minutos', state.min_minutos);
      p.set('limite', '100');
      const ordMap = { ofensivo: 'ga_p90', criacao: 'assistencias_p90', progressao: 'score_atual', defesa: 'score_atual', fisico: 'score_atual' };
      p.set('ordenar', ordMap[state.bloco] || 'rating');
      payload = await (await fetch(`/api/talentos?${p}`)).json();
    } else if (state.aba === 'clubes') {
      payload = await (await fetch(`/api/clubes?${p}`)).json();
    } else {
      payload = await (await fetch(`/api/stats/tecnicos?${p}`)).json();
    }
    render(payload);
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar estatísticas</h3><p>${esc(err.message)}</p></div>`;
  }
}

function renderTabelaAtletas(itens) {
  let cols = [];
  if (state.bloco === 'ofensivo') {
    cols = [['Gols', a => a.gols], ['G/90', a => fmtNum(a.p90.gols, 2)], ['xG/90', a => fmtNum(a.p90.xg, 2)], ['G+A/90', a => fmtNum(a.p90.ga, 2)], ['Chutes/90', a => fmtNum(a.p90.finalizacoes, 2)], ['No Gol/90', a => fmtNum(a.p90.finalizacoes_no_gol, 2)]];
  } else if (state.bloco === 'criacao') {
    cols = [['Assist.', a => a.assistencias], ['A/90', a => fmtNum(a.p90.assistencias, 2)], ['xA/90', a => fmtNum(a.p90.xa, 2)], ['P. Dec./90', a => fmtNum(a.p90.passes_decisivos, 2)], ['Passes/90', a => fmtNum(a.p90.passes_certos, 1)], ['Acerto %', a => `${fmtNum(a.p90.acerto_passe_pct, 1)}%`]];
  } else if (state.bloco === 'progressao') {
    cols = [['Dribles/90', a => fmtNum(a.p90.dribles_certos, 2)], ['Cond. Prog./90', a => fmtNum(a.p90.conducoes_progressivas, 2)], ['Prog. (m/90)', a => fmtNum(a.p90.progressao_m, 0)], ['P. Terço Fin.', a => fmtNum(a.p90.passes_terco_final, 1)], ['Ações Bola/90', a => fmtNum(a.p90.acoes_com_bola, 1)]];
  } else if (state.bloco === 'defesa') {
    cols = [['Desarmes/90', a => fmtNum(a.p90.desarmes, 2)], ['Intercep./90', a => fmtNum(a.p90.interceptacoes, 2)], ['Recup./90', a => fmtNum(a.p90.recuperacoes_bola, 2)], ['Cortes/90', a => fmtNum(a.p90.cortes, 2)], ['Duelos/90', a => fmtNum(a.p90.duelos_ganhos, 2)], ['Efic. Duelos', a => `${fmtNum(a.p90.pct_duelos, 1)}%`]];
  } else {
    cols = [['Dist. (km/90)', a => a.p90.distancia_km != null ? fmtNum(a.p90.distancia_km, 2) : '—'], ['Sprints/90', a => a.p90.sprints != null ? fmtNum(a.p90.sprints, 1) : '—'], ['Vel. Máx. km/h', a => a.p90.vel_max_kmh != null ? fmtNum(a.p90.vel_max_kmh, 1) : '—'], ['Minutos', a => `${fmtInt(a.minutos)}'`]];
  }

  return `
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;">
      ${[['ofensivo', 'Ofensivo'], ['criacao', 'Criação & Passes'], ['progressao', 'Dribles & Progressão'], ['defesa', 'Defesa & Duelos'], ['fisico', 'Dados Físicos']].map(([k, l]) =>
        `<button type="button" class="df-pill ${state.bloco === k ? 'active' : ''}" data-bloco="${k}">${l}</button>`
      ).join('')}
    </div>
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>#</th><th>Atleta</th><th>Clube</th><th>Idade</th><th>Min</th><th>Rating</th><th>Projeção</th>${cols.map(([h]) => `<th>${h}</th>`).join('')}</tr></thead>
        <tbody>
          ${itens.map((a, i) => `
            <tr>
              <td class="df-muted">${i + 1}</td>
              <td><a class="sm-cell-player" href="/jogador/${a.id_jogador}">${avatarJogador(a.url_foto, a.nome_jogador, 'xs')}<div><strong>${esc(a.nome_jogador)}</strong><small>${esc(a.posicao)}</small></div></a></td>
              <td><a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'xs')} ${esc(a.clube)}</a></td>
              <td>${badgeIdade(a.idade)}</td>
              <td>${fmtInt(a.minutos)}'</td>
              <td><span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span></td>
              <td><strong style="color:${a.tier?.cor || '#4ad7a0'}">${fmtNum(a.potencial, 1)}</strong></td>
              ${cols.map(([, fn]) => `<td>${fn(a)}</td>`).join('')}
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

function renderTabelaClubes(clubes) {
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>#</th><th>Clube</th><th>Campeonato</th><th>Jogos</th><th>Rating</th><th>Posse %</th><th>xG / j</th><th>km / j</th><th>Sprints / j</th><th>Idade Méd.</th><th>Min Sub-23</th></tr></thead>
        <tbody>
          ${clubes.map((c, i) => `
            <tr>
              <td class="df-muted">${i + 1}</td>
              <td><a class="sm-cell-club" href="/clube/${c.id_clube}">${escudoClube(c.url_escudo, c.clube, 'sm')} ${esc(c.clube)}</a></td>
              <td>${esc(c.campeonato || '')} (${c.divisao || 1}ª)</td>
              <td>${c.jogos}</td>
              <td><span class="sm-rate ${ratingClass(c.rating_medio)}">${fmtNum(c.rating_medio, 2)}</span></td>
              <td>${c.posse_media != null ? `${fmtNum(c.posse_media, 1)}%` : '—'}</td>
              <td>${fmtNum(c.xg_jogo, 2)}</td>
              <td>${c.km_jogo != null ? fmtNum(c.km_jogo, 1) : '—'}</td>
              <td>${c.sprints_jogo != null ? fmtInt(c.sprints_jogo) : '—'}</td>
              <td>${c.idade_media ? `${fmtNum(c.idade_media, 1)}a` : '—'}</td>
              <td><strong style="color:var(--df-win)">${c.pct_min_sub23 != null ? `${fmtNum(c.pct_min_sub23, 1)}%` : '—'}</strong></td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

function renderTabelaTecnicos(tecnicos) {
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>#</th><th>Técnico</th><th>Último Clube</th><th>Campeonato</th><th>Jogos</th><th>V-E-D</th><th>Gols</th><th>Aprov. %</th><th>Idade Méd. Escalada</th><th>Min Sub-23</th></tr></thead>
        <tbody>
          ${tecnicos.map((t, i) => `
            <tr>
              <td class="df-muted">${i + 1}</td>
              <td><div class="sm-cell-player">${avatarJogador(t.url_foto, t.nome_tecnico, 'xs')}<strong>${esc(t.nome_tecnico)}</strong></div></td>
              <td><a class="sm-cell-club" href="/clube/${t.id_clube}">${escudoClube(t.url_escudo, t.clube, 'xs')} ${esc(t.clube)}</a></td>
              <td>${esc(t.campeonato || '')}</td>
              <td>${t.jogos}</td>
              <td>${t.vitorias}-${t.empates}-${t.derrotas}</td>
              <td>${t.gols_pro}:${t.gols_contra}</td>
              <td><strong style="color:var(--df-orange)">${fmtNum(t.aproveitamento_pct, 1)}%</strong></td>
              <td>${t.idade_media_escalada ? `${fmtNum(t.idade_media_escalada, 1)}a` : '—'}</td>
              <td><strong style="color:var(--df-win)">${t.pct_min_sub23 != null ? `${fmtNum(t.pct_min_sub23, 1)}%` : '—'}</strong></td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

function render(payload) {
  const ligaSel = ligasCache.find(l => String(l.id_campeonato) === String(state.campeonato_id));
  const temps = ligaSel ? (ligaSel.temporadas || []) : [...new Set(ligasCache.flatMap(l => l.temporadas || []))].sort().reverse();

  let corpo = '';
  if (state.aba === 'atletas') corpo = renderTabelaAtletas(payload.itens || []);
  else if (state.aba === 'clubes') corpo = renderTabelaClubes(payload.clubes || []);
  else corpo = renderTabelaTecnicos(payload.itens || []);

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
      ${state.aba === 'atletas' ? `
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
            ${[['90', '90+'], ['180', '180+'], ['450', '450+'], ['900', '900+']].map(([v, l]) => `<option value="${v}" ${state.min_minutos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
        </div>
        <div class="sm-field">
          <label>Recorte Etário</label>
          <button type="button" class="df-pill ${state.so_sub23 ? 'active' : ''}" id="s-u23">${state.so_sub23 ? '✓ Apenas Sub-23' : 'Todos (filtrar Sub-23)'}</button>
        </div>
      ` : ''}
    </section>

    <section class="sm-card">${corpo}</section>
  `;

  root.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => { state.aba = b.dataset.aba; carregar(); }));
  root.querySelectorAll('[data-bloco]').forEach(b => b.addEventListener('click', () => { state.bloco = b.dataset.bloco; carregar(); }));
  root.querySelector('#s-liga').addEventListener('change', ev => { state.campeonato_id = ev.target.value; state.temporada = ''; carregar(); });
  root.querySelector('#s-temp').addEventListener('change', ev => { state.temporada = ev.target.value; carregar(); });
  root.querySelector('#s-pos')?.addEventListener('change', ev => { state.posicao = ev.target.value; carregar(); });
  root.querySelector('#s-min')?.addEventListener('change', ev => { state.min_minutos = ev.target.value; carregar(); });
  root.querySelector('#s-u23')?.addEventListener('click', () => { state.so_sub23 = !state.so_sub23; carregar(); });
}

carregar();
