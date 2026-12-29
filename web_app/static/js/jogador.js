/* Futebol em Dados — Perfil Estatístico Completo + Dossiê de Talentos, Projeção de Carreira & Simulador de Transferência */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade, badgeTendencia, badgePapelModelo,
  bandeiraPais, fmtAltura,
  svgRadar, svgCurvaProjecao, svgShotmapSofascore, svgGolMapaChutes, legendaShotmap, montarEditorNome
} from './ui.js?v=fd-v7';
import { disposeAllCharts, renderCoreLineCharts, renderFullAnalyticsCharts } from './jogador-charts.js?v=fd-v7';
import { abrirGeradorPublicacao } from './publicacao.js?v=fd-v5';

const root = document.getElementById('conteudo');
const idJogador = Number(location.pathname.split('/').filter(Boolean).pop());
const urlParams = new URLSearchParams(location.search);
let temporadaAtiva = urlParams.get('temporada') || '';
let clubeAtivo = urlParams.get('clube_id') || '';
let opcoesTransf = null;
let simulacaoAtual = null;
let ultimoPayload = null;
let paginaPartidas = 1;
const PARTIDAS_POR_PAGINA = 20;
let filtroShotmap = 'todas'; // 'todas' | 'gol' | 'certas' | 'erradas' | 'trave'
let filtroGol = { desfecho: '', corpo: '', situacao: '', regiao: '' };

function metricTile(label, val, sub = '', cor = '') {
  return `<div class="sm-metric-tile"><span>${esc(label)}</span><strong${cor ? ` style="color:${cor}"` : ''}>${val}</strong>${sub ? `<small>${esc(sub)}</small>` : ''}</div>`;
}

