/* Futebol em Dados — Gráficos Interativos e Animados (Apache ECharts 5) para o Perfil do Técnico
 * PPG, Rating Médio e Aproveitamento (por temporada e por clube do maior para o menor),
 * Clean Sheets & Clean Goals, e todas as estatísticas coletivas do banco de dados.
 */
import { fmtNum, fmtInt, fmtDate } from './ui.js';

let activeCharts = [];
let resizeBound = false;

export function disposeCoachCharts() {
  for (const ch of activeCharts) {
    try { ch.dispose(); } catch {}
  }
  activeCharts = [];
}

function getPalette() {
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  return {
    text: isLight ? '#18212f' : '#e8edf5',
    muted: isLight ? '#5c6b80' : '#96a5ba',
    grid: isLight ? 'rgba(24,33,47,0.10)' : 'rgba(255,255,255,0.08)',
    surface: isLight ? '#ffffff' : '#141923',
    tooltipBg: isLight ? 'rgba(255,255,255,0.96)' : 'rgba(15,19,28,0.96)',
    tooltipBorder: isLight ? '#d8e0ec' : '#2a3447',
    orange: '#ff762e',
    green: '#4ad7a0',
    blue: '#75bef5',
    yellow: '#f2bf63',
    purple: '#bba0ff',
    red: '#ff7385',
    cyan: '#38d9d9',
  };
}

function hexRgba(hex, a) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map(c => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

function areaGrad(hex, top = 0.30, bot = 0.02) {
  if (typeof window.echarts === 'undefined') return hex;
  return new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: hexRgba(hex, top) },
    { offset: 1, color: hexRgba(hex, bot) },
  ]);
}

function barGradV(hex) {
  if (typeof window.echarts === 'undefined') return hex;
  return new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: hex },
    { offset: 1, color: hexRgba(hex, 0.45) },
  ]);
}

function createChart(el, option) {
  if (!el || typeof window.echarts === 'undefined') return null;
  const inst = window.echarts.init(el, null, { renderer: 'canvas' });
  inst.setOption({
    animation: true,
    animationDuration: 850,
    animationEasing: 'cubicOut',
    animationDurationUpdate: 500,
    textStyle: { fontFamily: 'inherit' },
    ...option,
  });
  activeCharts.push(inst);
  if (!resizeBound) {
    resizeBound = true;
    window.addEventListener('resize', () => {
      for (const c of activeCharts) {
        try { c.resize(); } catch {}
      }
    });
  }
  return inst;
}

function emptyBox(el, msg) {
  if (!el) return;
  el.style.height = 'auto';
  el.innerHTML = `<div class="df-muted" style="padding:36px 16px;text-align:center;font-size:13px;">${msg}</div>`;
}

function baseTooltip(P, trigger = 'axis') {
  return {
    trigger,
    backgroundColor: P.tooltipBg,
    borderColor: P.tooltipBorder,
    borderWidth: 1,
    textStyle: { color: P.text, fontSize: 12 },
    padding: [10, 13],
    extraCssText: 'border-radius:10px;box-shadow:0 10px 28px rgba(0,0,0,0.35);',
  };
}

