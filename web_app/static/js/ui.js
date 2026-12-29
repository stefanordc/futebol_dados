/* Futebol em Dados — Componentes compartilhados (fotos, escudos, radar SVG, projeção SVG, shotmap SofaScore SVG) */

export const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export function fmtNum(v, d = 1) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
}

export function fmtInt(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return Math.round(Number(v)).toLocaleString('pt-BR');
}

export function fmtMoney(val, moeda = 'EUR') {
  if (!val || Number(val) <= 0) return '—';
  const n = Number(val);
  const sym = moeda === 'EUR' ? '€' : moeda === 'USD' ? 'US$' : moeda === 'GBP' ? '£' : `${moeda} `;
  if (n >= 1_000_000) return `${sym} ${(n / 1_000_000).toFixed(1).replace('.', ',')} M`;
  if (n >= 1_000) return `${sym} ${Math.round(n / 1_000)} mil`;
  return `${sym} ${n}`;
}

export function fmtDate(iso) {
  if (!iso) return '—';
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso);
}

export function ratingClass(r) {
  const n = Number(r);
  if (!Number.isFinite(n) || n <= 0) return 'sm-rate-mid';
  if (n >= 7.3) return 'sm-rate-elite';
  if (n >= 6.85) return 'sm-rate-good';
  if (n >= 6.4) return 'sm-rate-mid';
  return 'sm-rate-low';
}

export function avatarJogador(url, nome, size = 'md') {
  return `<img class="sm-avatar sm-avatar-${size}" src="${esc(url || '')}" alt="${esc(nome || 'Atleta')}">`;
}

export function escudoClube(url, nome, size = 'sm') {
  return `<img class="sm-crest sm-crest-${size}" src="${esc(url || '')}" alt="${esc(nome || 'Clube')}">`;
}

export function logoLiga(url, nome, size = 'sm') {
  return `<img class="sm-crest sm-crest-${size}" src="${esc(url || '')}" alt="${esc(nome || 'Liga')}">`;
}

export function badgeIdade(idade) {
  if (idade === null || idade === undefined) return '';
  const n = Math.floor(Number(idade));
  if (!Number.isFinite(n)) return '';
  const cls = n <= 21 ? 'sm-age-u20' : n <= 25 ? 'sm-age-u23' : 'sm-age-std';
  const tag = n <= 21 ? '< 21a' : n <= 25 ? '22–25a' : '26+ · Exp.';
  return `<span class="sm-age-pill ${cls}">${n}a · ${tag}</span>`;
}

export function badgePapelModelo(papel) {
  if (!papel) return '';
  const cls = papel.em_treino ? 'sm-model-train' : 'sm-model-test';
  return `<span class="sm-model-pill ${cls}" title="Atletas com 900+ min profissionais compõem o lado de treino e teste do modelo">${esc(papel.label)}</span>`;
}

export function badgeTendencia(tendencia, delta) {
  if (!tendencia) return '';
  const cls = tendencia === 'Em ascensão' ? 'sm-trend-up' : tendencia === 'Em ajuste' ? 'sm-trend-down' : 'sm-trend-flat';
  const sinal = delta > 0 ? `+${fmtNum(delta, 2)}` : delta < 0 ? fmtNum(delta, 2) : '0,00';
  const arrow = tendencia === 'Em ascensão' ? '↗' : tendencia === 'Em ajuste' ? '↘' : '→';
  return `<span class="sm-trend ${cls}" title="Variação de rating (metade recente vs inicial)">${arrow} ${esc(tendencia)} (${sinal})</span>`;
}