function fmtSigned(v, d = 2) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${fmtNum(n, d)}`;
}

function corSigned(v) {
  if (v === null || v === undefined) return '';
  const n = Number(v);
  if (n > 0.01) return 'var(--df-win)';
  if (n < -0.01) return 'var(--df-loss)';
  return '';
}

function renderResultadoTransferencia(sim) {
  if (!sim) return '';
  const p = sim.projecao;
  const a1 = p.ano1;
  const cs = p.consolidado;
  const corr = sim.corredor || {};
  const precs = corr.precedentes || [];

  return `
    <div style="margin-top:16px;display:grid;gap:16px;">
      <div style="padding:14px 16px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border);display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;">
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
          <span class="sm-cell-club">${escudoClube(sim.origem.url_escudo, sim.origem.clube, 'sm')} ${esc(sim.origem.clube || 'Origem')} <small class="df-muted">(${esc(sim.origem.campeonato || '')} · F.${fmtNum(sim.origem.forca_liga, 0)})</small></span>
          <strong style="color:var(--df-orange);font-size:16px;">→</strong>
          <span class="sm-cell-club">${sim.destino.url_escudo ? escudoClube(sim.destino.url_escudo, sim.destino.clube, 'sm') : logoLiga(sim.destino.url_liga, sim.destino.campeonato, 'sm')} <strong>${esc(sim.destino.clube)}</strong> <small class="df-muted">(${esc(sim.destino.campeonato)} ${sim.destino.divisao}ª Div. · F.${fmtNum(sim.destino.forca_liga, 0)})</small></span>
        </div>
        <span class="sm-tier-pill" style="color:${p.cor_papel}">${esc(p.papel_esperado)} · ${p.prob_titular_pct}% aderência</span>
      </div>

      <p style="margin:0;font-size:13px;color:var(--df-secondary);line-height:1.55;">${esc(p.sintese)}</p>

      <div class="sm-grid-3" style="margin-bottom:0;">
        <div class="sm-gauge-box" style="text-align:left;">
          <span>Momento Atual (${esc(sim.origem.clube || 'Clube')})</span>
          <strong style="font-size:26px;">${fmtNum(sim.atleta.rating_atual, 2)} <small style="font-size:13px;font-weight:700;">Rating</small></strong>
          <small>Score ${fmtNum(sim.atleta.score_atual, 1)} · Força Clube ${fmtNum(sim.origem.forca_clube, 0)}</small>
        </div>
        <div class="sm-gauge-box" style="text-align:left;border-color:var(--df-orange);">
          <span>Ano 1 · Adaptação (${esc(sim.destino.clube)})</span>
          <strong style="font-size:26px;color:var(--df-orange);">${fmtNum(a1.rating_esperado, 2)} <small style="font-size:13px;color:${corSigned(a1.delta_rating) || 'var(--df-muted)'}">(${fmtSigned(a1.delta_rating, 2)})</small></strong>
          <small>Score ${fmtNum(a1.score_esperado, 1)} (${fmtSigned(a1.delta_score, 1)}) · Banda ${fmtNum(a1.rating_conservador, 2)}–${fmtNum(a1.rating_teto, 2)}</small>
        </div>
        <div class="sm-gauge-box" style="text-align:left;border-color:var(--df-win);">
          <span>Ano 2–3 · Consolidado</span>
          <strong style="font-size:26px;color:var(--df-win);">${fmtNum(cs.rating_esperado, 2)} <small style="font-size:13px;color:${corSigned(cs.delta_rating) || 'var(--df-muted)'}">(${fmtSigned(cs.delta_rating, 2)})</small></strong>
          <small>Score ${fmtNum(cs.score_esperado, 1)} (${fmtSigned(cs.delta_score, 1)}) · Banda ${fmtNum(cs.rating_conservador, 2)}–${fmtNum(cs.rating_teto, 2)}</small>
        </div>
      </div>

      <div class="sm-grid-2" style="margin-bottom:0;">
        <div style="display:grid;gap:8px;align-content:start;">
          <strong style="font-size:12.5px;color:var(--df-secondary);">Decomposição do Impacto (Calibração Conservadora)</strong>
          ${(sim.decomposicao || []).map(d => `
            <div class="sm-decomp-row">
              <div>
                <strong style="display:block;font-size:12.5px;">${esc(d.fator)}</strong>
                <small class="df-muted">${esc(d.detalhe)}</small>
              </div>
              <div style="text-align:right;white-space:nowrap;">
                <strong style="color:${corSigned(d.delta_rating) || 'var(--df-secondary)'}">${fmtSigned(d.delta_rating, 2)} rat</strong>
                <small style="display:block;color:var(--df-muted);">${fmtSigned(d.delta_score, 1)} pts</small>
              </div>
            </div>`).join('')}
        </div>

        <div style="display:grid;gap:8px;align-content:start;">
          <strong style="font-size:12.5px;color:var(--df-secondary);">Métricas Projetadas por 90 min no Novo Clube</strong>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Métrica</th><th>Atual</th><th>Projetado</th><th>Variação</th></tr></thead>
              <tbody>
                ${(sim.metricas_projetadas || []).map(mp => `
                  <tr>
                    <td><strong>${esc(mp.label)}</strong></td>
                    <td class="df-muted">${fmtNum(mp.atual, 2)}</td>
                    <td><strong>${fmtNum(mp.projetado, 2)}</strong></td>
                    <td style="color:${corSigned(mp.delta_pct) || 'var(--df-muted)'}"><strong>${fmtSigned(mp.delta_pct, 1)}%</strong></td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div>
        <div class="sm-card-head" style="margin-bottom:10px;">
          <div>
            <strong style="font-size:14px;">Precedentes Históricos Reais · ${esc(corr.rotulo || '')} (${esc(sim.atleta.posicao)}s)</strong>
            <small style="display:block;color:var(--df-muted);">
              ${corr.total_precedentes
                ? `${corr.total_precedentes} atleta(s) mapeados${corr.total_mesmo_clube ? ` (${corr.total_mesmo_clube} no mesmo clube destino!)` : ''} · Evoluíram: ${fmtNum(corr.pct_evoluiu, 0)}% · Mantiveram: ${fmtNum(corr.pct_manteve, 0)}% · Dificuldade: ${fmtNum(corr.pct_dificuldade, 0)}% · Δ Rating médio: ${fmtSigned(corr.delta_rating_medio, 2)}`
                : 'Nenhum atleta da mesma posição registrou essa trajetória exata na base ainda (projeção feita pelo modelo estrutural liga + clube).'}
            </small>
          </div>
        </div>
        ${precs.length ? `
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Atleta</th><th>Trajetória Real</th><th>Idade</th><th>Rating Antes → Depois</th><th>Min Antes → Depois</th><th>Desfecho</th></tr></thead>
              <tbody>
                ${precs.map(pr => {
                  const corSt = pr.status_adaptacao === 'Evoluiu' ? 'var(--df-win)' : pr.status_adaptacao === 'Teve dificuldade' ? 'var(--df-loss)' : 'var(--df-chart-2)';
                  return `
                    <tr>
                      <td>
                        <a class="sm-cell-player" href="/jogador/${pr.id_jogador}">
                          ${avatarJogador(pr.url_foto, pr.nome_jogador, 'xs')}
                          <div>
                            <strong>${esc(pr.nome_jogador)}</strong>
                            ${pr.mesmo_clube_destino ? '<span class="sm-badge-same-club">★ Mesmo clube destino</span>' : `<small>${esc(pr.posicao)}</small>`}
                          </div>
                        </a>
                      </td>
                      <td>
                        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12px;">
                          <span class="sm-cell-club">${escudoClube(pr.url_escudo_origem, pr.clube_origem, 'xs')} ${esc(pr.clube_origem)}</span>
                          <span class="df-muted">→</span>
                          <span class="sm-cell-club">${escudoClube(pr.url_escudo_destino, pr.clube_destino, 'xs')} <strong>${esc(pr.clube_destino)}</strong></span>
                        </div>
                        <small class="df-muted">${esc(pr.temp_origem || '')} → ${esc(pr.temp_destino || '')}</small>
                      </td>
                      <td>${pr.idade_transferencia != null ? `${pr.idade_transferencia}a` : '—'}</td>
                      <td>
                        <span>${fmtNum(pr.rating_antes, 2)}</span> → <strong>${fmtNum(pr.rating_depois, 2)}</strong>
                        <strong style="color:${corSigned(pr.delta_rating) || 'var(--df-muted)'};margin-left:4px;">(${fmtSigned(pr.delta_rating, 2)})</strong>
                      </td>
                      <td class="df-muted">${fmtInt(pr.min_antes)}' → ${fmtInt(pr.min_depois)}'</td>
                      <td><strong style="color:${corSt}">${esc(pr.status_adaptacao)}</strong></td>
                    </tr>`;
                }).join('')}
              </tbody>
            </table>
          </div>` : ''}
      </div>
    </div>`;
}

function popularClubesDestino(ligaId, divisao) {
  const selClube = root.querySelector('#tr-clube');
  const avisoDiv = root.querySelector('#tr-aviso-div');
  if (!selClube || !opcoesTransf) return;

  const divNum = Math.max(1, parseInt(divisao || '1', 10) || 1);
  const clubes = (opcoesTransf.clubes || []).filter(c => {
    const okLiga = !ligaId || String(c.id_campeonato) === String(ligaId);
    const okDiv = Number(c.divisao || 1) === divNum;
    return okLiga && okDiv;
  });

  if (!ligaId) {
    selClube.innerHTML = '<option value="">Selecione uma liga primeiro…</option>';
    if (avisoDiv) avisoDiv.textContent = '';
    return;
  }

  if (!clubes.length) {
    selClube.innerHTML = `<option value="">Clube médio da ${divNum}ª Divisão (sem clubes desta divisão no banco)</option>`;
    if (avisoDiv) {
      avisoDiv.textContent = `Sem clubes cadastrados na ${divNum}ª divisão desta liga — a simulação aplicará o ajuste competitivo automático da ${divNum}ª divisão.`;
    }
  } else {
    selClube.innerHTML = `<option value="">Clube médio da liga (${divNum}ª Div.)</option>` +
      clubes.map(c => `<option value="${c.id_clube}">${esc(c.clube)} · Força ${fmtNum(c.forca_clube, 0)} (${esc(c.tier_clube)})</option>`).join('');
    if (avisoDiv) {
      avisoDiv.textContent = `${clubes.length} clube(s) encontrados na ${divNum}ª divisão.`;
    }
  }
}

async function inicializarSimulador(a) {
  const slot = root.querySelector('#sm-transfer-mount');
  if (!slot) return;
  try {
    if (!opcoesTransf) {
      const r = await fetch('/api/transferencia/opcoes');
      opcoesTransf = await r.json();
    }
    const ligas = opcoesTransf.ligas || [];
    slot.innerHTML = `
      <div class="sm-card-head">
        <div>
          <div class="df-overline">SIMULADOR DE TRANSFERÊNCIA · LIGA + DIVISÃO + CLUBE + CORREDOR HISTÓRICO</div>
          <h2 style="margin-top:4px;">Projetar Transferência de ${esc(a.nome_jogador)}</h2>
          <small>Selecione a liga destino, digite a divisão (os clubes são filtrados automaticamente) e estime o rendimento no novo contexto competitivo.</small>
        </div>
      </div>

      <div class="sm-transfer-controls">
        <div class="sm-field">
          <label for="tr-liga">1. Campeonato / Liga Destino</label>
          <select id="tr-liga">
            <option value="">Selecione uma liga…</option>
            ${ligas.map(l => `<option value="${l.id_campeonato}" data-div="${l.divisao || 1}">${esc(l.campeonato)} — ${esc(l.pais)} (Força ${fmtNum(l.forca, 0)})</option>`).join('')}
          </select>
        </div>

        <div class="sm-field" style="min-width:105px;">
          <label for="tr-divisao">2. Divisão</label>
          <input id="tr-divisao" type="number" min="1" max="5" step="1" value="1" placeholder="Ex: 1">
        </div>

        <div class="sm-field">
          <label for="tr-clube">3. Clube Destino (filtrado pela divisão)</label>
          <select id="tr-clube">
            <option value="">Selecione uma liga primeiro…</option>
          </select>
        </div>

        <div>
          <button type="button" class="df-primary-btn" id="tr-simular-btn" style="width:100%;min-height:42px;">Projetar Transferência</button>
        </div>
      </div>
      <div id="tr-aviso-div" class="df-muted" style="font-size:11.5px;margin-top:-8px;margin-bottom:8px;"></div>
      <div id="tr-resultado">${simulacaoAtual ? renderResultadoTransferencia(simulacaoAtual) : ''}</div>
    `;

    const selLiga = slot.querySelector('#tr-liga');
    const inpDiv = slot.querySelector('#tr-divisao');
    const selClube = slot.querySelector('#tr-clube');
    const btnSim = slot.querySelector('#tr-simular-btn');
    const resDiv = slot.querySelector('#tr-resultado');

    selLiga.addEventListener('change', () => {
      const opt = selLiga.selectedOptions[0];
      if (opt && opt.dataset.div) inpDiv.value = opt.dataset.div;
      popularClubesDestino(selLiga.value, inpDiv.value);
    });

    inpDiv.addEventListener('input', () => {
      popularClubesDestino(selLiga.value, inpDiv.value);
    });

    btnSim.addEventListener('click', async () => {
      if (!selLiga.value) {
        window.DF?.toast('Selecione a liga de destino primeiro.');
        return;
      }
      const divVal = Math.max(1, parseInt(inpDiv.value || '1', 10) || 1);
      btnSim.disabled = true;
      btnSim.textContent = 'Calculando corredor…';
      resDiv.innerHTML = '<div class="loading df-loading-state" style="padding:24px;border-radius:12px;text-align:center;">Mapeando precedentes históricos e calculando projeção de transferência…</div>';
      try {
        const qs = new URLSearchParams({
          jogador_id: String(a.id_jogador),
          campeonato_id: selLiga.value,
          divisao: String(divVal),
        });
        if (selClube.value) qs.set('clube_id', selClube.value);
        const r = await fetch(`/api/transferencia/simular?${qs}`);
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        simulacaoAtual = await r.json();
        resDiv.innerHTML = renderResultadoTransferencia(simulacaoAtual);
      } catch (err) {
        resDiv.innerHTML = `<div class="df-error"><h3>Erro na simulação</h3><p>${esc(err.message)}</p></div>`;
      } finally {
        btnSim.disabled = false;
        btnSim.textContent = 'Projetar Transferência';
      }
    });
  } catch (err) {
    slot.innerHTML = `<div class="df-muted">Simulador indisponível: ${esc(err.message)}</div>`;
  }
}

function renderSummaryCards(res, s) {
  const ehGk = Boolean(res.eh_goleiro);
  const golsMarcados = Number(res.gols || 0);
  const golsSofridos = Number(res.gols_sofridos || 0);
  const cards = [];

  cards.push(`
    <div class="sm-summary-card" style="--card-accent:rgba(117,190,245,.22)">
      <span class="sm-sum-label">Total de Jogos</span>
      <strong class="sm-sum-val" style="color:var(--df-chart-2)">${fmtInt(res.jogos)}</strong>
      <span class="sm-sum-sub">${fmtInt(res.jogos_titular)} titular · ${fmtInt(res.minutos)}' min${res.jogos_capitao > 0 ? ` · ${fmtInt(res.jogos_capitao)}× capitão` : ''}</span>
    </div>`);

  if (ehGk) {
    if (golsMarcados > 0) {
      cards.push(`
        <div class="sm-summary-card" style="--card-accent:rgba(74,215,160,.22)">
          <span class="sm-sum-label">Gols Marcados</span>
          <strong class="sm-sum-val" style="color:var(--df-win)">${fmtInt(golsMarcados)}</strong>
          <span class="sm-sum-sub">Goleiro artilheiro${s.gols_penalti > 0 ? ` · ${fmtInt(s.gols_penalti)} de pênalti` : ''}</span>
        </div>`);
    }
    cards.push(`
      <div class="sm-summary-card" style="--card-accent:rgba(255,115,133,.22)">
        <span class="sm-sum-label">Gols Sofridos</span>
        <strong class="sm-sum-val" style="color:var(--df-loss)">${fmtInt(golsSofridos)}</strong>
        <span class="sm-sum-sub">${fmtInt(s.defesas_goleiro || 0)} defesas · Gols evitados: ${fmtSigned(s.gols_evitados, 2)}</span>
      </div>`);
  } else {
    cards.push(`
      <div class="sm-summary-card" style="--card-accent:rgba(242,191,99,.22)">
        <span class="sm-sum-label">Gols</span>
        <strong class="sm-sum-val" style="color:var(--df-draw)">${fmtInt(golsMarcados)}</strong>
        <span class="sm-sum-sub">xG ${fmtNum(s.xg, 2)}${s.gols_penalti > 0 ? ` · ${fmtInt(s.gols_penalti)} de pênalti` : ''} · ${fmtInt(s.total_finalizacoes || 0)} chutes</span>
      </div>`);
  }

  cards.push(`
    <div class="sm-summary-card" style="--card-accent:rgba(187,160,255,.22)">
      <span class="sm-sum-label">Assistências</span>
      <strong class="sm-sum-val" style="color:var(--df-chart-4, #bba0ff)">${fmtInt(res.assistencias)}</strong>
      <span class="sm-sum-sub">xA ${fmtNum(s.xa, 2)} · ${fmtInt(s.passes_decisivos || 0)} passes decisivos</span>
    </div>`);

  cards.push(`
    <div class="sm-summary-card" style="--card-accent:rgba(255,118,46,.22)">
      <span class="sm-sum-label">Rating Médio</span>
      <strong class="sm-sum-val ${ratingClass(res.rating_medio)}" style="background:none;padding:0;">${res.rating_medio != null ? fmtNum(res.rating_medio, 2) : '—'}</strong>
      <span class="sm-sum-sub">${s.rating_max != null ? `Máx ${fmtNum(s.rating_max, 2)} · Mín ${fmtNum(s.rating_min, 2)}` : 'Avaliação SofaScore'}</span>
    </div>`);

  return `<section class="sm-player-summary-grid">${cards.join('')}</section>`;
}

function render(data) {
  ultimoPayload = data;
  disposeAllCharts();

  const a = data.perfil;
  const res = data.resumo_filtrado || {};
  const s = data.estatisticas_completas || {};
  const ehGk = Boolean(res.eh_goleiro);
  const temGoleiroStats = ehGk;
  const temGolMarcado = (data.graficos_linha?.por_temporada || []).some(t => Number(t.gols || 0) > 0);
  const temModelo = Boolean(a.tem_modelo_talento);

  document.title = `${a.nome_jogador} | Futebol em Dados`;
  const corTier = a.tier?.cor || '#4ad7a0';
  const radarAxes = (a.radar || []).map(r => r.label);
  const radarVals = (a.radar || []).map(r => r.valor);
  const p90 = a.p90 || {};
  const av = a.avancadas || {};
  const pr = data.projecao_resumo || {};
  const fins = data.finalizacoes || [];
  const golsShot = fins.filter(f => f.desfecho === 'Gol').length;
  const xgShot = fins.reduce((acc, f) => acc + Number(f.xg || 0), 0);

  const xgDiff = av.xg_diff;
  const xgEfic = av.xg_eficiencia;
  const xgotDiff = av.xgot_diff;
  const xaDiff = av.xa_diff;

  const clubeAtualId = a.id_clube_atual || a.id_clube;
  const clubeAtualNome = a.clube_atual || a.clube || '—';
  const clubeAtualEscudo = a.url_escudo_atual || a.url_escudo || '';

  const opcoesTemp = data.opcoes_temporadas || [];
  const opcoesClubes = data.opcoes_clubes || [];
  const filtroLabel = [
    temporadaAtiva ? `Temporada ${temporadaAtiva}` : 'Todas as temporadas',
    clubeAtivo ? (opcoesClubes.find(c => String(c.id_clube) === String(clubeAtivo))?.clube || 'Clube filtrado') : 'Todos os clubes',
  ].join(' · ');

  const tituloGraficoGols = ehGk
    ? (temGolMarcado ? 'Gols Sofridos & Gols Marcados por Temporada' : 'Total de Gols Sofridos por Temporada')
    : 'Total de Gols Marcados por Temporada';

  root.innerHTML = `
    <!-- CABEÇALHO DO JOGADOR (Acima dos Cards) -->
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        <div class="sm-photo-badge">
          ${avatarJogador(a.url_foto, a.nome_jogador, 'xl')}
          ${clubeAtualEscudo ? `<img class="sm-crest-pin" style="width:32px;height:32px;" src="${esc(clubeAtualEscudo)}" alt="${esc(clubeAtualNome)}">` : ''}
        </div>
        <div class="sm-hero-title">
          <div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:5px;">
            ${temModelo ? `<span class="sm-tier-pill" style="color:${corTier}">${esc(a.tier?.label || '')}</span>` : ''}
            <span class="df-count">${esc(a.arquetipo || a.posicao || 'Atleta')}</span>
            ${badgeIdade(a.idade)}
            ${a.papel_modelo ? badgePapelModelo(a.papel_modelo) : ''}
          </div>

          <div id="sm-nome-jogador-slot"></div>

          <!-- Chips principais solicitados: Idade, Altura, Clube Atual e Passagem por Seleção com Bandeira -->
          <div class="sm-player-meta-bar">
            <span class="sm-meta-chip">
              <span>Idade:</span>
              <strong>${a.idade != null ? `${Math.floor(a.idade)} anos` : '—'}</strong>
            </span>
            <span class="sm-meta-chip">
              <span>Altura:</span>
              <strong>${fmtAltura(a.altura_cm)}</strong>
            </span>
            <span class="sm-meta-chip">
              <span>Clube atual:</span>
              ${clubeAtualId
                ? `<a class="sm-cell-club" href="/clube/${clubeAtualId}">${escudoClube(clubeAtualEscudo, clubeAtualNome, 'xs')} <strong>${esc(clubeAtualNome)}</strong></a>`
                : `<strong>${esc(clubeAtualNome)}</strong>`}
            </span>
            ${a.nacionalidade ? `
              <span class="sm-meta-chip">
                ${bandeiraPais(a.nacionalidade, 'xs')}
                <strong>${esc(a.nacionalidade)}</strong>
              </span>` : ''}
            ${a.jogos_selecao > 0 ? `
              <span class="sm-selecao-pill" title="${esc(a.nome_selecao || a.nacionalidade || 'Seleção')} · ${a.gols_selecao || 0} gols · ${a.assistencias_selecao || 0} assist. · Rating ${a.rating_selecao != null ? fmtNum(a.rating_selecao, 2) : '—'}">
                ${bandeiraPais(a.nacionalidade || a.nome_selecao, 'md')}
                <span><strong>${fmtInt(a.jogos_selecao)}</strong> ${a.jogos_selecao === 1 ? 'jogo' : 'jogos'} pela seleção</span>
              </span>` : ''}
          </div>

          <div class="sm-hero-sub" style="margin-top:8px;">
            <span>${esc(a.posicao || '—')}</span>
            ${a.campeonato ? `<span>·</span><a class="sm-cell-club" href="/liga/${a.id_campeonato}">${logoLiga(a.url_liga, a.campeonato, 'xs')} ${esc(a.campeonato)} (${a.divisao || 1}ª Div.${a.forca_liga ? ` · Força ${fmtNum(a.forca_liga, 0)}` : ''})</a>` : ''}
            ${a.data_nascimento ? `<span>· Nasc. ${fmtDate(a.data_nascimento)}</span>` : ''}
            ${a.valor_mercado ? `<span>· Mercado: <strong>${fmtMoney(a.valor_mercado, a.moeda_mercado)}</strong></span>` : ''}
          </div>

          <div style="margin-top:10px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            ${a.tendencia ? badgeTendencia(a.tendencia, a.delta_rating) : ''}
            ${temModelo ? `<a class="df-secondary-btn" style="min-height:34px;padding:6px 12px;font-size:12px;" href="/comparar?a=${a.id_jogador}">Comparar com outro atleta</a>` : ''}
            ${temModelo ? `<a class="df-pill" href="#sm-transfer-mount">Simular Transferência ↓</a>` : ''}
            <a class="df-pill" href="#sm-analytics-completo">Estatísticas Completas ↓</a>
          </div>
        </div>
      </div>

      <div class="sm-hero-right">
        ${temModelo ? `
          <div class="sm-hero-gauges">
            <div class="sm-gauge-box">
              <span>Score Atual</span>
              <strong>${fmtNum(a.score_atual, 1)}</strong>
              <small>Confiança ${fmtInt(a.confianca_amostra)}%</small>
            </div>
            <div class="sm-gauge-box" style="border-color:${corTier}">
              <span>${pr.eh_veterano ? 'Projeção +3 Anos' : 'Teto Projetado'}</span>
              <strong style="color:${corTier}">${fmtNum(pr.eh_veterano ? (pr.score_3anos_esperado ?? a.potencial) : (pr.score_pico_esperado ?? a.potencial), 1)}</strong>
              <small>${pr.eh_veterano ? `Banda ${fmtNum(pr.score_3anos_conservador, 1)}–${fmtNum(pr.score_3anos_teto, 1)}` : `Pico aos ${pr.idade_pico_esperado ?? (a.posicao === 'Goleiro' ? 27 : 26)}a`}</small>
            </div>
          </div>` : ''}
        <button type="button" class="sm-pub-btn" id="sm-gerar-publicacao">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 16l.9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9L19 16z"/></svg>
          Gerar publicação
        </button>
      </div>
    </section>

    <!-- FILTROS DO PERFIL: TEMPORADA E CLUBE (Por padrão traz todas as informações) -->
    <section class="sm-filter-bar" style="align-items:end;">
      <div class="sm-field" style="min-width:190px;">
        <label for="p-filtro-temp">Filtrar por Temporada</label>
        <select id="p-filtro-temp">
          <option value="">Todas as temporadas</option>
          ${opcoesTemp.map(t => `<option value="${esc(t)}" ${temporadaAtiva === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field sm-field-grow" style="min-width:220px;">
        <label for="p-filtro-clube">Filtrar por Clube / Seleção</label>
        <select id="p-filtro-clube">
          <option value="">Todos os clubes (${opcoesClubes.length})</option>
          ${opcoesClubes.map(c => `<option value="${c.id_clube}" ${String(clubeAtivo) === String(c.id_clube) ? 'selected' : ''}>${esc(c.clube)}${c.eh_selecao ? ' [Seleção]' : ''} (${c.jogos} ${c.jogos === 1 ? 'jogo' : 'jogos'})</option>`).join('')}
        </select>
      </div>
      ${(temporadaAtiva || clubeAtivo) ? `
        <div>
          <button type="button" class="df-secondary-btn" id="p-limpar-filtros" style="min-height:40px;padding:0 14px;font-size:12px;">Ver tudo (limpar filtros)</button>
        </div>` : ''}
      <div class="df-muted" style="font-size:12px;margin-left:auto;align-self:center;">
        Recorte ativo: <strong style="color:var(--df-text)">${esc(filtroLabel)}</strong>
      </div>
    </section>

    <!-- CARDS DE RESUMO (Jogos, Gols / Gols Sofridos para Goleiro, Assistências e Rating Médio) -->
    ${renderSummaryCards(res, s)}

    <!-- LINHA 1 DOS GRÁFICOS DE LINHAS: Rating Médio por Temporada + Total de Jogos por Clube -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Rating Médio por Temporada</h2>
            <small>Evolução da avaliação média em cada temporada (${esc(filtroLabel)})</small>
          </div>
        </div>
        <div id="ch-rating-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Total de Jogos por Clube</h2>
            <small>Volume de partidas disputadas em cada equipe na carreira</small>
          </div>
        </div>
        <div id="ch-jogos-clube" class="sm-echart"></div>
      </section>
    </div>

    <!-- LINHA 2 DOS GRÁFICOS DE LINHAS: Total de Jogos por Temporada + Total de Gols (ou Gols Sofridos / 2 linhas p/ Goleiro) -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Total de Jogos por Temporada</h2>
            <small>Continuidade e regularidade de partidas temporada a temporada</small>
          </div>
        </div>
        <div id="ch-jogos-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>${esc(tituloGraficoGols)}</h2>
            <small>${ehGk ? (temGolMarcado ? 'Goleiro com gol marcado — comparação em duas linhas (Gols Sofridos × Marcados)' : 'Evolução de gols sofridos por temporada') : 'Evolução de gols marcados por temporada (passe o mouse para ver xG)'}</small>
          </div>
        </div>
        <div id="ch-gols-temp" class="sm-echart"></div>
      </section>
    </div>

    <!-- PAINEL INTERATIVO COMPLETO COM TODAS AS ESTATÍSTICAS DO BANCO DE DADOS -->
    <section id="sm-analytics-completo" style="margin-bottom:18px;">
      <div class="df-intro" style="margin-bottom:14px;">
        <div>
          <div class="df-eyebrow"><span class="df-live-indicator"></span> ANÁLISE ESTATÍSTICA COMPLETA · TODAS AS MÉTRICAS DO BANCO</div>
          <h2 style="margin:4px 0 4px;font-size:22px;">Raio-X Interativo de Desempenho</h2>
          <p style="margin:0;">Visualizações animadas e interativas usando todas as colunas coletadas em partidas, finalizações, passes, dribles, conduções, defesa, duelos, físico e goleiro.</p>
        </div>
      </div>

      <!-- Timeline Jogo a Jogo com Zoom + Explorador Multi-Métrica por Temporada -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Timeline Jogo a Jogo (Rating × Minutos)</h2>
              <small>Use o controle inferior ou o scroll do mouse para dar zoom em sequências de jogos</small>
            </div>
          </div>
          <div id="ch-timeline-jogos" class="sm-echart-lg"></div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Evolução Multi-Métrica por Temporada</h2>
              <small>Alterne entre dimensões para explorar a curva histórica completa</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            ${[
              ['ofensivo', 'Ofensivo & xG'],
              ['construcao', 'Passes & Criação'],
              ['progressao', 'Dribles & Prog.'],
              ['defesa', 'Defesa'],
              ['fisico', 'Físico'],
              ...(ehGk ? [['goleiro', 'Goleiro']] : []),
            ].map(([k, lbl]) => {
              const isAct = (ehGk && k === 'goleiro') || (!ehGk && k === 'ofensivo');
              return `<button type="button" class="df-pill ${isAct ? 'active' : ''}" data-multi-tab="${k}">${lbl}</button>`;
            }).join('')}
          </div>
          <div id="ch-multi-temp" class="sm-echart"></div>
        </section>
      </div>

      <!-- Ofensivo & Finalizações Breakdown -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Produção Ofensiva, xG, xGOT & Pênaltis</h2>
              <small>Comparativo entre produção real, expectativa de gols/assistências e grandes chances</small>
            </div>
          </div>
          <div id="ch-ofensivo" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Finalizações: <strong>${fmtInt(s.total_finalizacoes || 0)}</strong></span>
            <span class="sm-kpi-chip">No Gol: <strong>${fmtInt(s.finalizacoes_no_gol || 0)}</strong></span>
            <span class="sm-kpi-chip">Na Trave: <strong>${fmtInt(s.bolas_na_trave || 0)}</strong></span>
            <span class="sm-kpi-chip">Pên. Disputa: <strong>${fmtInt(s.penaltis_disputa_convertidos || 0)} conv. / ${fmtInt(s.penaltis_disputa_perdidos || 0)} perd.</strong></span>
            <span class="sm-kpi-chip">Valor Finalização: <strong>${fmtSigned(s.valor_finalizacao, 2)}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Anatomia das Finalizações</h2>
              <small>Alterne para ver desfecho, parte do corpo, situação da jogada e região do gol</small>
            </div>
          </div>
          <div class="sm-chart-tabs">
            ${[['desfecho', 'Desfecho'], ['corpo', 'Parte do Corpo'], ['situacao', 'Situação'], ['regiao', 'Região no Gol']].map(([k, l], idx) =>
              `<button type="button" class="df-pill ${idx === 0 ? 'active' : ''}" data-fin-tab="${k}">${l}</button>`
            ).join('')}
          </div>
          <div id="ch-fin-breakdown" class="sm-echart"></div>
        </section>
      </div>

      <!-- NOVO: Mapa Frontal do Gol (com filtros combinados) + Probabilidades por Jogo (IC 95%) -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Mapa dos Chutes no Gol (Visão Frontal)</h2>
              <small>Combine desfecho, parte do corpo, situação e região no gol · passe o mouse sobre cada chute</small>
            </div>
            <button type="button" class="df-secondary-btn" id="sm-gol-limpar" style="min-height:30px;padding:0 10px;font-size:11px;display:none;">Limpar filtros</button>
          </div>
          <div class="sm-goal-filters">
            <div class="sm-field">
              <label for="gf-desfecho">Desfecho</label>
              <select id="gf-desfecho">
                <option value="">Todos os desfechos</option>
                ${(data.finalizacoes_resumo?.por_desfecho || []).map(x => `<option value="${esc(x.label)}" ${filtroGol.desfecho === x.label ? 'selected' : ''}>${esc(x.label)} (${fmtInt(x.total)})</option>`).join('')}
              </select>
            </div>
            <div class="sm-field">
              <label for="gf-corpo">Parte do Corpo</label>
              <select id="gf-corpo">
                <option value="">Todas as partes</option>
                ${(data.finalizacoes_resumo?.por_parte_corpo || []).map(x => `<option value="${esc(x.label)}" ${filtroGol.corpo === x.label ? 'selected' : ''}>${esc(x.label)} (${fmtInt(x.total)})</option>`).join('')}
              </select>
            </div>
            <div class="sm-field">
              <label for="gf-situacao">Situação</label>
              <select id="gf-situacao">
                <option value="">Todas as situações</option>
                ${(data.finalizacoes_resumo?.por_situacao || []).map(x => `<option value="${esc(x.label)}" ${filtroGol.situacao === x.label ? 'selected' : ''}>${esc(x.label)} (${fmtInt(x.total)})</option>`).join('')}
              </select>
            </div>
            <div class="sm-field">
              <label for="gf-regiao">Região no Gol</label>
              <select id="gf-regiao">
                <option value="">Todas as regiões</option>
                ${(data.finalizacoes_resumo?.por_regiao_gol || []).map(x => `<option value="${esc(x.label)}" ${filtroGol.regiao === x.label ? 'selected' : ''}>${esc(x.label)} (${fmtInt(x.total)})</option>`).join('')}
              </select>
            </div>
          </div>
          <div id="sm-gol-mapa-slot"></div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>${esc(data.probabilidades_jogo?.titulo || 'Probabilidades por Jogo (IC 95%)')}</h2>
              <small>${esc(data.probabilidades_jogo?.subtitulo || 'Estimativa com intervalo de confiança de 95% (Wilson)')}</small>
            </div>
            <span class="df-count">IC 95% · ${fmtInt(data.probabilidades_jogo?.amostra_jogos || 0)} jogos</span>
          </div>
          <div id="ch-prob-ic95" class="sm-echart-lg"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Método: <strong>Wilson Score (95%)</strong></span>
            <span class="sm-kpi-chip">Perfil: <strong>${esc(a.posicao || 'Atleta')}</strong></span>
            <span class="sm-kpi-chip">Leitura: <strong>ponto = estimativa · barra = margem IC 95%</strong></span>
          </div>
        </section>
      </div>

      <!-- Passes & Construção + Dribles & Condução -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Precisão de Passes por Zona & Tipo</h2>
              <small>Taxa de acerto (%) em todas as 7 categorias de passe do banco de dados</small>
            </div>
          </div>
          <div id="ch-passes" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Passes Certos: <strong>${fmtInt(s.passes_certos || 0)} / ${fmtInt(s.total_passes || 0)}</strong></span>
            <span class="sm-kpi-chip">Passes Decisivos: <strong>${fmtInt(s.passes_decisivos || 0)}</strong></span>
            <span class="sm-kpi-chip">Profundidade Certos: <strong>${fmtInt(s.passes_profundidade_certos || 0)}</strong></span>
            <span class="sm-kpi-chip">Valor Passe: <strong>${fmtSigned(s.valor_passe, 2)}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Dribles, Condução & Progressão com Bola</h2>
              <small>Volume de dribles, conduções progressivas e metros ganhos em progressão</small>
            </div>
          </div>
          <div id="ch-progressao" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Maior Progressão: <strong>${s.maior_progressao_conducao_m != null ? `${fmtNum(s.maior_progressao_conducao_m, 1)} m` : '—'}</strong></span>
            <span class="sm-kpi-chip">Dist. Conduções: <strong>${fmtNum(s.distancia_conducoes_m || 0, 0)} m</strong></span>
            <span class="sm-kpi-chip">Progressão Total: <strong>${fmtNum(s.progressao_total_m || 0, 0)} m</strong></span>
            <span class="sm-kpi-chip">Valor Drible: <strong>${fmtSigned(s.valor_drible, 2)}</strong></span>
          </div>
        </section>
      </div>

      <!-- Defesa & Duelos + Disciplina/Controle -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Ações Defensivas & Proteção</h2>
              <small>Desarmes, interceptações, recuperações, cortes, bloqueios e lances críticos</small>
            </div>
          </div>
          <div id="ch-defesa" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Erros p/ Chute: <strong>${fmtInt(s.erros_finalizacao || 0)}</strong></span>
            <span class="sm-kpi-chip">Erros p/ Gol: <strong>${fmtInt(s.erros_gol || 0)}</strong></span>
            <span class="sm-kpi-chip">Gols Contra: <strong>${fmtInt(s.gols_contra || 0)}</strong></span>
            <span class="sm-kpi-chip">Valor Defensivo: <strong>${fmtSigned(s.valor_defensivo, 2)}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Duelos, Faltas & Controle de Bola</h2>
              <small>Duelos terrestres/aéreos ganhos × perdidos, faltas, pênaltis e segurança com a bola</small>
            </div>
          </div>
          <div id="ch-duelos-disc" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Ações com Bola: <strong>${fmtInt(s.acoes_com_bola || 0)}</strong></span>
            <span class="sm-kpi-chip">Perdas de Posse: <strong>${fmtInt(s.perdas_posse || 0)}</strong></span>
            <span class="sm-kpi-chip">Desarmado: <strong>${fmtInt(s.desarmado || 0)}</strong></span>
            <span class="sm-kpi-chip">Domínios Ruins: <strong>${fmtInt(s.dominios_mal_sucedidos || 0)}</strong></span>
            <span class="sm-kpi-chip">Impedimentos: <strong>${fmtInt(s.impedimentos || 0)}</strong></span>
            <span class="sm-kpi-chip">Jogos Capitão: <strong>${fmtInt(s.jogos_capitao || 0)}</strong></span>
          </div>
        </section>
      </div>

      <!-- Físico & Zonas de Velocidade -->
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Zonas de Velocidade & Distância Percorrida</h2>
              <small>Distribuição de quilometragem acumulada em caminhada, trote, corrida, alta velocidade e sprint</small>
            </div>
          </div>
          <div id="ch-fisico-zonas" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Jogos c/ Tracking: <strong>${fmtInt(s.jogos_com_fisico || 0)}</strong></span>
            <span class="sm-kpi-chip">Distância Total: <strong>${fmtNum(s.distancia_percorrida_km || 0, 1)} km</strong></span>
            <span class="sm-kpi-chip">Média / Jogo: <strong>${s.distancia_media_km != null ? `${fmtNum(s.distancia_media_km, 2)} km` : '—'}</strong></span>
            <span class="sm-kpi-chip">Sprints Totais: <strong>${fmtInt(s.sprints || 0)}</strong></span>
            <span class="sm-kpi-chip">Corridas Alta Int.: <strong>${fmtInt(s.corridas_alta_intensidade || 0)}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Velocidade Máxima & Média (km/h)</h2>
              <small>Velocímetro de pico registrado nas partidas com telemetria física</small>
            </div>
          </div>
          <div id="ch-fisico-vel" class="sm-echart-sm"></div>
        </section>
      </div>

      <!-- Painel Dedicado de Goleiro (quando aplicável) -->
      ${temGoleiroStats ? `
        <section class="sm-card" style="margin-bottom:16px;">
          <div class="sm-card-head">
            <div>
              <div class="df-overline">MÉTRICAS COMPLETAS DE GOLEIRO</div>
              <h2 style="margin-top:4px;">Defesas, Saídas, Jogo com os Pés (Líbero) & Pênaltis</h2>
              <small>Todas as variáveis coletadas especificamente para atuação no gol</small>
            </div>
          </div>
          <div id="ch-goleiro" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Gols Evitados: <strong style="color:${corSigned(s.gols_evitados) || 'var(--df-text)'}">${fmtSigned(s.gols_evitados, 2)}</strong></span>
            <span class="sm-kpi-chip">Pênaltis Disputa Defendidos: <strong>${fmtInt(s.penaltis_disputa_defendidos || 0)}</strong></span>
            <span class="sm-kpi-chip">Valor Defesas Goleiro: <strong>${fmtSigned(s.valor_defesas_goleiro, 2)}</strong></span>
            <span class="sm-kpi-chip">Valor Goleiro Total: <strong>${fmtSigned(s.valor_goleiro, 2)}</strong></span>
          </div>
        </section>` : ''}
    </section>

    <!-- MÓDULO DE TALENTOS & PROJEÇÃO (100% PRESERVADO) -->
    ${temModelo ? `
      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Projeção de Carreira (Pares Históricos ±1 ano)</h2>
              <small>${esc(pr.metodo || 'Evolução empírica do score (0–100) com base em atletas parelhos na mesma idade')}</small>
            </div>
            ${pr.janela_comparacao ? `<span class="df-count">Janela: ${esc(pr.janela_comparacao)}</span>` : ''}
          </div>
          ${svgCurvaProjecao(a.curva_projecao, corTier)}
          <div style="display:flex;gap:16px;flex-wrap:wrap;justify-content:center;font-size:11px;color:var(--df-muted);margin-top:6px;">
            <span><strong style="color:#ff762e">●</strong> Momento atual (${pr.idade_referencia ?? a.idade ?? '—'}a)</span>
            <span><strong style="color:${corTier}">━</strong> Curva esperada (P46 conservador)</span>
            <span><strong style="color:${corTier};opacity:.45">■</strong> Banda P28 conservador ↔ P78 teto</span>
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
              <small>Calibrado na base de treino (900+ min profissionais · 50 média · 80+ elite)</small>
            </div>
          </div>
          ${svgRadar(radarAxes, [{ name: a.nome_jogador, values: radarVals, color: '#ff762e' }], 320)}
        </section>
      </div>

      <section class="sm-transfer-box" id="sm-transfer-mount">
        <div class="df-muted">Carregando simulador de transferência…</div>
      </section>

      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div>
            <div class="df-overline">INDICADORES DE ELITE · BRIGHTON / LIVERPOOL / BENFICA STANDARD</div>
            <h2 style="margin-top:4px;">Métricas Avançadas & Eficiência de xG</h2>
            <small>Titular em ${a.jogos_titular}/${a.jogos} partidas (${fmtNum(a.pct_titular, 0)}%) · ${a.papel_modelo?.label || ''}</small>
          </div>
        </div>
        <div class="sm-metric-grid" style="margin-bottom:14px;">
          ${metricTile('Eficiência xG (G - xG)', fmtSigned(xgDiff, 2), xgEfic != null ? `Índice ${fmtNum(xgEfic, 2)}x (${fmtSigned(av.xg_eficiencia_pct, 0)}%)` : 'Amostra < 0,8 xG', corSigned(xgDiff))}
          ${metricTile('Qualidade Chute (xGOT - xG)', fmtSigned(xgotDiff, 2), 'Valor agregado na finalização', corSigned(xgotDiff))}
          ${metricTile('npG / 90 (sem Pên.)', fmtNum(p90.npg, 2), `${a.npg} npG · ${fmtNum(p90.npxg, 2)} npxG/90`)}
          ${metricTile('npxG + xA / 90', fmtNum(p90.npxg_xa, 2), 'Produção esperada sem pênaltis')}
          ${metricTile('Eficiência xA (A - xA)', fmtSigned(xaDiff, 2), `${a.assistencias} assist. vs ${fmtNum(a.xa, 2)} xA`, corSigned(xaDiff))}
          ${metricTile('xG por Finalização', av.xg_por_chute != null ? fmtNum(av.xg_por_chute, 3) : '—', av.taxa_conversao_pct != null ? `Conversão ${fmtNum(av.taxa_conversao_pct, 1)}%` : '')}
          ${metricTile('Ações Progressivas / 90', fmtNum(p90.acoes_progressivas, 2), 'Conduções + passes terço final/prof.')}
          ${metricTile('Retenção de Posse', av.retencao_posse_pct != null ? `${fmtNum(av.retencao_posse_pct, 1)}%` : '—', 'Segurança com a bola')}
          ${metricTile('Intensidade Defensiva / 90', fmtNum(p90.acoes_defensivas, 2), 'Desarmes + Interc. + Recup.')}
          ${p90.hsr_km != null ? metricTile('Alta Velocidade HSR / 90', `${fmtNum(p90.hsr_km, 2)} km`, p90.sprint_km != null ? `Sprint: ${fmtNum(p90.sprint_km, 2)} km/90` : '') : ''}
        </div>

        <div class="sm-metric-grid">
          ${metricTile('Gols / 90', fmtNum(p90.gols, 2), `${a.gols} gols totais`)}
          ${metricTile('xG / 90', fmtNum(p90.xg, 2), `${fmtNum(a.xg, 2)} xG total`)}
          ${metricTile('Assistências / 90', fmtNum(p90.assistencias, 2), `${a.assistencias} assist. totais`)}
          ${metricTile('xA / 90', fmtNum(p90.xa, 2), `${fmtNum(a.xa, 2)} xA total`)}
          ${metricTile('Passes Decisivos / 90', fmtNum(p90.passes_decisivos, 2), `${a.passes_decisivos} totais`)}
          ${metricTile('Passes Certos / 90', fmtNum(p90.passes_certos, 1), `${fmtNum(p90.acerto_passe_pct, 1)}% acerto`)}
          ${metricTile('Dribles Certos / 90', fmtNum(p90.dribles_certos, 2), av.eficiencia_drible_pct != null ? `${fmtNum(av.eficiencia_drible_pct, 1)}% sucesso` : `${a.dribles_certos} totais`)}
          ${metricTile('Conduções Prog. / 90', fmtNum(p90.conducoes_progressivas, 2), `${fmtNum(p90.progressao_m, 0)} m/90`)}
          ${metricTile('Desarmes / 90', fmtNum(p90.desarmes, 2), av.eficiencia_desarme_pct != null ? `${fmtNum(av.eficiencia_desarme_pct, 1)}% ganhos` : `${a.desarmes} totais`)}
          ${metricTile('Interceptações / 90', fmtNum(p90.interceptacoes, 2), `${a.interceptacoes} totais`)}
          ${metricTile('Recuperações / 90', fmtNum(p90.recuperacoes_bola, 2), `${a.recuperacoes_bola} totais`)}
          ${metricTile('Duelos Ganhos / 90', fmtNum(p90.duelos_ganhos, 2), `${fmtNum(p90.pct_duelos, 1)}% efic.`)}
          ${p90.distancia_km != null ? metricTile('Distância / 90', `${fmtNum(p90.distancia_km, 2)} km`, p90.sprints != null ? `${fmtNum(p90.sprints, 1)} sprints/90` : '') : ''}
          ${p90.vel_max_kmh != null ? metricTile('Velocidade Máx.', `${fmtNum(p90.vel_max_kmh, 1)} km/h`, 'Pico registrado') : ''}
          ${a.posicao === 'Goleiro' ? metricTile('Defesas / 90', fmtNum(p90.defesas, 2), av.save_pct != null ? `${fmtNum(av.save_pct, 1)}% defesas` : `${a.defesas_goleiro} totais`) : ''}
          ${a.posicao === 'Goleiro' ? metricTile('Gols Evitados', fmtSigned(a.gols_evitados, 2), `${fmtSigned(p90.gols_evitados, 2)} / 90`, corSigned(a.gols_evitados)) : ''}
        </div>
      </section>` : ''}

    <div class="sm-grid-2">
      <section class="sm-card" id="sm-shotmap-card">
        <div class="sm-card-head">
          <div>
            <h2>Mapa de Finalizações</h2>
            <small id="sm-shotmap-sub">${fins.length} chutes registrados · ${golsShot} gols · ${fmtNum(xgShot, 2)} xG acumulado</small>
          </div>
        </div>
        <div class="sm-chart-tabs" id="sm-shotmap-filters"></div>
        <div id="sm-shotmap-slot"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Pares Históricos na Mesma Idade (±1 ano)</h2>
            <small>Comparação estrita com atletas da base de treino (900+ min) quando tinham entre <strong>${esc(pr.janela_comparacao || '—')}</strong></small>
          </div>
        </div>
        ${!data.similares?.length ? '<div class="df-muted">Sem pares históricos suficientes nessa faixa de idade (±1 ano) com 900+ min na base.</div>' : `
          <div style="display:grid;gap:10px;">
            ${data.similares.map(sim => `
              <div style="display:grid;gap:6px;padding:11px 13px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border-soft);">
                <div style="display:flex;align-items:center;gap:11px;">
                  <a href="/jogador/${sim.id_jogador}" style="display:flex;align-items:center;gap:10px;flex:1;min-width:0;">
                    ${avatarJogador(sim.url_foto, sim.nome_jogador, 'sm')}
                    <div style="min-width:0;">
                      <strong style="display:block;font-size:13px;">${esc(sim.nome_jogador)}</strong>
                      <small style="display:inline-flex;align-items:center;gap:5px;color:var(--df-muted);font-size:11px;flex-wrap:wrap;">
                        Comparado aos <strong>${sim.idade_comparada}a</strong> (${esc(sim.temporada_comparada || '')}) ·
                        ${escudoClube(sim.url_escudo_comparado, sim.clube_comparado, 'xs')} ${esc(sim.clube_comparado || '')} ·
                        Rat ${fmtNum(sim.rating_na_idade, 2)} · Score ${fmtNum(sim.score_na_idade, 1)}
                      </small>
                    </div>
                  </a>
                  <span class="sm-search-pot">${fmtNum(sim.similaridade_pct, 0)}% igual</span>
                  <a class="df-pill" href="/comparar?a=${a.id_jogador}&b=${sim.id_jogador}" style="min-height:26px;padding:3px 8px;font-size:11px;">Comparar</a>
                </div>
                <div style="font-size:11.5px;color:var(--df-secondary);padding-left:46px;">
                  <span class="df-muted">Evolução posterior:</span> <strong style="color:${corSigned(sim.delta_score_3a) || 'var(--df-text)'}">${esc(sim.resumo_trajetoria || '')}</strong>
                </div>
              </div>`).join('')}
          </div>
        `}
      </section>
    </div>

    ${data.por_competicao?.length ? `
      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div><h2>Total por Competição (${esc(filtroLabel)})</h2><small>Desempenho consolidado em cada campeonato com linha de total geral</small></div>
          ${(temporadaAtiva || clubeAtivo) ? `<button type="button" class="df-pill" id="btn-todas-temps">Ver todas as temporadas e clubes</button>` : ''}
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Competição</th>
                <th>Clube</th>
                <th>Jogos</th>
                <th>Titular</th>
                <th>Min</th>
                <th>Rating</th>
                <th>${ehGk ? 'GS' : 'Gols'}</th>
                <th>Assist.</th>
                <th>xG Médio / j</th>
                <th>xG Total</th>
                <th>xA Total</th>
              </tr>
            </thead>
            <tbody>
              ${data.por_competicao.map((c, idx) => `
                <tr>
                  <td><a class="sm-cell-club" href="/liga/${c.id_campeonato}">${logoLiga(c.url_liga, c.campeonato, 'xs')} <strong>${esc(c.campeonato)}</strong></a></td>
                  <td>
                    <span style="display:inline-flex;align-items:center;gap:6px;">
                      <a class="sm-cell-club" href="/clube/${c.id_clube}">
                        ${escudoClube(c.url_escudo, c.clube, 'xs')} ${esc(c.clube || '—')}
                      </a>
                      ${c.qtd_clubes > 1
                        ? `<span class="sm-clubes-more" data-comp-idx="${idx}" tabindex="0">+${c.qtd_clubes - 1}</span>`
                        : ''}
                    </span>
                  </td>
                  <td><strong>${fmtInt(c.jogos)}</strong></td>
                  <td>${fmtInt(c.titular)}</td>
                  <td>${fmtInt(c.minutos)}'</td>
                  <td>${c.rating != null ? `<span class="sm-rate ${ratingClass(c.rating)}">${fmtNum(c.rating, 2)}</span>` : '—'}</td>
                  <td><strong>${ehGk ? `${fmtInt(c.gols_sofridos)}${c.gols > 0 ? ` (${fmtInt(c.gols)}G)` : ''}` : fmtInt(c.gols)}</strong></td>
                  <td>${fmtInt(c.assistencias)}</td>
                  <td><strong>${c.xg_medio != null ? fmtNum(c.xg_medio, 2) : '—'}</strong></td>
                  <td class="df-muted">${c.xg_total != null ? fmtNum(c.xg_total, 2) : '—'}</td>
                  <td class="df-muted">${c.xa_total != null ? fmtNum(c.xa_total, 2) : '—'}</td>
                </tr>`).join('')}
            </tbody>
            ${data.por_competicao_total ? `
              <tfoot>
                <tr class="sm-table-total-row">
                  <td colspan="2"><strong>TOTAL GERAL (${data.por_competicao.length} ${data.por_competicao.length === 1 ? 'competição' : 'competições'})</strong></td>
                  <td><strong>${fmtInt(data.por_competicao_total.jogos)}</strong></td>
                  <td><strong>${fmtInt(data.por_competicao_total.titular)}</strong></td>
                  <td><strong>${fmtInt(data.por_competicao_total.minutos)}'</strong></td>
                  <td>${data.por_competicao_total.rating != null ? `<span class="sm-rate ${ratingClass(data.por_competicao_total.rating)}">${fmtNum(data.por_competicao_total.rating, 2)}</span>` : '—'}</td>
                  <td><strong>${ehGk ? `${fmtInt(data.por_competicao_total.gols_sofridos)}${data.por_competicao_total.gols > 0 ? ` (${fmtInt(data.por_competicao_total.gols)}G)` : ''}` : fmtInt(data.por_competicao_total.gols)}</strong></td>
                  <td><strong>${fmtInt(data.por_competicao_total.assistencias)}</strong></td>
                  <td><strong style="color:var(--df-orange)">${data.por_competicao_total.xg_medio != null ? fmtNum(data.por_competicao_total.xg_medio, 2) : '—'}</strong></td>
                  <td><strong>${data.por_competicao_total.xg_total != null ? fmtNum(data.por_competicao_total.xg_total, 2) : '—'}</strong></td>
                  <td><strong>${data.por_competicao_total.xa_total != null ? fmtNum(data.por_competicao_total.xa_total, 2) : '—'}</strong></td>
                </tr>
              </tfoot>` : ''}
          </table>
        </div>
      </section>
    ` : ''}

    <section class="sm-card" id="sm-partidas-card">
      <div class="sm-card-head">
        <div><h2>Últimas Partidas (${esc(filtroLabel)})</h2><small>Desempenho individual jogo a jogo · 20 partidas por página</small></div>
        <span class="df-count">${fmtInt((data.partidas || []).length)} partida(s)</span>
      </div>
      <div id="sm-partidas-table-slot"></div>
    </section>
  `;

  function renderTabelaPartidas() {
    const slot = root.querySelector('#sm-partidas-table-slot');
    if (!slot) return;
    const todas = data.partidas || [];
    const total = todas.length;
    if (!total) {
      slot.innerHTML = '<div class="df-empty"><p>Nenhuma partida encontrada para este filtro.</p></div>';
      return;
    }
    const totalPag = Math.max(1, Math.ceil(total / PARTIDAS_POR_PAGINA));
    if (paginaPartidas > totalPag) paginaPartidas = totalPag;
    if (paginaPartidas < 1) paginaPartidas = 1;
    const ini = (paginaPartidas - 1) * PARTIDAS_POR_PAGINA;
    const fatia = todas.slice(ini, ini + PARTIDAS_POR_PAGINA);
    const fim = Math.min(total, ini + PARTIDAS_POR_PAGINA);

    const botoes = [];
    const addBtn = (p, label = String(p), active = false, disabled = false) => {
      botoes.push(`<button type="button" class="df-pill ${active ? 'active' : ''}" data-part-pag="${p}" ${disabled ? 'disabled' : ''}>${label}</button>`);
    };
    addBtn(Math.max(1, paginaPartidas - 1), '← Anterior', false, paginaPartidas <= 1);
    const start = Math.max(1, paginaPartidas - 2);
    const end = Math.min(totalPag, paginaPartidas + 2);
    if (start > 1) {
      addBtn(1, '1', paginaPartidas === 1);
      if (start > 2) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
    }
    for (let p = start; p <= end; p++) addBtn(p, String(p), p === paginaPartidas);
    if (end < totalPag) {
      if (end < totalPag - 1) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
      addBtn(totalPag, String(totalPag), paginaPartidas === totalPag);
    }
    addBtn(Math.min(totalPag, paginaPartidas + 1), 'Próxima →', false, paginaPartidas >= totalPag);

    slot.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Data</th><th>Competição</th><th>Adversário</th><th>Placar</th><th>Min</th><th>Rating</th><th>${ehGk ? 'Def / GS' : 'G'}</th><th>A</th><th>xG</th><th>Passes Dec.</th><th>Dribles</th><th>Desarmes</th><th>Dist.</th></tr></thead>
          <tbody>
            ${fatia.map(p => `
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
                <td>${p.rating != null ? `<span class="sm-rate ${ratingClass(p.rating)}">${fmtNum(p.rating, 2)}</span>` : '—'}</td>
                <td><strong>${ehGk ? `${p.defesas_goleiro ?? 0} / ${p.gols_sofridos ?? 0}` : p.gols}</strong></td>
                <td>${p.assistencias}</td>
                <td>${p.xg != null ? fmtNum(p.xg, 2) : '—'}</td>
                <td>${p.passes_decisivos}</td>
                <td>${p.dribles_certos}</td>
                <td>${p.desarmes}</td>
                <td>${p.distancia_km != null ? `${fmtNum(p.distancia_km, 1)} km` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>
      <div class="sm-pagination">
        <div class="df-muted" style="font-size:12px;">
          Mostrando <strong>${fmtInt(ini + 1)}–${fmtInt(fim)}</strong> de <strong>${fmtInt(total)}</strong> partida(s) · Página <strong>${paginaPartidas}</strong> de ${fmtInt(totalPag)} (20 por página)
        </div>
        <div class="sm-pagination-btns">${botoes.join('')}</div>
      </div>`;

    slot.querySelectorAll('[data-part-pag]').forEach(btn => {
      btn.addEventListener('click', () => {
        const next = Number(btn.dataset.partPag);
        if (next && next !== paginaPartidas) {
          paginaPartidas = next;
          renderTabelaPartidas();
          root.querySelector('#sm-partidas-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });
  }

  renderTabelaPartidas();

  function matchShotFilter(f, tipo) {
    if (tipo === 'gol') return f.desfecho === 'Gol';
    if (tipo === 'certas') return f.desfecho === 'Gol' || f.desfecho === 'Defendido pelo goleiro';
    if (tipo === 'erradas') return f.desfecho === 'Para fora' || f.desfecho === 'Bloqueado';
    if (tipo === 'trave') return f.desfecho === 'Na trave';
    return true;
  }

  function renderShotmap() {
    const filtersEl = root.querySelector('#sm-shotmap-filters');
    const slotEl = root.querySelector('#sm-shotmap-slot');
    const subEl = root.querySelector('#sm-shotmap-sub');
    if (!filtersEl || !slotEl) return;

    const opcoes = [
      ['todas', 'Todas', 'Todas as finalizações'],
      ['gol', 'Gol', 'Somente gols marcados'],
      ['certas', 'Certas', 'No alvo (Gol + Defendido pelo goleiro)'],
      ['erradas', 'Erradas', 'Fora do alvo (Para fora + Bloqueado)'],
      ['trave', 'Na trave', 'Bolas na trave'],
    ];

    filtersEl.innerHTML = opcoes.map(([k, lbl, tip]) => {
      const cnt = fins.filter(f => matchShotFilter(f, k)).length;
      return `<button type="button" class="df-pill ${filtroShotmap === k ? 'active' : ''}" data-shot-filter="${k}" title="${esc(tip)}">${esc(lbl)} (${fmtInt(cnt)})</button>`;
    }).join('');

    const filtradas = fins.filter(f => matchShotFilter(f, filtroShotmap));
    const golsF = filtradas.filter(f => f.desfecho === 'Gol').length;
    const xgF = filtradas.reduce((acc, f) => acc + Number(f.xg || 0), 0);
    if (subEl) {
      subEl.textContent = `${fmtInt(filtradas.length)} finalização(ões) exibida(s) · ${fmtInt(golsF)} gols · ${fmtNum(xgF, 2)} xG acumulado`;
    }

    slotEl.innerHTML = filtradas.length
      ? `${svgShotmapSofascore(filtradas)}${legendaShotmap()}`
      : '<div class="df-empty"><p>Sem finalizações registradas nessa categoria para o filtro atual.</p></div>';

    filtersEl.querySelectorAll('[data-shot-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        filtroShotmap = btn.dataset.shotFilter;
        renderShotmap();
      });
    });
  }

  renderShotmap();

  // Popover flutuante ao passar o mouse sobre "+N" clubes na tabela Total por Competição
  let clubPop = document.getElementById('sm-clubes-popover');
  if (!clubPop) {
    clubPop = document.createElement('div');
    clubPop.id = 'sm-clubes-popover';
    clubPop.className = 'sm-clubes-popover';
    clubPop.hidden = true;
    document.body.appendChild(clubPop);
  }
  let popHideTimer;
  const hideClubPop = () => {
    popHideTimer = setTimeout(() => { clubPop.hidden = true; }, 140);
  };
  clubPop.onmouseenter = () => clearTimeout(popHideTimer);
  clubPop.onmouseleave = hideClubPop;

  root.querySelectorAll('.sm-clubes-more').forEach(badge => {
    const showPop = () => {
      clearTimeout(popHideTimer);
      const comp = (data.por_competicao || [])[Number(badge.dataset.compIdx)];
      const lista = comp?.clubes_lista || [];
      if (!lista.length) return;
      clubPop.innerHTML = `
        <div class="sm-clubes-pop-title">Clubes em ${esc(comp.campeonato)}</div>
        ${lista.map(cl => `
          <a class="sm-clubes-pop-row" href="/clube/${cl.id_clube}">
            <span class="sm-cell-club">${escudoClube(cl.url_escudo, cl.clube, 'xs')} <strong>${esc(cl.clube)}</strong></span>
            <span class="df-muted">${fmtInt(cl.jogos)} ${cl.jogos === 1 ? 'jogo' : 'jogos'}</span>
          </a>`).join('')}`;
      clubPop.hidden = false;
      const r = badge.getBoundingClientRect();
      const pw = clubPop.offsetWidth || 240;
      const ph = clubPop.offsetHeight || 120;
      let left = r.left;
      if (left + pw > window.innerWidth - 12) left = Math.max(12, window.innerWidth - pw - 12);
      let top = r.bottom + 6;
      if (top + ph > window.innerHeight - 12) top = Math.max(12, r.top - ph - 6);
      clubPop.style.left = `${left}px`;
      clubPop.style.top = `${top}px`;
    };
    badge.addEventListener('mouseenter', showPop);
    badge.addEventListener('focus', showPop);
    badge.addEventListener('mouseleave', hideClubPop);
    badge.addEventListener('blur', hideClubPop);
  });

  montarEditorNome(root.querySelector('#sm-nome-jogador-slot'), {
    nomeAtual: a.nome_jogador,
    endpoint: `/api/jogador/${a.id_jogador}/nome`,
    rotulo: 'nome do atleta',
    onSalvo: novo => {
      a.nome_jogador = novo;
      document.title = `${novo} | Futebol em Dados`;
    },
  });

  root.querySelector('#sm-gerar-publicacao')?.addEventListener('click', () => {
    abrirGeradorPublicacao({
      tipo: 'jogador',
      data,
      temporadaAtual: temporadaAtiva || (opcoesTemp[0] || ''),
      clubeFiltroAtual: clubeAtivo || '',
    });
  });

  // Mapa Frontal do Gol interativo com os 4 filtros combinados
  const golSlot = root.querySelector('#sm-gol-mapa-slot');
  const btnGolLimpar = root.querySelector('#sm-gol-limpar');
  const renderGolMapa = () => {
    if (!golSlot) return;
    const filtradas = fins.filter(f => {
      if (filtroGol.desfecho && f.desfecho !== filtroGol.desfecho) return false;
      if (filtroGol.corpo && f.parte_do_corpo !== filtroGol.corpo) return false;
      if (filtroGol.situacao && f.situacao !== filtroGol.situacao) return false;
      if (filtroGol.regiao && f.regiao_no_gol !== filtroGol.regiao) return false;
      return true;
    });
    const ativo = Boolean(filtroGol.desfecho || filtroGol.corpo || filtroGol.situacao || filtroGol.regiao);
    if (btnGolLimpar) btnGolLimpar.style.display = ativo ? 'inline-flex' : 'none';

    const comCoord = filtradas.filter(f => {
      const y = Number(f.coord_gol_y), z = Number(f.coord_gol_z);
      return f.coord_gol_y != null && f.coord_gol_z != null && Number.isFinite(y) && Number.isFinite(z) && y >= 0 && y <= 100 && z >= 0 && z <= 100;
    });
    const golsF = filtradas.filter(f => f.desfecho === 'Gol').length;
    const xgF = filtradas.reduce((acc, f) => acc + Number(f.xg || 0), 0);
    const xgotF = filtradas.reduce((acc, f) => acc + Number(f.xgot || 0), 0);
    const convF = filtradas.length ? (golsF * 100 / filtradas.length) : 0;

    golSlot.innerHTML = `
      ${svgGolMapaChutes(comCoord)}
      ${legendaShotmap()}
      <div class="sm-kpi-strip">
        <span class="sm-kpi-chip">Finalizações: <strong>${fmtInt(filtradas.length)}</strong>${comCoord.length < filtradas.length ? ` <small>(${fmtInt(comCoord.length)} no mapa)</small>` : ''}</span>
        <span class="sm-kpi-chip">Gols: <strong style="color:var(--df-win)">${fmtInt(golsF)}</strong> (${fmtNum(convF, 1)}%)</span>
        <span class="sm-kpi-chip">xG: <strong style="color:var(--df-orange)">${fmtNum(xgF, 2)}</strong></span>
        <span class="sm-kpi-chip">xGOT: <strong>${fmtNum(xgotF, 2)}</strong></span>
      </div>`;
  };
  renderGolMapa();

  const bindGolSel = (id, key) => {
    root.querySelector(id)?.addEventListener('change', ev => {
      filtroGol[key] = ev.target.value;
      renderGolMapa();
    });
  };
  bindGolSel('#gf-desfecho', 'desfecho');
  bindGolSel('#gf-corpo', 'corpo');
  bindGolSel('#gf-situacao', 'situacao');
  bindGolSel('#gf-regiao', 'regiao');
  btnGolLimpar?.addEventListener('click', () => {
    filtroGol = { desfecho: '', corpo: '', situacao: '', regiao: '' };
    ['#gf-desfecho', '#gf-corpo', '#gf-situacao', '#gf-regiao'].forEach(s => {
      const el = root.querySelector(s);
      if (el) el.value = '';
    });
    renderGolMapa();
  });

  // Eventos dos filtros Temporada & Clube
  root.querySelector('#p-filtro-temp')?.addEventListener('change', ev => {
    temporadaAtiva = ev.target.value;
    paginaPartidas = 1;
    carregar();
  });
  root.querySelector('#p-filtro-clube')?.addEventListener('change', ev => {
    clubeAtivo = ev.target.value;
    paginaPartidas = 1;
    carregar();
  });
  root.querySelector('#p-limpar-filtros')?.addEventListener('click', () => {
    temporadaAtiva = '';
    clubeAtivo = '';
    paginaPartidas = 1;
    carregar();
  });

  root.querySelector('#btn-todas-temps')?.addEventListener('click', () => {
    temporadaAtiva = '';
    clubeAtivo = '';
    paginaPartidas = 1;
    carregar();
  });

  // Renderiza gráficos ECharts (aguardando script defer se necessário)
  const mountCharts = () => {
    renderCoreLineCharts(root, data);
    renderFullAnalyticsCharts(root, data);
  };
  if (typeof window.echarts !== 'undefined') {
    mountCharts();
  } else {
    let tries = 0;
    const iv = setInterval(() => {
      tries++;
      if (typeof window.echarts !== 'undefined' || tries > 40) {
        clearInterval(iv);
        mountCharts();
      }
    }, 100);
  }

  if (temModelo) inicializarSimulador(a);
}

// Re-renderiza gráficos automaticamente ao trocar tema escuro/claro
document.addEventListener('df:theme', () => {
  if (ultimoPayload) {
    disposeAllCharts();
    renderCoreLineCharts(root, ultimoPayload);
    renderFullAnalyticsCharts(root, ultimoPayload);
  }
});

async function carregar() {
  try {
    const qs = new URLSearchParams();
    if (temporadaAtiva) qs.set('temporada', temporadaAtiva);
    if (clubeAtivo) qs.set('clube_id', clubeAtivo);
    const q = qs.toString() ? `?${qs.toString()}` : '';
    const res = await fetch(`/api/jogador/${idJogador}${q}`);
    if (!res.ok) throw new Error('Atleta não encontrado no banco.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar atleta</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