export function renderCoachCharts(root, data) {
  const P = getPalette();
  const temps = data.por_temporada || [];
  const clubesAll = data.por_clube || [];
  const res = data.resumo || {};
  const m = data.estatisticas_medias || {};
  const t = data.estatisticas_totais || {};
  const partidas = [...(data.partidas || [])].reverse();

  // =========================================================================
  // 1. PONTOS POR JOGO (PPG) — POR TEMPORADA E POR CLUBE (MAIOR -> MENOR)
  // =========================================================================
  const elPpgTemp = root.querySelector('#ch-tec-ppg-temp');
  const tPpg = temps.filter(x => x.pontos_por_jogo != null);
  if (!tPpg.length) {
    emptyBox(elPpgTemp, 'Sem dados de pontos por jogo por temporada.');
  } else {
    createChart(elPpgTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: p => {
          const r = tPpg[p[0].dataIndex];
          return `<strong>Temporada ${r.temporada}</strong><br/>
            Pontos / jogo: <strong style="color:${P.orange}">${fmtNum(r.pontos_por_jogo, 2)}</strong><br/>
            Jogos: ${fmtInt(r.jogos)} (${r.vitorias}V · ${r.empates}E · ${r.derrotas}D)<br/>
            Aproveitamento: ${fmtNum(r.aproveitamento_pct, 1)}%`;
        },
      },
      grid: { left: 46, right: 20, top: 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: tPpg.map(x => x.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value', min: 0, max: 3,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: v => Number(v).toFixed(1) },
      },
      series: [{
        name: 'Pontos / Jogo',
        type: 'line', smooth: 0.35, symbol: 'circle', symbolSize: 8,
        data: tPpg.map(x => Number(x.pontos_por_jogo)),
        itemStyle: { color: P.orange, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.orange },
        areaStyle: { color: areaGrad(P.orange, 0.30, 0.02) },
        label: { show: tPpg.length <= 12, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
        markLine: {
          silent: true, symbol: 'none',
          lineStyle: { type: 'dashed', color: P.blue, opacity: 0.7 },
          label: { color: P.blue, fontSize: 10.5, formatter: 'Média: {c}' },
          data: [{ type: 'average' }],
        },
      }],
    });
  }

  const elPpgClube = root.querySelector('#ch-tec-ppg-clube');
  const cPpg = [...clubesAll]
    .filter(x => x.pontos_por_jogo != null)
    .sort((a, b) => (b.pontos_por_jogo - a.pontos_por_jogo) || (b.jogos - a.jogos));
  if (!cPpg.length) {
    emptyBox(elPpgClube, 'Sem dados de pontos por jogo por clube.');
  } else {
    const rot = cPpg.length > 5 ? 24 : 0;
    createChart(elPpgClube, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = cPpg[p[0].dataIndex];
          return `<strong>${r.clube}</strong><br/>
            Pontos / jogo: <strong style="color:${P.orange}">${fmtNum(r.pontos_por_jogo, 2)}</strong><br/>
            Jogos: ${fmtInt(r.jogos)} (${r.vitorias}V · ${r.empates}E · ${r.derrotas}D)<br/>
            Aproveitamento: ${fmtNum(r.aproveitamento_pct, 1)}%`;
        },
      },
      grid: { left: 46, right: 18, top: 26, bottom: rot ? 66 : 40 },
      xAxis: {
        type: 'category',
        data: cPpg.map(x => x.clube),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11, rotate: rot, interval: 0, width: 100, overflow: 'truncate' },
      },
      yAxis: {
        type: 'value', min: 0, max: 3,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: v => Number(v).toFixed(1) },
      },
      series: [{
        name: 'PPG por Clube',
        type: 'bar', barMaxWidth: 38,
        data: cPpg.map(x => Number(x.pontos_por_jogo)),
        itemStyle: { color: barGradV(P.orange), borderRadius: [7, 7, 0, 0] },
        label: { show: cPpg.length <= 14, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
      }],
    });
  }

  // =========================================================================
  // 2. RATING MÉDIO — POR TEMPORADA E POR CLUBE (MAIOR -> MENOR)
  // =========================================================================
  const elRatTemp = root.querySelector('#ch-tec-rat-temp');
  const tRat = temps.filter(x => x.rating != null);
  if (!tRat.length) {
    emptyBox(elRatTemp, 'Sem dados de rating médio por temporada.');
  } else {
    const vals = tRat.map(x => Number(x.rating));
    const minY = Math.max(5.0, Math.floor((Math.min(...vals) - 0.3) * 2) / 2);
    const maxY = Math.min(9.0, Math.ceil((Math.max(...vals) + 0.3) * 2) / 2);
    createChart(elRatTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: p => {
          const r = tRat[p[0].dataIndex];
          return `<strong>Temporada ${r.temporada}</strong><br/>
            Rating médio: <strong style="color:${P.blue}">${fmtNum(r.rating, 2)}</strong><br/>
            Jogos: ${fmtInt(r.jogos)} · Posse: ${r.posse_media != null ? `${fmtNum(r.posse_media, 1)}%` : '—'}`;
        },
      },
      grid: { left: 46, right: 20, top: 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: tRat.map(x => x.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value', min: minY, max: maxY,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: v => Number(v).toFixed(1) },
      },
      series: [{
        name: 'Rating Médio',
        type: 'line', smooth: 0.35, symbol: 'circle', symbolSize: 8,
        data: vals,
        itemStyle: { color: P.blue, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.blue },
        areaStyle: { color: areaGrad(P.blue, 0.28, 0.02) },
        label: { show: tRat.length <= 12, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
        markLine: {
          silent: true, symbol: 'none',
          lineStyle: { type: 'dashed', color: P.orange, opacity: 0.7 },
          label: { color: P.orange, fontSize: 10.5, formatter: 'Média: {c}' },
          data: [{ type: 'average' }],
        },
      }],
    });
  }

  const elRatClube = root.querySelector('#ch-tec-rat-clube');
  const cRat = [...clubesAll]
    .filter(x => x.rating != null)
    .sort((a, b) => (b.rating - a.rating) || (b.jogos - a.jogos));
  if (!cRat.length) {
    emptyBox(elRatClube, 'Sem dados de rating médio por clube.');
  } else {
    const vals = cRat.map(x => Number(x.rating));
    const minY = Math.max(5.0, Math.floor((Math.min(...vals) - 0.4) * 2) / 2);
    const maxY = Math.min(9.0, Math.ceil((Math.max(...vals) + 0.3) * 2) / 2);
    const rot = cRat.length > 5 ? 24 : 0;
    createChart(elRatClube, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = cRat[p[0].dataIndex];
          return `<strong>${r.clube}</strong><br/>
            Rating médio: <strong style="color:${P.blue}">${fmtNum(r.rating, 2)}</strong><br/>
            Jogos: ${fmtInt(r.jogos)} · Posse: ${r.posse_media != null ? `${fmtNum(r.posse_media, 1)}%` : '—'}<br/>
            xG/j: ${r.xg_medio != null ? fmtNum(r.xg_medio, 2) : '—'}`;
        },
      },
      grid: { left: 46, right: 18, top: 26, bottom: rot ? 66 : 40 },
      xAxis: {
        type: 'category',
        data: cRat.map(x => x.clube),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11, rotate: rot, interval: 0, width: 100, overflow: 'truncate' },
      },
      yAxis: {
        type: 'value', min: minY, max: maxY,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: v => Number(v).toFixed(1) },
      },
      series: [{
        name: 'Rating por Clube',
        type: 'bar', barMaxWidth: 38,
        data: vals,
        itemStyle: { color: barGradV(P.blue), borderRadius: [7, 7, 0, 0] },
        label: { show: cRat.length <= 14, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
      }],
    });
  }

  // =========================================================================
  // 3. APROVEITAMENTO (%) — POR TEMPORADA E POR CLUBE (MAIOR -> MENOR)
  // =========================================================================
  const elAprTemp = root.querySelector('#ch-tec-apr-temp');
  const tApr = temps.filter(x => x.aproveitamento_pct != null);
  if (!tApr.length) {
    emptyBox(elAprTemp, 'Sem dados de aproveitamento por temporada.');
  } else {
    createChart(elAprTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: p => {
          const r = tApr[p[0].dataIndex];
          return `<strong>Temporada ${r.temporada}</strong><br/>
            Aproveitamento: <strong style="color:${P.green}">${fmtNum(r.aproveitamento_pct, 1)}%</strong><br/>
            ${r.vitorias}V · ${r.empates}E · ${r.derrotas}D (${fmtInt(r.jogos)} jogos)`;
        },
      },
      grid: { left: 48, right: 20, top: 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: tApr.map(x => x.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value', min: 0, max: 100,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
      },
      series: [{
        name: 'Aproveitamento %',
        type: 'line', smooth: 0.35, symbol: 'circle', symbolSize: 8,
        data: tApr.map(x => Number(x.aproveitamento_pct)),
        itemStyle: { color: P.green, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.green },
        areaStyle: { color: areaGrad(P.green, 0.28, 0.02) },
        label: { show: tApr.length <= 12, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` },
        markLine: {
          silent: true, symbol: 'none',
          lineStyle: { type: 'dashed', color: P.yellow, opacity: 0.7 },
          label: { color: P.yellow, fontSize: 10.5, formatter: 'Média: {c}%' },
          data: [{ type: 'average' }],
        },
      }],
    });
  }

  const elAprClube = root.querySelector('#ch-tec-apr-clube');
  const cApr = [...clubesAll]
    .filter(x => x.aproveitamento_pct != null)
    .sort((a, b) => (b.aproveitamento_pct - a.aproveitamento_pct) || (b.jogos - a.jogos));
  if (!cApr.length) {
    emptyBox(elAprClube, 'Sem dados de aproveitamento por clube.');
  } else {
    const rot = cApr.length > 5 ? 24 : 0;
    createChart(elAprClube, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = cApr[p[0].dataIndex];
          return `<strong>${r.clube}</strong><br/>
            Aproveitamento: <strong style="color:${P.green}">${fmtNum(r.aproveitamento_pct, 1)}%</strong><br/>
            ${r.vitorias}V · ${r.empates}E · ${r.derrotas}D (${fmtInt(r.jogos)} jogos)`;
        },
      },
      grid: { left: 48, right: 18, top: 26, bottom: rot ? 66 : 40 },
      xAxis: {
        type: 'category',
        data: cApr.map(x => x.clube),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11, rotate: rot, interval: 0, width: 100, overflow: 'truncate' },
      },
      yAxis: {
        type: 'value', min: 0, max: 100,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
      },
      series: [{
        name: 'Aproveitamento por Clube',
        type: 'bar', barMaxWidth: 38,
        data: cApr.map(x => Number(x.aproveitamento_pct)),
        itemStyle: { color: barGradV(P.green), borderRadius: [7, 7, 0, 0] },
        label: { show: cApr.length <= 14, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` },
      }],
    });
  }

  // =========================================================================
  // 4. CLEAN SHEETS & CLEAN GOALS (EVOLUÇÃO POR TEMPORADA + DISTRIBUIÇÃO)
  // =========================================================================
  const elCsTemp = root.querySelector('#ch-tec-clean-temp');
  const tClean = temps.filter(x => x.clean_sheets_pct != null);
  if (!tClean.length) {
    emptyBox(elCsTemp, 'Sem dados de Clean Sheets / Clean Goals por temporada.');
  } else {
    createChart(elCsTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const r = tClean[params[0].dataIndex];
          return `<strong>Temporada ${r.temporada}</strong> (${fmtInt(r.jogos)} jogos)<br/>
            Clean Sheets (não sofreu gol): <strong style="color:${P.cyan}">${fmtInt(r.clean_sheets)} (${fmtNum(r.clean_sheets_pct, 1)}%)</strong><br/>
            Clean Goals (não marcou gol): <strong style="color:${P.red}">${fmtInt(r.clean_goals)} (${fmtNum(r.clean_goals_pct, 1)}%)</strong><br/>
            Marcou e não sofreu: ${fmtInt(r.ambos_clean)} · 0×0: ${fmtInt(r.zero_a_zero)}`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 20, top: 36, bottom: 38 },
      xAxis: {
        type: 'category',
        data: tClean.map(x => x.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value', min: 0, max: 100,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
      },
      series: [
        {
          name: 'Clean Sheets (% não sofreu)',
          type: 'line', smooth: 0.35, symbol: 'circle', symbolSize: 7,
          data: tClean.map(x => Number(x.clean_sheets_pct || 0)),
          itemStyle: { color: P.cyan }, lineStyle: { width: 3, color: P.cyan },
          areaStyle: { color: areaGrad(P.cyan, 0.22, 0.01) },
        },
        {
          name: 'Clean Goals (% não marcou)',
          type: 'line', smooth: 0.35, symbol: 'circle', symbolSize: 7,
          data: tClean.map(x => Number(x.clean_goals_pct || 0)),
          itemStyle: { color: P.red }, lineStyle: { width: 3, color: P.red },
          areaStyle: { color: areaGrad(P.red, 0.20, 0.01) },
        },
      ],
    });
  }

  const elCsDist = root.querySelector('#ch-tec-clean-dist');
  const distItems = [
    ['Clean Sheets (não sofreu)', Number(res.clean_sheets || 0), P.cyan],
    ['Clean Goals (não marcou)', Number(res.clean_goals || 0), P.red],
    ['Marcou e não sofreu', Number(res.ambos_clean || 0), P.green],
    ['Empates 0×0', Number(res.zero_a_zero || 0), P.yellow],
    ['Jogos marcando gol', Number(res.jogos_marcando || 0), P.blue],
  ];
  createChart(elCsDist, {
    tooltip: {
      ...baseTooltip(P, 'axis'),
      axisPointer: { type: 'shadow' },
      formatter: p => {
        const v = Number(p[0].value || 0);
        const pct = res.jogos ? (v * 100 / res.jogos) : 0;
        return `<strong>${p[0].name}</strong><br/>Jogos: <strong>${fmtInt(v)}</strong> (${fmtNum(pct, 1)}% do total)`;
      },
    },
    grid: { left: 48, right: 16, top: 24, bottom: 52 },
    xAxis: {
      type: 'category',
      data: distItems.map(x => x[0]),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 16, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar', barMaxWidth: 38,
      data: distItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [7, 7, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtInt(p.value) },
    }],
  });

  // =========================================================================
  // 5. ESTATÍSTICAS COLETIVAS DO BANCO (POSSE, XG, FINALIZAÇÕES, PASSES, DEFESA, FÍSICO)
  // =========================================================================

  // 5A. Gauge de Posse de Bola + Comparativo Gols/xG/xGOT/Bola Parada
  const elPosse = root.querySelector('#ch-tec-posse');
  if (m.posse_bola_pct == null) {
    emptyBox(elPosse, 'Sem dados de posse de bola registrados.');
  } else {
    createChart(elPosse, {
      series: [{
        type: 'gauge', min: 20, max: 80,
        progress: { show: true, width: 15, itemStyle: { color: P.orange } },
        axisLine: { lineStyle: { width: 15, color: [[1, P.grid]] } },
        axisTick: { show: false },
        splitLine: { length: 10, lineStyle: { width: 2, color: P.muted } },
        axisLabel: { distance: 20, color: P.muted, fontSize: 10.5, formatter: '{value}%' },
        pointer: { itemStyle: { color: P.orange } },
        title: { offsetCenter: [0, '68%'], color: P.muted, fontSize: 12 },
        detail: {
          valueAnimation: true, fontSize: 28, fontWeight: 900, color: P.text,
          offsetCenter: [0, '35%'], formatter: v => `${fmtNum(v, 1)}%`,
        },
        data: [{ value: Number(m.posse_bola_pct), name: `Média em ${fmtInt(m.jogos_com_coletivas || 0)} jogos` }],
      }],
    });
  }

  const elXg = root.querySelector('#ch-tec-xg');
  const xgItems = [
    ['Gols Pró / j', Number(res.gols_pro_jogo || 0), P.green],
    ['xG Pró / j', Number(m.xg || 0), P.orange],
    ['xGOT / j', Number(m.xgot || 0), P.yellow],
    ['xG Bola Rolando', Number(m.xg_bola_rolando || 0), P.blue],
    ['xG Bola Parada', Number(m.xg_bola_parada || 0), P.purple],
    ['xG sem Pên.', Number(m.xg_sem_penaltis || 0), P.cyan],
    ['xG Contra / j', Number(m.xg_contra || 0), P.red],
    ['Gols Sofridos / j', Number(res.gols_contra_jogo || 0), P.red],
  ];
  createChart(elXg, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 58 },
    xAxis: {
      type: 'category',
      data: xgItems.map(x => x[0]),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar', barMaxWidth: 32,
      data: xgItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
    }],
  });

  // 5B. Finalizações & Presença Ofensiva (Média / Jogo)
  const elFin = root.querySelector('#ch-tec-fin');
  const finItems = [
    ['Finalizações', Number(m.total_finalizacoes || 0), P.orange],
    ['No Gol', Number(m.finalizacoes_no_gol || 0), P.green],
    ['Para Fora', Number(m.finalizacoes_fora || 0), P.muted],
    ['Bloqueadas', Number(m.finalizacoes_bloqueadas || 0), P.purple],
    ['Dentro Área', Number(m.finalizacoes_dentro_area || 0), P.blue],
    ['Fora Área', Number(m.finalizacoes_fora_area || 0), P.cyan],
    ['G. Chances', Number(m.grandes_chances_criadas || 0), P.yellow],
    ['Escanteios', Number(m.escanteios || 0), P.blue],
    ['Toques Área', Number(m.toques_area_adversaria || 0), P.green],
    ['Entr. 3º Final', Number(m.entradas_terco_final || 0), P.orange],
  ];
  createChart(elFin, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 58 },
    xAxis: {
      type: 'category',
      data: finItems.map(x => x[0]),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar', barMaxWidth: 28,
      data: finItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 1) },
    }],
  });

  // 5C. Construção, Passes & Dribles (% Acerto por Categoria)
  const elPasses = root.querySelector('#ch-tec-passes');
  const passDefs = [
    ['Passes Totais', t.passes_certos, t.total_passes],
    ['Terço Final', t.passes_terco_final_certos, t.total_passes_terco_final],
    ['Bolas Longas', t.bolas_longas_certas, t.total_bolas_longas],
    ['Cruzamentos', t.cruzamentos_certos, t.total_cruzamentos],
    ['Dribles', t.dribles_certos, t.total_dribles],
    ['Duelos Terrestres', t.duelos_terrestres_ganhos, t.total_duelos_terrestres],
    ['Duelos Aéreos', t.duelos_aereos_ganhos, t.total_duelos_aereos],
  ].map(([lbl, ok, tot]) => {
    const c = Number(ok || 0);
    const total = Math.max(c, Number(tot || 0));
    const pct = total > 0 ? (c * 100 / total) : 0;
    return { lbl, c, total, pct };
  });
  createChart(elPasses, {
    tooltip: {
      ...baseTooltip(P, 'axis'),
      axisPointer: { type: 'shadow' },
      formatter: p => {
        const d = passDefs[p[0].dataIndex];
        return `<strong>${d.lbl}</strong><br/>Certos/Ganhos: <strong style="color:${P.green}">${fmtInt(d.c)}</strong> / ${fmtInt(d.total)}<br/>Eficiência: <strong style="color:${P.orange}">${fmtNum(d.pct, 1)}%</strong>`;
      },
    },
    grid: { left: 120, right: 54, top: 20, bottom: 24 },
    xAxis: {
      type: 'value', max: 100,
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
    },
    yAxis: {
      type: 'category', inverse: true,
      data: passDefs.map(d => d.lbl),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 },
    },
    series: [
      {
        name: 'Acerto %', type: 'bar', stack: 'p', barMaxWidth: 20,
        data: passDefs.map(d => Number(d.pct.toFixed(1))),
        itemStyle: { color: P.green, borderRadius: [4, 0, 0, 4] },
        label: { show: true, position: 'right', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` },
      },
      {
        name: 'Restante', type: 'bar', stack: 'p', barMaxWidth: 20,
        data: passDefs.map(d => d.total > 0 ? Number((100 - d.pct).toFixed(1)) : 0),
        itemStyle: { color: hexRgba(P.muted, 0.24), borderRadius: [0, 4, 4, 0] },
      },
    ],
  });

  // 5D. Defesa, Disciplina & Goleiro (Média / Jogo)
  const elDef = root.querySelector('#ch-tec-defesa');
  const defItems = [
    ['Desarmes', Number(m.desarmes || 0), P.orange],
    ['Des. Ganhos', Number(m.desarmes_ganhos || 0), P.green],
    ['Interceptações', Number(m.interceptacoes || 0), P.blue],
    ['Recuperações', Number(m.recuperacoes_bola || 0), P.cyan],
    ['Cortes', Number(m.cortes || 0), P.purple],
    ['Defesas GK', Number(m.defesas_goleiro || 0), P.green],
    ['Faltas Com.', Number(m.faltas_cometidas || 0), P.yellow],
    ['Cart. Amarelos', Number(m.cartoes_amarelos || 0), P.yellow],
    ['Cart. Verm.', Number(m.cartoes_vermelhos || 0), P.red],
  ];
  createChart(elDef, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 58 },
    xAxis: {
      type: 'category',
      data: defItems.map(x => x[0]),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar', barMaxWidth: 28,
      data: defItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 1) },
    }],
  });

  // 5E. Timeline Jogo a Jogo com Zoom (Rating × Gols)
  const elTimeline = root.querySelector('#ch-tec-timeline');
  if (!partidas.length) {
    emptyBox(elTimeline, 'Sem partidas registradas.');
  } else {
    const startZoom = partidas.length > 35 ? Math.round((1 - 35 / partidas.length) * 100) : 0;
    createChart(elTimeline, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const p = partidas[params[0].dataIndex];
          return `<strong>${fmtDate(p.data_partida)} · ${p.campeonato}</strong><br/>
            ${p.mandante} <strong>${p.gols_mandante ?? '—'} × ${p.gols_visitante ?? '—'}</strong> ${p.visitante} (${p.resultado})<br/>
            Rating: <strong style="color:${P.orange}">${p.rating != null ? fmtNum(p.rating, 2) : '—'}</strong> · Formação: <strong>${p.formacao || '—'}</strong><br/>
            Posse: ${p.posse_bola_pct != null ? `${fmtNum(p.posse_bola_pct, 1)}%` : '—'} · xG: ${p.xg != null ? fmtNum(p.xg, 2) : '—'}`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 46, right: 44, top: 34, bottom: 66 },
      dataZoom: [
        { type: 'inside', start: startZoom, end: 100 },
        { type: 'slider', start: startZoom, end: 100, height: 20, bottom: 8, borderColor: P.grid, fillerColor: hexRgba(P.orange, 0.2), textStyle: { color: P.muted } },
      ],
      xAxis: {
        type: 'category',
        data: partidas.map(p => `${fmtDate(p.data_partida)} ${p.adversario || ''}`),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10, formatter: v => v.slice(0, 10) },
      },
      yAxis: [
        {
          type: 'value', name: 'Rating', min: 5.5, max: 8.5,
          nameTextStyle: { color: P.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
          axisLabel: { color: P.muted, fontSize: 11 },
        },
        {
          type: 'value', name: 'Gols', min: 0,
          nameTextStyle: { color: P.muted, fontSize: 11 },
          splitLine: { show: false },
          axisLabel: { color: P.muted, fontSize: 11 },
        },
      ],
      series: [
        {
          name: 'Gols Pró', type: 'bar', yAxisIndex: 1, barMaxWidth: 12,
          data: partidas.map(p => p.gols_pro ?? 0),
          itemStyle: { color: hexRgba(P.green, 0.36), borderRadius: [4, 4, 0, 0] },
        },
        {
          name: 'Rating Equipe', type: 'line', yAxisIndex: 0, smooth: 0.3, connectNulls: true, symbolSize: 5,
          data: partidas.map(p => p.rating != null ? Number(p.rating) : null),
          itemStyle: { color: P.orange }, lineStyle: { width: 2.5, color: P.orange },
          areaStyle: { color: areaGrad(P.orange, 0.18, 0.01) },
        },
      ],
    });
  }
}