/* ---------- Radar SVG de Percentis (1 ou 2 atletas sobrepostos) ---------- */
export function svgRadar(axes, seriesList, size = 300) {
  if (!axes || !axes.length) return '<div class="df-muted">Radar indisponível</div>';
  const cx = size / 2, cy = size / 2, maxR = size * 0.34;
  const n = axes.length;
  const angle = i => (-Math.PI / 2) + (i * 2 * Math.PI / n);
  const pt = (i, pct) => {
    const r = (Math.max(0, Math.min(100, pct)) / 100) * maxR;
    return [cx + r * Math.cos(angle(i)), cy + r * Math.sin(angle(i))];
  };

  const rings = [25, 50, 75, 100].map(p => {
    const coords = axes.map((_, i) => pt(i, p).map(x => x.toFixed(1)).join(',')).join(' ');
    return `<polygon points="${coords}" fill="none" stroke="var(--df-border)" stroke-width="${p === 100 ? 1.3 : 0.8}" stroke-dasharray="${p === 100 ? '' : '3 3'}"/>`;
  }).join('');

  const spokes = axes.map((_, i) => {
    const [x, y] = pt(i, 100);
    return `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="var(--df-border)" stroke-width="0.8"/>`;
  }).join('');

  const polys = seriesList.map(s => {
    const vals = s.values;
    const coords = vals.map((v, i) => pt(i, v).map(x => x.toFixed(1)).join(',')).join(' ');
    const dots = vals.map((v, i) => {
      const [x, y] = pt(i, v);
      return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4" fill="${s.color}" stroke="var(--df-surface)" stroke-width="1.5"><title>${esc(s.name)} — ${esc(axes[i])}: percentil ${v}</title></circle>`;
    }).join('');
    return `<polygon points="${coords}" fill="${s.color}" fill-opacity="0.22" stroke="${s.color}" stroke-width="2.4" stroke-linejoin="round"/>${dots}`;
  }).join('');

  const labels = axes.map((lbl, i) => {
    const [x, y] = pt(i, 122);
    const anchor = Math.abs(x - cx) < 12 ? 'middle' : (x > cx ? 'start' : 'end');
    const valTxt = seriesList.length === 1 ? ` (${Math.round(seriesList[0].values[i])})` : '';
    return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle" fill="var(--df-secondary)" font-size="11" font-weight="700">${esc(lbl)}${valTxt}</text>`;
  }).join('');

  return `<svg class="sm-radar-svg" viewBox="-85 0 ${size + 170} ${size}" role="img" aria-label="Radar de percentis por posição">${rings}${spokes}${polys}${labels}</svg>`;
}

/* ---------- Editor Inline de Nome (salva no BigQuery) ---------- */
export function montarEditorNome(slot, { nomeAtual, endpoint, rotulo = 'nome', onSalvo }) {
  if (!slot) return;
  let editando = false;

  function renderSlot(nome) {
    if (!editando) {
      slot.innerHTML = `
        <div class="sm-name-row">
          <h1>${esc(nome)}</h1>
          <button type="button" class="sm-edit-btn" id="sm-btn-edit-nome" title="Editar ${esc(rotulo)}">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
            Editar nome
          </button>
        </div>`;
      slot.querySelector('#sm-btn-edit-nome').addEventListener('click', () => {
        editando = true;
        renderSlot(nome);
      });
      return;
    }

    slot.innerHTML = `
      <form class="sm-edit-form" id="sm-form-edit-nome">
        <input type="text" id="sm-input-nome" value="${esc(nome)}" minlength="2" maxlength="120" required aria-label="Novo ${esc(rotulo)}">
        <button type="submit" class="df-primary-btn" id="sm-btn-salvar-nome">Salvar no banco</button>
        <button type="button" class="df-secondary-btn" id="sm-btn-cancelar-nome">Cancelar</button>
      </form>`;

    const input = slot.querySelector('#sm-input-nome');
    const btnSalvar = slot.querySelector('#sm-btn-salvar-nome');
    const btnCancelar = slot.querySelector('#sm-btn-cancelar-nome');
    input.focus();
    input.select();

    const cancelar = () => { editando = false; renderSlot(nome); };
    btnCancelar.addEventListener('click', cancelar);
    input.addEventListener('keydown', ev => { if (ev.key === 'Escape') cancelar(); });

    slot.querySelector('#sm-form-edit-nome').addEventListener('submit', async ev => {
      ev.preventDefault();
      const novoNome = input.value.trim();
      if (novoNome.length < 2) {
        window.DF?.toast('Informe ao menos 2 caracteres.');
        return;
      }
      if (novoNome === nome) { cancelar(); return; }
      btnSalvar.disabled = true;
      btnSalvar.textContent = 'Salvando…';
      try {
        const res = await fetch(endpoint, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ nome: novoNome }),
        });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(body.detail || `Erro HTTP ${res.status}`);
        editando = false;
        window.DF?.toast(`Nome atualizado para "${body.nome}" no BigQuery!`);
        renderSlot(body.nome);
        if (onSalvo) onSalvo(body.nome);
      } catch (err) {
        btnSalvar.disabled = false;
        btnSalvar.textContent = 'Salvar no banco';
        window.DF?.toast(`Erro ao salvar: ${err.message}`);
      }
    });
  }

  renderSlot(nomeAtual);
}

