/* Futebol em Dados — Comparador de Atletas (Head-to-Head) */
import {
  esc, fmtNum, fmtInt, fmtMoney, ratingClass,
  avatarJogador, escudoClube, badgeIdade, svgRadar, svgCurvaProjecao
} from './ui.js';

const root = document.getElementById('conteudo');
const params = new URLSearchParams(location.search);
let idA = Number(params.get('a') || 0);
let idB = Number(params.get('b') || 0);
let opcoes = [];

async function carregarOpcoes() {
  const res = await fetch('/api/talentos?todas_idades=true&min_minutos=180&limite=250&ordenar=potencial');
  const data = await res.json();
  opcoes = data.itens || [];
  if (!idA && opcoes.length >= 1) idA = opcoes[0].id_jogador;
  if (!idB && opcoes.length >= 2) {
    const mesmoPos = opcoes.find(x => x.id_jogador !== idA && x.posicao === opcoes.find(o => o.id_jogador === idA)?.posicao);
    idB = (mesmoPos || opcoes.find(x => x.id_jogador !== idA)).id_jogador;
  }
}

function cmpRow(label, valA, valB, dec = 2) {
  const a = Number(valA ?? 0), b = Number(valB ?? 0);
  const max = Math.max(a, b, 0.01);
  const pA = Math.min(100, (a / max) * 100);
  const pB = Math.min(100, (b / max) * 100);
  return `
    <div class="sm-cmp-bar-row">
      <div class="sm-cmp-val-l" style="color:${a >= b ? '#ff762e' : 'var(--df-secondary)'}">${valA == null ? '—' : fmtNum(a, dec)}</div>
      <div class="sm-cmp-bar-left"><div style="width:${pA}%;background:#ff762e;border-radius:999px;"></div></div>
      <div class="sm-cmp-label">${esc(label)}</div>
      <div class="sm-cmp-bar-right"><div style="width:${pB}%;background:#75bef5;border-radius:999px;"></div></div>
      <div class="sm-cmp-val-r" style="color:${b >= a ? '#75bef5' : 'var(--df-secondary)'}">${valB == null ? '—' : fmtNum(b, dec)}</div>
    </div>`;
}

function cardResumo(a, cor) {
  return `
    <a class="sm-card" href="/jogador/${a.id_jogador}" style="display:flex;align-items:center;gap:16px;border-top:3px solid ${cor};">
      <div class="sm-photo-badge">
        ${avatarJogador(a.url_foto, a.nome_jogador, 'lg')}
        <img class="sm-crest-pin" src="${esc(a.url_escudo || '')}" alt="${esc(a.clube || '')}">
      </div>
      <div style="flex:1;min-width:0;">
        <h3 style="margin:0 0 4px;font-size:18px;">${esc(a.nome_jogador)}</h3>
        <div style="font-size:12px;color:var(--df-muted);display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
          <span>${esc(a.clube)}</span> · <span>${esc(a.posicao)}</span> · ${badgeIdade(a.idade)}
        </div>
        <div style="margin-top:8px;display:flex;gap:12px;font-size:12px;">
          <span>Atual: <strong>${fmtNum(a.score_atual, 1)}</strong></span>
          <span>Projeção: <strong style="color:${cor}">${fmtNum(a.potencial, 1)}</strong></span>
          <span>Rating: <span class="sm-rate ${ratingClass(a.rating)}">${fmtNum(a.rating, 2)}</span></span>
        </div>
      </div>
    </a>`;
}

