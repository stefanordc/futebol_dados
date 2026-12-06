/* ScoutMatch — Dossiê Completo do Atleta, Pares na Mesma Idade (±1 ano) & Simulador de Transferência */
import {
  esc, fmtNum, fmtInt, fmtMoney, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, badgeIdade, badgeTendencia, badgePapelModelo,
  svgRadar, svgCurvaProjecao, svgShotmapSofascore, legendaShotmap, montarEditorNome
} from './ui.js';

const root = document.getElementById('conteudo');
const idJogador = Number(location.pathname.split('/').filter(Boolean).pop());
let temporadaAtiva = new URLSearchParams(location.search).get('temporada') || '';
let opcoesTransf = null;
let simulacaoAtual = null;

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

function render(data) {
  const a = data.perfil;
  document.title = `${a.nome_jogador} | ScoutMatch`;
  const corTier = a.tier?.cor || '#4ad7a0';
  const radarAxes = a.radar.map(r => r.label);
  const radarVals = a.radar.map(r => r.valor);
  const p90 = a.p90 || {};
  const av = a.avancadas || {};
  const pr = data.projecao_resumo || {};
  const fins = data.finalizacoes || [];
  const golsShot = fins.filter(f => f.desfecho === 'Gol').length;
  const xgShot = fins.reduce((s, f) => s + Number(f.xg || 0), 0);

  const xgDiff = av.xg_diff;
  const xgEfic = av.xg_eficiencia;
  const xgotDiff = av.xgot_diff;
  const xaDiff = av.xa_diff;

  root.innerHTML = `
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        <div class="sm-photo-badge">
          ${avatarJogador(a.url_foto, a.nome_jogador, 'xl')}
          <img class="sm-crest-pin" style="width:32px;height:32px;" src="${esc(a.url_escudo || '')}" alt="${esc(a.clube || '')}">
        </div>
        <div class="sm-hero-title">
          <div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:5px;">
            <span class="sm-tier-pill" style="color:${corTier}">${esc(a.tier?.label || '')}</span>
            <span class="df-count">${esc(a.arquetipo)}</span>
            ${badgeIdade(a.idade)}
            ${badgePapelModelo(a.papel_modelo)}
          </div>
          <div id="sm-nome-jogador-slot"></div>
          <div class="sm-hero-sub">
            <a class="sm-cell-club" href="/clube/${a.id_clube}">${escudoClube(a.url_escudo, a.clube, 'sm')} ${esc(a.clube || '—')}</a>
            <span>·</span>
            <a class="sm-cell-club" href="/liga/${a.id_campeonato}">${logoLiga(a.url_liga, a.campeonato, 'xs')} ${esc(a.campeonato || '')} (${a.divisao}ª Div. · Força ${fmtNum(a.forca_liga, 0)})</a>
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
            <a class="df-pill" href="#sm-transfer-mount">Simular Transferência ↓</a>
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
          <span>${pr.eh_veterano ? 'Projeção +3 Anos' : 'Teto Projetado'}</span>
          <strong style="color:${corTier}">${fmtNum(pr.eh_veterano ? (pr.score_3anos_esperado ?? a.potencial) : (pr.score_pico_esperado ?? a.potencial), 1)}</strong>
          <small>${pr.eh_veterano ? `Banda ${fmtNum(pr.score_3anos_conservador, 1)}–${fmtNum(pr.score_3anos_teto, 1)}` : `Pico aos ${pr.idade_pico_esperado ?? (a.posicao === 'Goleiro' ? 27 : 26)}a`}</small>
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
            <h2>Pares Históricos na Mesma Idade (±1 ano)</h2>
            <small>Comparação estrita com atletas da base de treino (900+ min) quando tinham entre <strong>${esc(pr.janela_comparacao || '—')}</strong> — nunca contra números de outras idades</small>
          </div>
        </div>
        ${!data.similares?.length ? '<div class="df-muted">Sem pares históricos suficientes nessa faixa de idade (±1 ano) com 900+ min na base.</div>' : `
          <div style="display:grid;gap:10px;">
            ${data.similares.map(s => `
              <div style="display:grid;gap:6px;padding:11px 13px;border-radius:12px;background:var(--df-raised);border:1px solid var(--df-border-soft);">
                <div style="display:flex;align-items:center;gap:11px;">
                  <a href="/jogador/${s.id_jogador}" style="display:flex;align-items:center;gap:10px;flex:1;min-width:0;">
                    ${avatarJogador(s.url_foto, s.nome_jogador, 'sm')}
                    <div style="min-width:0;">
                      <strong style="display:block;font-size:13px;">${esc(s.nome_jogador)}</strong>
                      <small style="display:inline-flex;align-items:center;gap:5px;color:var(--df-muted);font-size:11px;flex-wrap:wrap;">
                        Comparado aos <strong>${s.idade_comparada}a</strong> (${esc(s.temporada_comparada || '')}) ·
                        ${escudoClube(s.url_escudo_comparado, s.clube_comparado, 'xs')} ${esc(s.clube_comparado || '')} ·
                        Rat ${fmtNum(s.rating_na_idade, 2)} · Score ${fmtNum(s.score_na_idade, 1)}
                      </small>
                    </div>
                  </a>
                  <span class="sm-search-pot">${fmtNum(s.similaridade_pct, 0)}% igual</span>
                  <a class="df-pill" href="/comparar?a=${a.id_jogador}&b=${s.id_jogador}" style="min-height:26px;padding:3px 8px;font-size:11px;">Comparar</a>
                </div>
                <div style="font-size:11.5px;color:var(--df-secondary);padding-left:46px;">
                  <span class="df-muted">Evolução posterior:</span> <strong style="color:${corSigned(s.delta_score_3a) || 'var(--df-text)'}">${esc(s.resumo_trajetoria || '')}</strong>
                </div>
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

  inicializarSimulador(a);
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
