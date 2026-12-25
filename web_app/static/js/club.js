/* Futebol em Dados — Perfil do Clube (Escudo, Elenco com Fotos & Projeção de Jovens) */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, badgeIdade, montarEditorNome
} from './ui.js';
import { abrirGeradorPublicacao } from './publicacao.js?v=fd-v4';

const root = document.getElementById('conteudo');
const idClube = Number(location.pathname.split('/').filter(Boolean).pop());
let tempAtiva = new URLSearchParams(location.search).get('temporada') || '';
let filtroElenco = 'todos';

function render(data) {
  const c = data.clube;
  const r = data.resumo || {};
  document.title = `${c.clube} | Futebol em Dados`;

  const elencoAll = data.elenco || [];
  const elenco = filtroElenco === 'sub21'
    ? elencoAll.filter(e => e.idade != null && e.idade <= 21)
    : filtroElenco === 'jovens'
    ? elencoAll.filter(e => e.idade != null && e.idade <= 25)
    : elencoAll;

  const corTier = r.tier?.cor || '#4ad7a0';
  const temScore = r.score_atual != null;

  root.innerHTML = `
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        ${escudoClube(c.url_escudo, c.clube, 'xl')}
        <div class="sm-hero-title">
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:4px;">
            ${r.tier ? `<span class="sm-tier-pill" style="color:${corTier}">${esc(r.tier.label)}</span>` : ''}
            <span class="df-count">${esc(r.campeonato || 'Clube')} · ${r.divisao || 1}ª Div.</span>
            <span class="df-count">${esc(c.pais || '')}</span>
          </div>
          <div id="sm-nome-clube-slot"></div>
          <div class="sm-hero-sub">
            <span>${r.jogos || 0} jogos · ${r.vitorias || 0}V ${r.empates || 0}E ${r.derrotas || 0}D · ${r.gols_pro || 0}:${r.gols_contra || 0} gols</span>
          </div>
        </div>
      </div>

      <div class="sm-hero-right">
        ${temScore ? `
          <div class="sm-hero-gauges">
            <div class="sm-gauge-box" title="Mediana do Score Atual de ${r.qtd_atletas_score || 0} atletas do elenco (Média: ${r.score_atual_media != null ? fmtNum(r.score_atual_media, 1) : '—'})">
              <span>Score Atual</span>
              <strong>${fmtNum(r.score_atual, 1)}</strong>
              <small>Mediana · ${r.qtd_atletas_score || 0} atletas</small>
            </div>
            <div class="sm-gauge-box" style="border-color:${corTier}" title="Mediana do Teto Projetado do elenco (Média: ${r.potencial_media != null ? fmtNum(r.potencial_media, 1) : '—'})">
              <span>Teto Projetado</span>
              <strong style="color:${corTier}">${r.potencial != null ? fmtNum(r.potencial, 1) : '—'}</strong>
              <small>Média ${r.score_atual_media != null ? fmtNum(r.score_atual_media, 1) : '—'} · Elenco</small>
            </div>
          </div>` : ''}
        <button type="button" class="sm-pub-btn" id="sm-gerar-publicacao">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 16l.9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9L19 16z"/></svg>
          Gerar publicação
        </button>
      </div>

      <div class="sm-hero-seasons">
        ${(data.temporadas || []).map(t => `<button type="button" class="df-pill ${data.temporada === t ? 'active' : ''}" data-temp="${esc(t)}">${esc(t)}</button>`).join('')}
      </div>
    </section>

    <section class="df-kpis" style="margin-bottom:18px;">
      <div class="df-kpi">
        <div class="df-kpi-label">Rating & Eficiência xG</div>
        <div class="df-kpi-value" style="color:${(r.xg_diff ?? 0) >= 0 ? 'var(--df-win)' : 'var(--df-loss)'}">${r.xg_diff != null ? `${r.xg_diff > 0 ? '+' : ''}${fmtNum(r.xg_diff, 1)}` : fmtNum(r.rating_medio, 2)}</div>
        <div class="df-kpi-foot">Rating ${fmtNum(r.rating_medio, 2)} · xG ${fmtNum(r.xg_pro, 1)} (${r.xg_eficiencia != null ? `${fmtNum(r.xg_eficiencia, 2)}x` : '—'}) · Posse ${r.posse_media != null ? `${fmtNum(r.posse_media, 1)}%` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Domínio (Saldo xG & xPTS)</div>
        <div class="df-kpi-value">${r.xg_saldo_jogo != null ? `${r.xg_saldo_jogo > 0 ? '+' : ''}${fmtNum(r.xg_saldo_jogo, 2)}` : fmtNum(r.xg_jogo, 2)}</div>
        <div class="df-kpi-foot">xPTS/j: ${r.xpts_jogo != null ? fmtNum(r.xpts_jogo, 2) : '—'} · PPDA: ${r.ppda != null ? fmtNum(r.ppda, 1) : '—'} · Field Tilt: ${r.field_tilt_pct != null ? `${fmtNum(r.field_tilt_pct, 1)}%` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Jovens (&lt; 21a e ≤ 25a)</div>
        <div class="df-kpi-value" style="color:var(--df-win)">${fmtNum(r.pct_min_sub25 ?? r.pct_min_sub23, 1)}%</div>
        <div class="df-kpi-foot">Sub-21: ${r.pct_min_sub21 != null ? `${fmtNum(r.pct_min_sub21, 1)}%` : '—'} · Idade média: ${r.idade_media_elenco ? `${fmtNum(r.idade_media_elenco, 1)}a` : '—'}</div>
      </div>
      <div class="df-kpi">
        <div class="df-kpi-label">Intensidade Física</div>
        <div class="df-kpi-value">${r.km_jogo ? `${fmtNum(r.km_jogo, 1)} km` : '—'}</div>
        <div class="df-kpi-foot">${r.pct_vit_correu_mais != null ? `${fmtNum(r.pct_vit_correu_mais, 1)}% vitórias correndo +` : (r.sprints_jogo ? `${fmtInt(r.sprints_jogo)} sprints/jogo` : 'Dados físicos coletivos')}</div>
      </div>
    </section>

    <section class="sm-card" style="margin-bottom:16px;">
      <div class="sm-card-head">
        <div><h2>Elenco & Jovens Talentos (${esc(data.temporada || '')})</h2><small>${elenco.length} atleta(s) exibidos</small></div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button type="button" class="df-pill ${filtroElenco === 'todos' ? 'active' : ''}" data-ef="todos">Todo o Elenco (${elencoAll.length})</button>
          <button type="button" class="df-pill ${filtroElenco === 'sub21' ? 'active' : ''}" data-ef="sub21">Sub-21 (${elencoAll.filter(e => e.idade != null && e.idade <= 21).length})</button>
          <button type="button" class="df-pill ${filtroElenco === 'jovens' ? 'active' : ''}" data-ef="jovens">Jovens ≤ 25a (${elencoAll.filter(e => e.idade != null && e.idade <= 25).length})</button>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Atleta</th><th>Posição</th><th>Idade</th><th>Jogos</th><th>Min</th><th>Rating</th><th>G</th><th>A</th><th>xG</th><th>Atual</th><th>Projeção</th><th>Perfil / Tier</th><th>Mercado</th></tr></thead>
          <tbody>
            ${elenco.map(e => {
              const cor = e.tier?.cor || '#4ad7a0';
              return `
                <tr>
                  <td>
                    <a class="sm-cell-player" href="/jogador/${e.id_jogador}">
                      ${avatarJogador(e.url_foto, e.nome_jogador, 'sm')}
                      <div>
                        <strong>${e.camisa ? `#${e.camisa} ` : ''}${esc(e.nome_jogador)}</strong>
                        <small>${esc(e.nacionalidade || '')}${e.arquetipo ? ` · ${esc(e.arquetipo)}` : ''}</small>
                      </div>
                    </a>
                  </td>
                  <td>${esc(e.posicao || '—')}</td>
                  <td>${badgeIdade(e.idade)}</td>
                  <td>${e.jogos} <span class="df-muted">(${e.titular}t)</span></td>
                  <td>${fmtInt(e.minutos)}'</td>
                  <td><span class="sm-rate ${ratingClass(e.rating)}">${fmtNum(e.rating, 2)}</span></td>
                  <td><strong>${e.gols}</strong></td>
                  <td>${e.assistencias}</td>
                  <td>${fmtNum(e.xg, 2)}</td>
                  <td>${e.score_atual != null ? fmtNum(e.score_atual, 1) : '—'}</td>
                  <td><strong style="color:${cor}">${e.potencial != null ? fmtNum(e.potencial, 1) : '—'}</strong></td>
                  <td>${e.tier ? `<span class="sm-tier-pill" style="color:${cor}">${esc(e.tier.label)}</span>` : '—'}</td>
                  <td>${fmtMoney(e.valor_mercado)}</td>
                </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>
    </section>

    <section class="sm-card">
      <div class="sm-card-head"><div><h2>Últimas Partidas</h2><small>${esc(c.clube)} (${esc(data.temporada || '')})</small></div></div>
      ${(data.jogos || []).map(j => `
        <a class="sm-match-card" href="/jogo/${j.id_jogo}">
          <span class="df-muted sm-hide-sm" style="font-size:11px;">${fmtDate(j.data_partida)}</span>
          <span class="sm-team-r"><span>${esc(j.mandante)}</span>${escudoClube(j.escudo_mandante, j.mandante, 'sm')}</span>
          <span class="sm-score-pill">${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</span>
          <span class="sm-team-l">${escudoClube(j.escudo_visitante, j.visitante, 'sm')}<span>${esc(j.visitante)}</span></span>
          <span class="df-muted sm-hide-sm" style="font-size:11px;text-align:right;">${esc(j.campeonato)}</span>
        </a>`).join('')}
    </section>
  `;

  montarEditorNome(root.querySelector('#sm-nome-clube-slot'), {
    nomeAtual: c.clube,
    endpoint: `/api/clube/${c.id_clube}/nome`,
    rotulo: 'nome do clube',
    onSalvo: novo => {
      c.clube = novo;
      document.title = `${novo} | Futebol em Dados`;
    },
  });

  root.querySelector('#sm-gerar-publicacao')?.addEventListener('click', () => {
    abrirGeradorPublicacao({
      tipo: 'clube',
      data,
      temporadaAtual: data.temporada || '',
    });
  });

  root.querySelectorAll('[data-temp]').forEach(b => b.addEventListener('click', () => { tempAtiva = b.dataset.temp; carregar(); }));
  root.querySelectorAll('[data-ef]').forEach(b => b.addEventListener('click', () => { filtroElenco = b.dataset.ef; render(data); }));
}

async function carregar() {
  try {
    const q = tempAtiva ? `?temporada=${encodeURIComponent(tempAtiva)}` : '';
    const res = await fetch(`/api/clube/${idClube}${q}`);
    if (!res.ok) throw new Error('Clube não encontrado.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar clube</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