async function renderComparacao() {
  if (!idA || !idB) {
    root.innerHTML = '<div class="df-empty"><h3>Base insuficiente para comparação</h3></div>';
    return;
  }
  const res = await fetch(`/api/comparar?a=${idA}&b=${idB}`);
  if (!res.ok) {
    root.innerHTML = '<div class="df-error"><h3>Não foi possível carregar os atletas selecionados.</h3></div>';
    return;
  }
  const { atleta_a: a, atleta_b: b } = await res.json();

  const mesmaPos = a.posicao === b.posicao;
  const axes = a.radar.map(r => r.label);
  const valsA = a.radar.map(r => r.valor);
  const valsB = mesmaPos
    ? b.radar.map(r => r.valor)
    : axes.map((_, i) => b.radar[i]?.valor ?? 50);

  const optsHtml = sel => opcoes.map(o =>
    `<option value="${o.id_jogador}" ${o.id_jogador === sel ? 'selected' : ''}>${esc(o.nome_jogador)} (${esc(o.clube)} · ${esc(o.posicao)} · ${o.idade != null ? Math.floor(o.idade) : '?'}a · Pot ${o.potencial})</option>`
  ).join('');

  root.innerHTML = `
    <section class="df-intro">
      <div>
        <div class="df-eyebrow"><span class="df-live-indicator"></span> SCOUTING HEAD-TO-HEAD</div>
        <h1>Comparador de Atletas & Projeção</h1>
        <p>Compare dois jogadores lado a lado em percentis, métricas por 90 minutos e curva de projeção de carreira.</p>
      </div>
    </section>

    <section class="sm-filter-bar">
      <div class="sm-field sm-field-grow">
        <label for="sel-a" style="color:#ff762e">Atleta A (Laranja)</label>
        <select id="sel-a">${optsHtml(idA)}</select>
      </div>
      <div class="sm-field sm-field-grow">
        <label for="sel-b" style="color:#75bef5">Atleta B (Azul)</label>
        <select id="sel-b">${optsHtml(idB)}</select>
      </div>
    </section>

    <div class="sm-grid-2">
      ${cardResumo(a, '#ff762e')}
      ${cardResumo(b, '#75bef5')}
    </div>

    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Radar de Percentis Sobreposto</h2>
            <small>${mesmaPos ? `Mesma posição (${esc(a.posicao)})` : `Posições diferentes (${esc(a.posicao)} vs ${esc(b.posicao)}) — eixos baseados em ${esc(a.nome_jogador)}`}</small>
          </div>
        </div>
        ${svgRadar(axes, [
          { name: a.nome_jogador, values: valsA, color: '#ff762e' },
          { name: b.nome_jogador, values: valsB, color: '#75bef5' },
        ], 330)}
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Curva de Projeção de Carreira</h2>
            <small>Comparação da trajetória projetada por idade</small>
          </div>
        </div>
        ${svgCurvaProjecao(a.curva_projecao, '#ff762e', { nome: b.nome_jogador, pontos: b.curva_projecao, cor: '#75bef5' })}
        <div style="display:flex;gap:16px;justify-content:center;font-size:12px;margin-top:8px;">
          <span><strong style="color:#ff762e">━━</strong> ${esc(a.nome_jogador)} (Pot ${fmtNum(a.potencial, 1)})</span>
          <span><strong style="color:#75bef5">┅┅</strong> ${esc(b.nome_jogador)} (Pot ${fmtNum(b.potencial, 1)})</span>
        </div>
      </section>
    </div>

    <section class="sm-card">
      <div class="sm-card-head">
        <div><h2>Comparativo Detalhado (por 90 minutos)</h2><small>Valores normalizados pela minutagem em campo</small></div>
        <div style="font-size:12px;color:var(--df-muted);">
          ${esc(a.nome_jogador)}: ${fmtInt(a.minutos)}' (${fmtMoney(a.valor_mercado)}) · ${esc(b.nome_jogador)}: ${fmtInt(b.minutos)}' (${fmtMoney(b.valor_mercado)})
        </div>
      </div>
      ${cmpRow('Score Atual', a.score_atual, b.score_atual, 1)}
      ${cmpRow('Teto Projetado', a.potencial, b.potencial, 1)}
      ${cmpRow('Rating Médio', a.rating, b.rating, 2)}
      ${cmpRow('Gols / 90', a.p90.gols, b.p90.gols, 2)}
      ${cmpRow('xG / 90', a.p90.xg, b.p90.xg, 2)}
      ${cmpRow('Assistências / 90', a.p90.assistencias, b.p90.assistencias, 2)}
      ${cmpRow('xA / 90', a.p90.xa, b.p90.xa, 2)}
      ${cmpRow('Passes Decisivos / 90', a.p90.passes_decisivos, b.p90.passes_decisivos, 2)}
      ${cmpRow('Passes Certos / 90', a.p90.passes_certos, b.p90.passes_certos, 1)}
      ${cmpRow('Acerto de Passe (%)', a.p90.acerto_passe_pct, b.p90.acerto_passe_pct, 1)}
      ${cmpRow('Dribles Certos / 90', a.p90.dribles_certos, b.p90.dribles_certos, 2)}
      ${cmpRow('Conduções Prog. / 90', a.p90.conducoes_progressivas, b.p90.conducoes_progressivas, 2)}
      ${cmpRow('Desarmes / 90', a.p90.desarmes, b.p90.desarmes, 2)}
      ${cmpRow('Interceptações / 90', a.p90.interceptacoes, b.p90.interceptacoes, 2)}
      ${cmpRow('Recuperações / 90', a.p90.recuperacoes_bola, b.p90.recuperacoes_bola, 2)}
      ${cmpRow('Distância (km/90)', a.p90.distancia_km, b.p90.distancia_km, 2)}
      ${cmpRow('Velocidade Máx. (km/h)', a.p90.vel_max_kmh, b.p90.vel_max_kmh, 1)}
    </section>
  `;

  root.querySelector('#sel-a').addEventListener('change', ev => {
    idA = Number(ev.target.value);
    history.replaceState(null, '', `/comparar?a=${idA}&b=${idB}`);
    renderComparacao();
  });
  root.querySelector('#sel-b').addEventListener('change', ev => {
    idB = Number(ev.target.value);
    history.replaceState(null, '', `/comparar?a=${idA}&b=${idB}`);
    renderComparacao();
  });
}

(async () => {
  try {
    await carregarOpcoes();
    await renderComparacao();
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro no comparador</h3><p>${esc(err.message)}</p></div>`;
  }
})();