/* ---------- Curva SVG de Projeção de Carreira (Idade -> Score 0-100) ---------- */
export function svgCurvaProjecao(pontos, cor = '#4ad7a0', comparacao = null) {
  if (!pontos || pontos.length < 2) {
    return '<div class="df-muted">Dados insuficientes para curva de projeção.</div>';
  }
  const W = 540, H = 220, padL = 38, padR = 20, padT = 18, padB = 34;
  const allPts = comparacao ? [...pontos, ...comparacao.pontos] : pontos;
  const minAge = Math.min(...allPts.map(p => p.idade));
  const maxAge = Math.max(...allPts.map(p => p.idade));
  const spanAge = Math.max(1, maxAge - minAge);

  const sx = age => padL + ((age - minAge) / spanAge) * (W - padL - padR);
  const sy = val => padT + ((100 - Math.max(30, Math.min(100, val))) / 70) * (H - padT - padB);

  const grid = [40, 60, 80, 100].map(v => {
    const y = sy(v).toFixed(1);
    return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--df-border)" stroke-dasharray="3 3" stroke-width="0.9"/>
            <text x="${padL - 8}" y="${y}" text-anchor="end" dominant-baseline="middle" fill="var(--df-muted)" font-size="10">${v}</text>`;
  }).join('');

  // Banda de incerteza (conservador -> teto) para série principal
  const upper = pontos.map(p => `${sx(p.idade).toFixed(1)},${sy(p.teto).toFixed(1)}`);
  const lower = [...pontos].reverse().map(p => `${sx(p.idade).toFixed(1)},${sy(p.conservador).toFixed(1)}`);
  const band = `<polygon points="${upper.concat(lower).join(' ')}" fill="${cor}" fill-opacity="0.14"/>`;

  const linePath = pts => pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${sx(p.idade).toFixed(1)},${sy(p.esperado).toFixed(1)}`).join(' ');
  const mainLine = `<path d="${linePath(pontos)}" fill="none" stroke="${cor}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`;
  const mainDots = pontos.map(p => {
    const cx = sx(p.idade).toFixed(1), cy = sy(p.esperado).toFixed(1);
    return `<circle cx="${cx}" cy="${cy}" r="${p.atual ? 5.5 : 3.5}" fill="${p.atual ? '#ff762e' : cor}" stroke="var(--df-surface)" stroke-width="2">
      <title>${p.idade} anos (${p.ano}): Esperado ${p.esperado} | Teto ${p.teto} | Conservador ${p.conservador}</title>
    </circle>`;
  }).join('');

  let compLayer = '';
  if (comparacao && comparacao.pontos?.length >= 2) {
    const c2 = comparacao.cor || '#75bef5';
    compLayer = `<path d="${linePath(comparacao.pontos)}" fill="none" stroke="${c2}" stroke-width="2.6" stroke-dasharray="6 4"/>` +
      comparacao.pontos.map(p => `<circle cx="${sx(p.idade).toFixed(1)}" cy="${sy(p.esperado).toFixed(1)}" r="${p.atual ? 5 : 3}" fill="${c2}" stroke="var(--df-surface)" stroke-width="1.5"><title>${esc(comparacao.nome)} (${p.idade}a): ${p.esperado}</title></circle>`).join('');
  }

  const xLabels = [];
  for (let age = minAge; age <= maxAge; age++) {
    if (spanAge > 10 && (age - minAge) % 2 !== 0 && age !== maxAge) continue;
    xLabels.push(`<text x="${sx(age).toFixed(1)}" y="${H - 12}" text-anchor="middle" fill="var(--df-muted)" font-size="10.5">${age}a</text>`);
  }

  return `<svg class="sm-proj-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Curva de projeção de carreira por idade">
    ${grid}${band}${mainLine}${compLayer}${mainDots}${xLabels.join('')}
  </svg>`;
}

/* ---------- Mapa de Finalizações SofaScore (Half-Pitch + Gol de Frente) ---------- */
const COR_DESFECHO = {
  'Gol': '#4ad7a0',
  'Defendido pelo goleiro': '#75bef5',
  'Na trave': '#f2bf63',
  'Bloqueado': '#bba0ff',
  'Para fora': '#ff7385',
};

export function svgShotmapSofascore(finalizacoes) {
  const W = 520, H = 360;
  const pad = 16;
  const pw = W - pad * 2, ph = H - pad * 2;
  // SofaScore: x=0 (linha de fundo/gol no topo) até x=50 (meio-campo embaixo); y=0..100 largura
  const dots = (finalizacoes || []).filter(f => f.coord_jogador_x != null && f.coord_jogador_y != null).map(f => {
    const x = Math.min(50, Math.max(0, Number(f.coord_jogador_x)));
    const y = Math.min(100, Math.max(0, Number(f.coord_jogador_y)));
    const px = pad + (y / 100) * pw;
    const py = pad + (x / 50) * ph;
    const xg = Number(f.xg || 0.05);
    const r = Math.min(11, Math.max(4.5, 4 + Math.sqrt(xg) * 9));
    const cor = COR_DESFECHO[f.desfecho] || '#c6ceda';
    const isGoal = f.desfecho === 'Gol';
    return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${r.toFixed(1)}" fill="${cor}" fill-opacity="${isGoal ? 0.95 : 0.72}" stroke="${isGoal ? '#ffffff' : '#0c0e13'}" stroke-width="${isGoal ? 2 : 1}">
      <title>${esc(f.nome_jogador || '')} (${f.minuto}') · ${esc(f.desfecho)} · xG ${fmtNum(xg, 2)} · ${esc(f.parte_do_corpo || '')} · ${esc(f.situacao || '')}</title>
    </circle>`;
  }).join('');

  const st = 'fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="1.6"';
  return `<svg class="sm-pitch-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Mapa de finalizações no meio-campo ofensivo">
    <rect width="${W}" height="${H}" rx="12" fill="#123d26"/>
    <rect x="${pad}" y="${pad}" width="${pw}" height="${ph}" ${st}/>
    <rect x="${pad + pw * 0.21}" y="${pad}" width="${pw * 0.58}" height="${ph * 0.33}" ${st}/>
    <rect x="${pad + pw * 0.36}" y="${pad}" width="${pw * 0.28}" height="${ph * 0.11}" ${st}/>
    <rect x="${pad + pw * 0.44}" y="${pad - 7}" width="${pw * 0.12}" height="7" fill="none" stroke="#fff" stroke-width="2"/>
    <circle cx="${W / 2}" cy="${pad + ph * 0.22}" r="2.8" fill="rgba(255,255,255,0.75)"/>
    <path d="M ${pad + pw * 0.39} ${pad + ph * 0.33} A 48 48 0 0 0 ${pad + pw * 0.61} ${pad + ph * 0.33}" ${st}/>
    <path d="M ${W / 2 - 55} ${pad + ph} A 55 55 0 0 1 ${W / 2 + 55} ${pad + ph}" ${st}/>
    ${dots}
  </svg>`;
}

export function legendaShotmap() {
  return `<div class="sm-shot-legend">${Object.entries(COR_DESFECHO).map(([k, c]) =>
    `<span><i style="background:${c}"></i>${esc(k)}</span>`
  ).join('')}</div>`;
}

/* ---------- Mapa Frontal do Gol SofaScore (coord_gol_y, coord_gol_z) ---------- */
export function svgGolMapaChutes(finalizacoes) {
  const W = 600, H = 310;
  // Moldura oficial 3:1 (traves x=120..480, altura y=138..258)
  const gxL = 120, gxR = 480, gw = gxR - gxL; // 360px
  const gyTop = 138, gyBot = 258, gh = gyBot - gyTop; // 120px

  const mapX = yRaw => {
    const y = Number(yRaw);
    if (y >= 45 && y <= 55) return gxL + ((55 - y) / 10) * gw;
    if (y > 55) return gxL - Math.min(104, (y - 55) * 6.5);
    return gxR + Math.min(104, (45 - y) * 6.5);
  };
  const mapY = zRaw => {
    const z = Math.max(0, Number(zRaw));
    if (z <= 38.5) return gyBot - (z / 38.5) * gh;
    return gyTop - Math.min(120, (z - 38.5) * 2.1);
  };

  // Rede do gol (linhas sutis verticais e horizontais)
  const netV = Array.from({ length: 13 }, (_, i) => {
    const x = gxL + (i + 1) * (gw / 14);
    return `<line x1="${x.toFixed(1)}" y1="${gyTop}" x2="${x.toFixed(1)}" y2="${gyBot}"/>`;
  }).join('');
  const netH = Array.from({ length: 5 }, (_, i) => {
    const y = gyTop + (i + 1) * (gh / 6);
    return `<line x1="${gxL}" y1="${y.toFixed(1)}" x2="${gxR}" y2="${y.toFixed(1)}"/>`;
  }).join('');

  // Guias sutis das 9 zonas do gol (terços verticais e horizontais)
  const zones = `
    <line x1="${gxL + gw / 3}" y1="${gyTop}" x2="${gxL + gw / 3}" y2="${gyBot}" stroke="rgba(255,255,255,0.16)" stroke-dasharray="4 4" stroke-width="1"/>
    <line x1="${gxL + (2 * gw) / 3}" y1="${gyTop}" x2="${gxL + (2 * gw) / 3}" y2="${gyBot}" stroke="rgba(255,255,255,0.16)" stroke-dasharray="4 4" stroke-width="1"/>
    <line x1="${gxL}" y1="${gyTop + gh / 2}" x2="${gxR}" y2="${gyTop + gh / 2}" stroke="rgba(255,255,255,0.16)" stroke-dasharray="4 4" stroke-width="1"/>
  `;

  const valid = (finalizacoes || []).filter(f => {
    const y = Number(f.coord_gol_y), z = Number(f.coord_gol_z);
    return f.coord_gol_y != null && f.coord_gol_z != null && Number.isFinite(y) && Number.isFinite(z) && y >= 0 && y <= 100 && z >= 0 && z <= 100;
  });

  // Desenha gols por cima dos demais chutes para nunca ficarem escondidos
  const ordered = [...valid].sort((a, b) => (a.desfecho === 'Gol' ? 1 : 0) - (b.desfecho === 'Gol' ? 1 : 0));

  const dots = ordered.map(f => {
    const px = mapX(f.coord_gol_y);
    const py = mapY(f.coord_gol_z);
    const xg = Number(f.xg || 0.05);
    const isGoal = f.desfecho === 'Gol';
    const r = Math.min(10.5, Math.max(4.5, 4.2 + Math.sqrt(xg) * 8.2));
    const cor = COR_DESFECHO[f.desfecho] || '#c6ceda';
    const tip = [
      f.data_partida ? fmtDate(f.data_partida) : '',
      f.minuto != null ? `${f.minuto}'` : '',
      f.desfecho || '',
      f.parte_do_corpo || '',
      f.situacao || '',
      f.regiao_no_gol || '',
      `xG ${fmtNum(xg, 2)}${f.xgot ? ` · xGOT ${fmtNum(f.xgot, 2)}` : ''}`,
    ].filter(Boolean).join(' · ');
    return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${r.toFixed(1)}" fill="${cor}" fill-opacity="${isGoal ? 0.94 : 0.76}" stroke="${isGoal ? '#ffffff' : '#0b0e14'}" stroke-width="${isGoal ? 2 : 1.1}" style="cursor:pointer;">
      <title>${esc(tip)}</title>
    </circle>`;
  }).join('');

  return `<svg class="sm-goal-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Mapa frontal do gol com destino das finalizações">
    <defs>
      <linearGradient id="smGoalSky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#0d1524"/>
        <stop offset="100%" stop-color="#132236"/>
      </linearGradient>
      <linearGradient id="smGoalGrass" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#165a34"/>
        <stop offset="100%" stop-color="#0e3b22"/>
      </linearGradient>
    </defs>
    <rect width="${W}" height="${H}" rx="12" fill="url(#smGoalSky)"/>
    <rect x="0" y="${gyBot}" width="${W}" height="${H - gyBot}" fill="url(#smGoalGrass)"/>
    <line x1="0" y1="${gyBot}" x2="${W}" y2="${gyBot}" stroke="rgba(255,255,255,0.42)" stroke-width="1.8"/>

    <!-- Fundo da rede com profundidade sutil -->
    <polygon points="${gxL},${gyTop} ${gxL + 16},${gyTop + 14} ${gxR - 16},${gyTop + 14} ${gxR},${gyTop}" fill="rgba(255,255,255,0.06)"/>
    <rect x="${gxL}" y="${gyTop}" width="${gw}" height="${gh}" fill="rgba(7,16,28,0.45)"/>
    <g stroke="rgba(255,255,255,0.13)" stroke-width="0.9">${netV}${netH}</g>
    ${zones}

    <!-- Rótulos discretos de referência espacial -->
    <text x="58" y="198" text-anchor="middle" fill="rgba(255,255,255,0.28)" font-size="10" font-weight="700">FORA ESQ.</text>
    <text x="542" y="198" text-anchor="middle" fill="rgba(255,255,255,0.28)" font-size="10" font-weight="700">FORA DIR.</text>
    <text x="300" y="24" text-anchor="middle" fill="rgba(255,255,255,0.28)" font-size="10" font-weight="700">POR CIMA DO TRAVESSÃO</text>

    <!-- Traves e Travessão -->
    <path d="M ${gxL} ${gyBot} L ${gxL} ${gyTop} L ${gxR} ${gyTop} L ${gxR} ${gyBot}" fill="none" stroke="#f4f7fb" stroke-width="6.5" stroke-linecap="square" stroke-linejoin="miter"/>

    <!-- Finalizações plotadas -->
    ${dots}
  </svg>`;
}

/* ---------- Bandeiras de Países (PT-BR / EN -> ISO FlagCDN) ---------- */
const PAIS_ISO = {
  'afeganistao': 'af', 'africa do sul': 'za', 'albania': 'al', 'alemanha': 'de',
  'andorra': 'ad', 'angola': 'ao', 'antigua e barbuda': 'ag', 'arabia saudita': 'sa',
  'argelia': 'dz', 'argentina': 'ar', 'armenia': 'am', 'aruba': 'aw', 'australia': 'au',
  'austria': 'at', 'azerbaijao': 'az', 'bahamas': 'bs', 'bahrein': 'bh', 'bangladesh': 'bd',
  'barbados': 'bb', 'belgica': 'be', 'belize': 'bz', 'benin': 'bj', 'bermudas': 'bm',
  'bielorrussia': 'by', 'bolivia': 'bo', 'bosnia e herzegovina': 'ba', 'bosnia': 'ba',
  'botsuana': 'bw', 'brasil': 'br', 'brazil': 'br', 'brunei': 'bn', 'bulgaria': 'bg',
  'burkina faso': 'bf', 'burundi': 'bi', 'butao': 'bt', 'cabo verde': 'cv', 'camaroes': 'cm',
  'camboja': 'kh', 'canada': 'ca', 'catar': 'qa', 'qatar': 'qa', 'cazaquistao': 'kz',
  'chade': 'td', 'chile': 'cl', 'china': 'cn', 'chipre': 'cy', 'colombia': 'co',
  'comores': 'km', 'congo': 'cg', 'republica democratica do congo': 'cd', 'rd congo': 'cd',
  'coreia do norte': 'kp', 'coreia do sul': 'kr', 'south korea': 'kr', 'costa do marfim': 'ci',
  'costa rica': 'cr', 'croacia': 'hr', 'cuba': 'cu', 'curacao': 'cw', 'dinamarca': 'dk',
  'djibuti': 'dj', 'dominica': 'dm', 'egito': 'eg', 'el salvador': 'sv',
  'emirados arabes unidos': 'ae', 'equador': 'ec', 'eritreia': 'er', 'escocia': 'gb-sct',
  'scotland': 'gb-sct', 'eslovaquia': 'sk', 'eslovenia': 'si', 'espanha': 'es', 'spain': 'es',
  'estados unidos': 'us', 'eua': 'us', 'usa': 'us', 'estonia': 'ee', 'etiopia': 'et',
  'fiji': 'fj', 'filipinas': 'ph', 'finlandia': 'fi', 'franca': 'fr', 'france': 'fr',
  'gabao': 'ga', 'gambia': 'gm', 'gana': 'gh', 'georgia': 'ge', 'gibraltar': 'gi',
  'granada': 'gd', 'grecia': 'gr', 'guadalupe': 'gp', 'guam': 'gu', 'guatemala': 'gt',
  'guiana': 'gy', 'guiana francesa': 'gf', 'guine': 'gn', 'guine-bissau': 'gw',
  'guine equatorial': 'gq', 'haiti': 'ht', 'holanda': 'nl', 'paises baixos': 'nl',
  'netherlands': 'nl', 'honduras': 'hn', 'hong kong': 'hk', 'hungria': 'hu', 'iemen': 'ye',
  'ilhas faroe': 'fo', 'ilhas feroe': 'fo', 'india': 'in', 'indonesia': 'id',
  'inglaterra': 'gb-eng', 'england': 'gb-eng', 'ira': 'ir', 'iraque': 'iq', 'irlanda': 'ie',
  'irlanda do norte': 'gb-nir', 'northern ireland': 'gb-nir', 'islandia': 'is', 'israel': 'il',
  'italia': 'it', 'italy': 'it', 'jamaica': 'jm', 'japao': 'jp', 'japan': 'jp',
  'jordania': 'jo', 'kosovo': 'xk', 'kuwait': 'kw', 'laos': 'la', 'lesoto': 'ls',
  'letonia': 'lv', 'libano': 'lb', 'liberia': 'lr', 'libia': 'ly', 'liechtenstein': 'li',
  'lituania': 'lt', 'luxemburgo': 'lu', 'macau': 'mo', 'macedonia do norte': 'mk',
  'macedonia': 'mk', 'madagascar': 'mg', 'malasia': 'my', 'malaui': 'mw', 'maldivas': 'mv',
  'mali': 'ml', 'malta': 'mt', 'marrocos': 'ma', 'martinica': 'mq', 'mauricio': 'mu',
  'mauritania': 'mr', 'mexico': 'mx', 'mianmar': 'mm', 'mocambique': 'mz', 'moldavia': 'md',
  'monaco': 'mc', 'mongolia': 'mn', 'montenegro': 'me', 'montserrat': 'ms', 'namibia': 'na',
  'nepal': 'np', 'nicaragua': 'ni', 'niger': 'ne', 'nigeria': 'ng', 'noruega': 'no',
  'nova caledonia': 'nc', 'nova zelandia': 'nz', 'oma': 'om', 'pais de gales': 'gb-wls',
  'gales': 'gb-wls', 'wales': 'gb-wls', 'palestina': 'ps', 'panama': 'pa',
  'papua nova guine': 'pg', 'paquistao': 'pk', 'paraguai': 'py', 'peru': 'pe',
  'polonia': 'pl', 'porto rico': 'pr', 'portugal': 'pt', 'quenia': 'ke', 'quirguistao': 'kg',
  'reino unido': 'gb', 'republica centro-africana': 'cf', 'republica dominicana': 'do',
  'republica tcheca': 'cz', 'tchequia': 'cz', 'romenia': 'ro', 'ruanda': 'rw', 'russia': 'ru',
  'samoa': 'ws', 'san marino': 'sm', 'santa lucia': 'lc', 'sao cristovao e nevis': 'kn',
  'sao tome e principe': 'st', 'sao vicente e granadinas': 'vc', 'senegal': 'sn',
  'serra leoa': 'sl', 'servia': 'rs', 'singapura': 'sg', 'siria': 'sy', 'somalia': 'so',
  'sri lanka': 'lk', 'sudao': 'sd', 'sudao do sul': 'ss', 'suecia': 'se', 'suica': 'ch',
  'suriname': 'sr', 'tailandia': 'th', 'taiwan': 'tw', 'tajiquistao': 'tj', 'tanzania': 'tz',
  'timor-leste': 'tl', 'togo': 'tg', 'tonga': 'to', 'trinidad e tobago': 'tt', 'tunisia': 'tn',
  'turcomenistao': 'tm', 'turquia': 'tr', 'turkiye': 'tr', 'ucrania': 'ua', 'uganda': 'ug',
  'uruguai': 'uy', 'uzbequistao': 'uz', 'vanuatu': 'vu', 'venezuela': 've', 'vietna': 'vn',
  'zambia': 'zm', 'zimbabue': 'zw',
};

function normPais(nome) {
  return String(nome || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
}

export function codigoPaisISO(pais) {
  if (!pais) return null;
  const k = normPais(pais);
  return PAIS_ISO[k] || null;
}

export function bandeiraPais(pais, size = 'sm') {
  if (!pais) return '';
  const code = codigoPaisISO(pais);
  if (!code) {
    return `<span class="sm-flag-fallback sm-flag-${size}" title="${esc(pais)}">${esc(pais.slice(0, 2).toUpperCase())}</span>`;
  }
  return `<img class="sm-flag sm-flag-${size}" src="/api/img/flag/${code}" alt="${esc(pais)}" title="${esc(pais)}" loading="lazy">`;
}

export function fmtAltura(cm) {
  if (cm === null || cm === undefined || Number(cm) <= 0) return '—';
  const n = Math.round(Number(cm));
  return `${(n / 100).toFixed(2).replace('.', ',')} m (${n} cm)`;
}
