/* Futebol em Dados — Motor de Gráficos Interativos e Animados (Apache ECharts 5) para o Perfil do Jogador
 * Cobre os 4 gráficos de linhas solicitados + 100% das estatísticas coletadas em estatisticas_jogadores e finalizacoes.
 */
import { fmtNum, fmtInt, fmtDate } from './ui.js';

let activeCharts = [];
let resizeBound = false;

export function disposeAllCharts() {
  for (const ch of activeCharts) {
    try { ch.dispose(); } catch {}
  }
  activeCharts = [];
}

function getThemePalette() {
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
    pink: '#f472b6',
  };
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

function areaGrad(hex, aTop = 0.34, aBot = 0.02) {
  if (typeof window.echarts === 'undefined') return hex;
  return new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: hexToRgba(hex, aTop) },
    { offset: 1, color: hexToRgba(hex, aBot) },
  ]);
}

function hexToRgba(hex, alpha) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map(c => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`;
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

/* ============================================================================
 * 1. OS 4 GRÁFICOS DE LINHAS OBRIGATÓRIOS (2×2)
 * ============================================================================ */

export function renderCoreLineCharts(root, data) {
  const P = getThemePalette();
  const serieTemp = data.graficos_linha?.por_temporada || [];
  const serieClube = data.graficos_linha?.por_clube || [];
  const res = data.resumo_filtrado || {};
  const ehGk = Boolean(res.eh_goleiro);

  // 1. Rating médio por temporada (Linha)
  const elRat = root.querySelector('#ch-rating-temp');
  const tempComRat = serieTemp.filter(t => t.rating != null);
  if (!tempComRat.length) {
    emptyBox(elRat, 'Sem dados de rating por temporada para este filtro.');
  } else {
    const vals = tempComRat.map(t => Number(t.rating));
    const minY = Math.max(4.5, Math.floor((Math.min(...vals) - 0.35) * 2) / 2);
    const maxY = Math.min(10, Math.ceil((Math.max(...vals) + 0.35) * 2) / 2);
    createChart(elRat, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const idx = params[0].dataIndex;
          const row = tempComRat[idx];
          return `<strong>Temporada ${row.temporada}</strong><br/>
            Rating médio: <strong style="color:${P.orange}">${fmtNum(row.rating, 2)}</strong><br/>
            Jogos: ${fmtInt(row.jogos)} (${fmtInt(row.minutos)}' min)`;
        },
      },
      grid: { left: 46, right: 20, top: 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: tempComRat.map(t => t.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        min: minY,
        max: maxY,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: v => Number(v).toFixed(1) },
      },
      series: [{
        name: 'Rating Médio',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 8,
        data: vals,
        itemStyle: { color: P.orange, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.orange },
        areaStyle: { color: areaGrad(P.orange, 0.30, 0.02) },
        label: { show: tempComRat.length <= 10, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 2) },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dashed', color: P.blue, opacity: 0.7 },
          label: { color: P.blue, fontSize: 10.5, formatter: 'Média: {c}' },
          data: [{ type: 'average', name: 'Média' }],
        },
      }],
    });
  }

  // 2. Total de jogos do jogador por cada clube (Linha)
  const elClube = root.querySelector('#ch-jogos-clube');
  if (!serieClube.length) {
    emptyBox(elClube, 'Sem jogos registrados por clube para este filtro.');
  } else {
    const rot = serieClube.length > 5 ? 24 : 0;
    createChart(elClube, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const row = serieClube[params[0].dataIndex];
          const extraGol = ehGk
            ? `Gols sofridos: <strong>${fmtInt(row.gols_sofridos)}</strong>${row.gols > 0 ? ` · Gols marcados: <strong>${fmtInt(row.gols)}</strong>` : ''}`
            : `Gols: <strong>${fmtInt(row.gols)}</strong> · Assist.: <strong>${fmtInt(row.assistencias)}</strong>`;
          return `<strong>${row.clube}${row.eh_selecao ? ' (Seleção)' : ''}</strong><br/>
            Jogos: <strong style="color:${P.blue}">${fmtInt(row.jogos)}</strong> (${fmtInt(row.minutos)}')<br/>
            ${extraGol}<br/>
            Rating médio: ${row.rating != null ? fmtNum(row.rating, 2) : '—'}`;
        },
      },
      grid: { left: 48, right: 20, top: 26, bottom: rot ? 64 : 42 },
      xAxis: {
        type: 'category',
        data: serieClube.map(c => c.clube || 'Clube'),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11, rotate: rot, interval: 0, width: 100, overflow: 'truncate' },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [{
        name: 'Jogos por Clube',
        type: 'line',
        smooth: 0.3,
        symbol: 'circle',
        symbolSize: 9,
        data: serieClube.map(c => Number(c.jogos || 0)),
        itemStyle: { color: P.blue, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.blue },
        areaStyle: { color: areaGrad(P.blue, 0.28, 0.02) },
        label: { show: serieClube.length <= 12, position: 'top', color: P.text, fontSize: 11, fontWeight: 700 },
      }],
    });
  }

  // 3. Total de jogos por temporada (Linha)
  const elJogTemp = root.querySelector('#ch-jogos-temp');
  if (!serieTemp.length) {
    emptyBox(elJogTemp, 'Sem jogos registrados por temporada para este filtro.');
  } else {
    createChart(elJogTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const row = serieTemp[params[0].dataIndex];
          return `<strong>Temporada ${row.temporada}</strong><br/>
            Jogos totais: <strong style="color:${P.green}">${fmtInt(row.jogos)}</strong><br/>
            Titular: ${fmtInt(row.titular)} · Reserva: ${fmtInt(Math.max(0, (row.jogos || 0) - (row.titular || 0)))}<br/>
            Minutos: ${fmtInt(row.minutos)}'`;
        },
      },
      grid: { left: 46, right: 20, top: 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: serieTemp.map(t => t.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [{
        name: 'Jogos',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 8,
        data: serieTemp.map(t => Number(t.jogos || 0)),
        itemStyle: { color: P.green, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.green },
        areaStyle: { color: areaGrad(P.green, 0.28, 0.02) },
        label: { show: serieTemp.length <= 10, position: 'top', color: P.text, fontSize: 11, fontWeight: 700 },
      }],
    });
  }

  // 4. Total de gols por temporada (regra especial para goleiro: gols sofridos; se marcou gol, duas linhas!)
  const elGolsTemp = root.querySelector('#ch-gols-temp');
  if (!serieTemp.length) {
    emptyBox(elGolsTemp, 'Sem dados de gols por temporada para este filtro.');
  } else {
    const temGolMarcado = serieTemp.some(t => Number(t.gols || 0) > 0);
    const series = [];
    if (ehGk) {
      series.push({
        name: 'Gols Sofridos',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 8,
        data: serieTemp.map(t => Number(t.gols_sofridos || 0)),
        itemStyle: { color: P.red, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.red },
        areaStyle: { color: areaGrad(P.red, 0.24, 0.02) },
        label: { show: serieTemp.length <= 10, position: 'top', color: P.red, fontSize: 11, fontWeight: 700 },
      });
      if (temGolMarcado) {
        series.push({
          name: 'Gols Marcados',
          type: 'line',
          smooth: 0.35,
          symbol: 'diamond',
          symbolSize: 9,
          data: serieTemp.map(t => Number(t.gols || 0)),
          itemStyle: { color: P.green, borderColor: P.surface, borderWidth: 2 },
          lineStyle: { width: 3, color: P.green },
          areaStyle: { color: areaGrad(P.green, 0.18, 0.01) },
          label: { show: serieTemp.length <= 10, position: 'top', color: P.green, fontSize: 11, fontWeight: 700 },
        });
      }
    } else {
      series.push({
        name: 'Gols Marcados',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 8,
        data: serieTemp.map(t => Number(t.gols || 0)),
        itemStyle: { color: P.yellow, borderColor: P.surface, borderWidth: 2 },
        lineStyle: { width: 3, color: P.yellow },
        areaStyle: { color: areaGrad(P.yellow, 0.30, 0.02) },
        label: { show: serieTemp.length <= 10, position: 'top', color: P.text, fontSize: 11, fontWeight: 700 },
      });
    }

    createChart(elGolsTemp, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const row = serieTemp[params[0].dataIndex];
          const lines = params.map(p => `${p.marker} ${p.seriesName}: <strong>${fmtInt(p.value)}</strong>`);
          if (!ehGk && row.xg != null) lines.push(`xG acumulado: <strong>${fmtNum(row.xg, 2)}</strong>`);
          if (ehGk && row.defesas_goleiro != null) lines.push(`Defesas: <strong>${fmtInt(row.defesas_goleiro)}</strong>`);
          return `<strong>Temporada ${row.temporada}</strong> (${fmtInt(row.jogos)} jogos)<br/>${lines.join('<br/>')}`;
        },
      },
      legend: series.length > 1 ? { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } } : undefined,
      grid: { left: 46, right: 20, top: series.length > 1 ? 34 : 26, bottom: 38 },
      xAxis: {
        type: 'category',
        data: serieTemp.map(t => t.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series,
    });
  }
}

/* ============================================================================
 * 2. PAINEL INTERATIVO COM TODAS AS ESTATÍSTICAS DO BANCO DE DADOS
 * ============================================================================ */

export function renderFullAnalyticsCharts(root, data) {
  const P = getThemePalette();
  const s = data.estatisticas_completas || {};
  const serieTemp = data.graficos_linha?.por_temporada || [];
  const partidasDesc = data.partidas || [];
  const partidas = [...partidasDesc].reverse(); // cronológico para timeline
  const finRes = data.finalizacoes_resumo || {};
  const ehGk = Boolean(data.resumo_filtrado?.eh_goleiro);

  // A. Timeline Jogo a Jogo com Zoom Interativo (Rating × Minutos × Gols/Assistências)
  const elTimeline = root.querySelector('#ch-timeline-jogos');
  if (!partidas.length) {
    emptyBox(elTimeline, 'Sem partidas registradas para o filtro selecionado.');
  } else {
    const labels = partidas.map(p => `${fmtDate(p.data_partida)} · ${p.adversario || ''}`);
    const ratings = partidas.map(p => p.rating != null ? Number(p.rating) : null);
    const minutos = partidas.map(p => Number(p.minutos_jogados || 0));
    const startZoom = partidas.length > 30 ? Math.round((1 - 30 / partidas.length) * 100) : 0;

    createChart(elTimeline, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        formatter: params => {
          const p = partidas[params[0].dataIndex];
          const placar = `${p.mandante} ${p.gols_mandante ?? '—'}×${p.gols_visitante ?? '—'} ${p.visitante}`;
          return `<strong>${fmtDate(p.data_partida)} · ${p.campeonato}</strong><br/>
            ${placar}<br/>
            Rating: <strong style="color:${P.orange}">${p.rating != null ? fmtNum(p.rating, 2) : '—'}</strong> · Min: <strong>${p.minutos_jogados}'</strong><br/>
            ${ehGk
              ? `Defesas: <strong>${p.defesas_goleiro}</strong> · Gols sofridos: <strong>${p.gols_sofridos}</strong>`
              : `Gols: <strong>${p.gols}</strong> · Assist.: <strong>${p.assistencias}</strong> · xG: ${fmtNum(p.xg, 2)}`}`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 50, top: 36, bottom: 68 },
      dataZoom: [
        { type: 'inside', start: startZoom, end: 100 },
        { type: 'slider', start: startZoom, end: 100, height: 20, bottom: 8, borderColor: P.grid, fillerColor: hexToRgba(P.orange, 0.2), textStyle: { color: P.muted } },
      ],
      xAxis: {
        type: 'category',
        data: labels,
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10, formatter: v => v.slice(0, 10) },
      },
      yAxis: [
        {
          type: 'value',
          name: 'Rating',
          min: 4.5,
          max: 10,
          nameTextStyle: { color: P.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
          axisLabel: { color: P.muted, fontSize: 11 },
        },
        {
          type: 'value',
          name: 'Min',
          min: 0,
          max: 120,
          nameTextStyle: { color: P.muted, fontSize: 11 },
          splitLine: { show: false },
          axisLabel: { color: P.muted, fontSize: 11 },
        },
      ],
      series: [
        {
          name: 'Minutos',
          type: 'bar',
          yAxisIndex: 1,
          barMaxWidth: 14,
          data: minutos,
          itemStyle: { color: hexToRgba(P.blue, 0.30), borderRadius: [4, 4, 0, 0] },
        },
        {
          name: 'Rating',
          type: 'line',
          yAxisIndex: 0,
          smooth: 0.3,
          connectNulls: true,
          symbolSize: 6,
          data: ratings,
          itemStyle: { color: P.orange },
          lineStyle: { width: 2.6, color: P.orange },
          areaStyle: { color: areaGrad(P.orange, 0.20, 0.01) },
        },
      ],
    });
  }

  // B. Explorador Multi-Métrica por Temporada (com botões interativos)
  const elMulti = root.querySelector('#ch-multi-temp');
  let multiChart = null;
  const multiPresets = {
    ofensivo: {
      series: [
        { name: 'Gols', field: 'gols', color: P.green, type: 'bar' },
        { name: 'xG', field: 'xg', color: P.orange, type: 'line' },
        { name: 'Assistências', field: 'assistencias', color: P.blue, type: 'bar' },
        { name: 'xA', field: 'xa', color: P.purple, type: 'line' },
      ],
    },
    construcao: {
      series: [
        { name: 'Passes Certos', field: 'passes_certos', color: P.blue, type: 'bar' },
        { name: 'Passes Decisivos', field: 'passes_decisivos', color: P.orange, type: 'line', yAxisIndex: 1 },
      ],
      dual: ['Passes', 'Decisivos'],
    },
    progressao: {
      series: [
        { name: 'Dribles Certos', field: 'dribles_certos', color: P.purple, type: 'bar' },
        { name: 'Conduções Progressivas', field: 'conducoes_progressivas', color: P.cyan, type: 'line' },
      ],
    },
    defesa: {
      series: [
        { name: 'Desarmes', field: 'desarmes', color: P.orange, type: 'bar' },
        { name: 'Interceptações', field: 'interceptacoes', color: P.blue, type: 'bar' },
        { name: 'Recuperações', field: 'recuperacoes_bola', color: P.green, type: 'line' },
      ],
    },
    fisico: {
      series: [
        { name: 'Distância (km)', field: 'distancia_km', color: P.cyan, type: 'bar' },
        { name: 'Sprints', field: 'sprints', color: P.orange, type: 'line', yAxisIndex: 1 },
      ],
      dual: ['Distância (km)', 'Sprints'],
    },
    goleiro: {
      series: [
        { name: 'Defesas', field: 'defesas_goleiro', color: P.green, type: 'bar' },
        { name: 'Gols Sofridos', field: 'gols_sofridos', color: P.red, type: 'bar' },
        { name: 'Gols Evitados', field: 'gols_evitados', color: P.blue, type: 'line', yAxisIndex: 1 },
      ],
      dual: ['Defesas / GS', 'Gols Evitados'],
    },
  };

  function drawMulti(presetKey) {
    if (!serieTemp.length) {
      emptyBox(elMulti, 'Sem histórico por temporada disponível.');
      return;
    }
    const cfg = multiPresets[presetKey] || multiPresets.ofensivo;
    const yAxis = cfg.dual
      ? [
          { type: 'value', name: cfg.dual[0], nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
          { type: 'value', name: cfg.dual[1], nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 11 } },
        ]
      : [{ type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } }];

    const opt = {
      tooltip: baseTooltip(P, 'axis'),
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: cfg.dual ? 52 : 20, top: 36, bottom: 36 },
      xAxis: {
        type: 'category',
        data: serieTemp.map(t => t.temporada),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      yAxis,
      series: cfg.series.map(sr => ({
        name: sr.name,
        type: sr.type,
        yAxisIndex: sr.yAxisIndex || 0,
        smooth: sr.type === 'line' ? 0.35 : undefined,
        barMaxWidth: 24,
        symbolSize: 7,
        data: serieTemp.map(t => Number(t[sr.field] ?? 0)),
        itemStyle: { color: sr.color, borderRadius: sr.type === 'bar' ? [5, 5, 0, 0] : undefined },
        lineStyle: sr.type === 'line' ? { width: 3, color: sr.color } : undefined,
      })),
    };
    if (multiChart) {
      multiChart.setOption(opt, true);
    } else {
      multiChart = createChart(elMulti, opt);
    }
  }
  drawMulti(ehGk ? 'goleiro' : 'ofensivo');
  root.querySelectorAll('[data-multi-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-multi-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawMulti(btn.dataset.multiTab);
    });
  });

  // C. Ofensivo & Produção Esperada (Gols, xG, xGOT, Assist., xA, Grandes Chances, Pênaltis)
  const elOf = root.querySelector('#ch-ofensivo');
  const ofCats = ['Gols', 'xG', 'xGOT', 'Assist.', 'xA', 'G. Chances Criadas', 'G. Chances Perdidas', 'Gols Pên.', 'Pên. Perd.'];
  const ofVals = [
    Number(s.gols || 0), Number(s.xg || 0), Number(s.xgot || 0),
    Number(s.assistencias || 0), Number(s.xa || 0),
    Number(s.grandes_chances_criadas || 0), Number(s.grandes_chances_perdidas || 0),
    Number(s.gols_penalti || 0), Number(s.penaltis_perdidos || 0),
  ];
  const ofColors = [P.green, P.orange, P.yellow, P.blue, P.purple, P.cyan, P.red, P.green, P.red];
  createChart(elOf, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 56 },
    xAxis: {
      type: 'category',
      data: ofCats,
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar',
      barMaxWidth: 32,
      data: ofVals.map((v, i) => ({
        value: v,
        itemStyle: { color: ofColors[i], borderRadius: [6, 6, 0, 0] },
      })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => Number.isInteger(p.value) ? fmtInt(p.value) : fmtNum(p.value, 2) },
    }],
  });

  // D. Distribuição de Finalizações (Alternável: Desfecho | Parte do Corpo | Situação | Região no Gol)
  const elFinBreak = root.querySelector('#ch-fin-breakdown');
  let finChart = null;
  const finPalette = [P.green, P.blue, P.orange, P.purple, P.yellow, P.red, P.cyan, P.pink];

  function drawFinBreak(modo) {
    let items = [];
    if (modo === 'desfecho') {
      const fromTable = finRes.por_desfecho || [];
      if (fromTable.length) {
        items = fromTable.map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
      } else {
        items = [
          { name: 'No Gol', value: Number(s.finalizacoes_no_gol || 0) },
          { name: 'Para Fora', value: Number(s.finalizacoes_fora || 0) },
          { name: 'Bloqueadas', value: Number(s.finalizacoes_bloqueadas || 0) },
          { name: 'Na Trave', value: Number(s.bolas_na_trave || 0) },
        ].filter(x => x.value > 0);
      }
    } else if (modo === 'corpo') {
      items = (finRes.por_parte_corpo || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    } else if (modo === 'situacao') {
      items = (finRes.por_situacao || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    } else {
      items = (finRes.por_regiao_gol || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    }

    if (!items.length) {
      if (finChart) { finChart.dispose(); finChart = null; }
      emptyBox(elFinBreak, 'Sem registros de finalizações nessa categoria para o filtro atual.');
      return;
    }
    const opt = {
      color: finPalette,
      tooltip: {
        ...baseTooltip(P, 'item'),
        formatter: p => {
          const d = p.data;
          let extra = '';
          if (d.gols !== undefined) extra += `<br/>Gols: <strong>${d.gols}</strong> · xG: <strong>${fmtNum(d.xg, 2)}</strong>`;
          return `<strong>${d.name}</strong><br/>Total: <strong>${fmtInt(d.value)}</strong> (${p.percent}%)${extra}`;
        },
      },
      legend: { type: 'scroll', bottom: 0, textStyle: { color: P.muted, fontSize: 11 }, pageIconColor: P.orange, pageTextStyle: { color: P.muted } },
      series: [{
        type: 'pie',
        radius: ['40%', '66%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderRadius: 7, borderColor: P.surface, borderWidth: 2 },
        label: { color: P.text, fontSize: 10.5, formatter: p => p.percent >= 3 ? `${p.name}: ${p.percent}%` : '' },
        labelLine: { length: 10, length2: 8 },
        data: items,
      }],
    };
    if (finChart && !finChart.isDisposed()) {
      finChart.setOption(opt, true);
    } else {
      elFinBreak.innerHTML = '';
      elFinBreak.style.height = '310px';
      finChart = createChart(elFinBreak, opt);
    }
  }
  drawFinBreak('desfecho');
  root.querySelectorAll('[data-fin-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-fin-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawFinBreak(btn.dataset.finTab);
    });
  });

  // D2. Probabilidades por Jogo / Evento com Intervalo de Confiança de 95% (Forest Plot ECharts)
  const elProb = root.querySelector('#ch-prob-ic95');
  const probData = data.probabilidades_jogo || {};
  const probItens = probData.itens || [];
  if (elProb) {
    if (!probItens.length) {
      emptyBox(elProb, 'Amostra insuficiente para calcular probabilidades com intervalo de confiança de 95%.');
    } else {
      const cats = probItens.map(x => x.label);
      const customData = probItens.map((x, idx) => [idx, x.prob_pct, x.ic_inf_pct, x.ic_sup_pct, x.cor || P.orange]);
      const hDin = Math.max(330, probItens.length * 40 + 54);
      elProb.style.height = `${hDin}px`;
      createChart(elProb, {
        tooltip: {
          ...baseTooltip(P, 'axis'),
          axisPointer: { type: 'shadow' },
          formatter: params => {
            const idx = params[0].dataIndex;
            const item = probItens[idx];
            return `<strong>${item.label}</strong><br/>
              <span style="opacity:.8">${item.desc}</span><br/>
              Probabilidade estimada: <strong style="color:${item.cor || P.orange}">${fmtNum(item.prob_pct, 1)}%</strong><br/>
              IC 95% (Wilson): <strong>${fmtNum(item.ic_inf_pct, 1)}% — ${fmtNum(item.ic_sup_pct, 1)}%</strong><br/>
              Amostra: <strong>${fmtInt(item.sucessos)} / ${fmtInt(item.tentativas)}</strong> (${item.unidade})`;
          },
        },
        grid: { left: 185, right: 112, top: 18, bottom: 32 },
        xAxis: {
          type: 'value',
          min: 0,
          max: 100,
          splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
          axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' },
        },
        yAxis: {
          type: 'category',
          inverse: true,
          data: cats,
          axisLine: { lineStyle: { color: P.grid } },
          axisLabel: { color: P.text, fontSize: 11, fontWeight: 650, width: 175, overflow: 'truncate' },
        },
        series: [
          {
            name: 'Intervalo de Confiança 95%',
            type: 'custom',
            renderItem: (params, api) => {
              const yIdx = api.value(0);
              const val = api.value(1);
              const lo = api.value(2);
              const hi = api.value(3);
              const cor = probItens[yIdx]?.cor || P.orange;
              const pVal = api.coord([val, yIdx]);
              const pLo = api.coord([lo, yIdx]);
              const pHi = api.coord([hi, yIdx]);
              const pZero = api.coord([0, yIdx]);
              const pMax = api.coord([100, yIdx]);
              const cap = 6;
              return {
                type: 'group',
                children: [
                  // Trilha sutil 0..100%
                  {
                    type: 'rect',
                    shape: { x: pZero[0], y: pVal[1] - 4, width: Math.max(0, pMax[0] - pZero[0]), height: 8, r: 4 },
                    style: { fill: hexToRgba(P.muted, 0.12) },
                  },
                  // Faixa destacada do IC 95%
                  {
                    type: 'rect',
                    shape: { x: pLo[0], y: pVal[1] - 4, width: Math.max(2, pHi[0] - pLo[0]), height: 8, r: 4 },
                    style: { fill: hexToRgba(cor, 0.34) },
                  },
                  // Linha central do IC 95%
                  {
                    type: 'line',
                    shape: { x1: pLo[0], y1: pVal[1], x2: pHi[0], y2: pVal[1] },
                    style: { stroke: cor, lineWidth: 2.2 },
                  },
                  // Limite inferior e superior (whisker caps)
                  {
                    type: 'line',
                    shape: { x1: pLo[0], y1: pVal[1] - cap, x2: pLo[0], y2: pVal[1] + cap },
                    style: { stroke: cor, lineWidth: 2 },
                  },
                  {
                    type: 'line',
                    shape: { x1: pHi[0], y1: pVal[1] - cap, x2: pHi[0], y2: pVal[1] + cap },
                    style: { stroke: cor, lineWidth: 2 },
                  },
                  // Ponto central (probabilidade estimada)
                  {
                    type: 'circle',
                    shape: { cx: pVal[0], cy: pVal[1], r: 5.5 },
                    style: { fill: cor, stroke: P.surface, lineWidth: 2 },
                  },
                  // Texto à direita: valor + [IC]
                  {
                    type: 'text',
                    style: {
                      x: pMax[0] + 8,
                      y: pVal[1],
                      text: `${fmtNum(val, 1)}%  [${fmtNum(lo, 0)}–${fmtNum(hi, 0)}%]`,
                      fill: P.text,
                      fontSize: 10.5,
                      fontWeight: 700,
                      textVerticalAlign: 'middle',
                    },
                  },
                ],
              };
            },
            encode: { x: [1, 2, 3], y: 0 },
            data: customData,
          },
        ],
      });
    }
  }

  // E. Construção & Passes (Todas as 7 categorias de passes — Certos vs Incompletos + % Acerto)
  const elPasses = root.querySelector('#ch-passes');
  const passDefs = [
    ['Passes Totais', s.passes_certos, s.total_passes],
    ['Próprio Campo', s.passes_proprio_campo_certos, s.total_passes_proprio_campo],
    ['Campo Adversário', s.passes_campo_adversario_certos, s.total_passes_campo_adversario],
    ['Terço Final', s.passes_terco_final_certos, s.total_passes_terco_final],
    ['Bolas Longas', s.bolas_longas_certas, s.total_bolas_longas],
    ['Cruzamentos', s.cruzamentos_certos, s.total_cruzamentos],
    ['Lançamentos', s.lancamentos_certos, s.total_lancamentos],
  ].map(([lbl, ok, tot]) => {
    const c = Number(ok || 0);
    const t = Math.max(c, Number(tot || 0));
    const err = Math.max(0, t - c);
    const pct = t > 0 ? (c / t) * 100 : 0;
    return { lbl, c, err, t, pct };
  });

  createChart(elPasses, {
    tooltip: {
      ...baseTooltip(P, 'axis'),
      axisPointer: { type: 'shadow' },
      formatter: params => {
        const d = passDefs[params[0].dataIndex];
        return `<strong>${d.lbl}</strong><br/>
          Certos: <strong style="color:${P.green}">${fmtInt(d.c)}</strong> / ${fmtInt(d.t)}<br/>
          Aproveitamento: <strong style="color:${P.orange}">${fmtNum(d.pct, 1)}%</strong>`;
      },
    },
    legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
    grid: { left: 122, right: 54, top: 34, bottom: 24 },
    xAxis: {
      type: 'value',
      max: 100,
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: passDefs.map(d => d.lbl),
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 },
    },
    series: [
      {
        name: 'Certos (%)',
        type: 'bar',
        stack: 'p',
        barMaxWidth: 20,
        data: passDefs.map(d => Number(d.pct.toFixed(1))),
        itemStyle: { color: P.green, borderRadius: [4, 0, 0, 4] },
        label: { show: true, position: 'right', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` },
      },
      {
        name: 'Incompletos (%)',
        type: 'bar',
        stack: 'p',
        barMaxWidth: 20,
        data: passDefs.map(d => d.t > 0 ? Number((100 - d.pct).toFixed(1)) : 0),
        itemStyle: { color: hexToRgba(P.muted, 0.24), borderRadius: [0, 4, 4, 0] },
      },
    ],
  });

  // F. Dribles, Condução & Progressão
  const elProg = root.querySelector('#ch-progressao');
  const progCats = ['Dribles Tent.', 'Dribles Certos', 'Conduções Bola', 'Cond. Prog.', 'Dist. Cond. (×10m)', 'Dist. Prog. (×10m)', 'Prog. Total (×10m)'];
  const progVals = [
    Number(s.dribles_tentados || 0),
    Number(s.dribles_certos || 0),
    Number(s.conducoes_bola || 0),
    Number(s.conducoes_progressivas || 0),
    Number(((s.distancia_conducoes_m || 0) / 10).toFixed(1)),
    Number(((s.distancia_conducoes_progressivas_m || 0) / 10).toFixed(1)),
    Number(((s.progressao_total_m || 0) / 10).toFixed(1)),
  ];
  const progColors = [P.muted, P.purple, P.blue, P.cyan, P.blue, P.green, P.orange];
  createChart(elProg, {
    tooltip: {
      ...baseTooltip(P, 'axis'),
      axisPointer: { type: 'shadow' },
      formatter: params => {
        const idx = params[0].dataIndex;
        const raw = [
          `${fmtInt(s.dribles_tentados || 0)} tentativas`,
          `${fmtInt(s.dribles_certos || 0)} certos (${s.dribles_tentados ? fmtNum((s.dribles_certos / s.dribles_tentados) * 100, 1) : '0,0'}%)`,
          `${fmtInt(s.conducoes_bola || 0)} conduções`,
          `${fmtInt(s.conducoes_progressivas || 0)} conduções progressivas`,
          `${fmtNum(s.distancia_conducoes_m || 0, 1)} metros`,
          `${fmtNum(s.distancia_conducoes_progressivas_m || 0, 1)} metros`,
          `${fmtNum(s.progressao_total_m || 0, 1)} metros`,
        ][idx];
        return `<strong>${progCats[idx]}</strong><br/>${raw}`;
      },
    },
    grid: { left: 48, right: 16, top: 24, bottom: 58 },
    xAxis: {
      type: 'category',
      data: progCats,
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [{
      type: 'bar',
      barMaxWidth: 32,
      data: progVals.map((v, i) => ({ value: v, itemStyle: { color: progColors[i], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtInt(p.value) },
    }],
  });

  // G. Duelos & Ações Defensivas
  const elDef = root.querySelector('#ch-defesa');
  const defItems = [
    ['Desarmes Totais', Number(s.total_desarmes || 0), P.orange],
    ['Desarmes Ganhos', Number(s.desarmes_ganhos || 0), P.green],
    ['Interceptações', Number(s.interceptacoes || 0), P.blue],
    ['Recuperações', Number(s.recuperacoes_bola || 0), P.cyan],
    ['Cortes', Number(s.cortes || 0), P.purple],
    ['Bloqueios', Number(s.bloqueios_defensivos || 0), P.yellow],
    ['Dribles Sofridos', Number(s.dribles_sofridos || 0), P.red],
    ['Último Homem', Number(s.desarme_ultimo_homem || 0), P.green],
    ['Cortes na Linha', Number(s.cortes_em_cima_linha || 0), P.cyan],
  ];
  createChart(elDef, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 48, right: 16, top: 24, bottom: 58 },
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
      type: 'bar',
      barMaxWidth: 30,
      data: defItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700 },
    }],
  });

  // H. Duelos (Terrestres & Aéreos) + Controle / Disciplina
  const elDuelos = root.querySelector('#ch-duelos-disc');
  const duCats = ['Duelos Terrestres', 'Duelos Aéreos', 'Faltas (Sofr. × Com.)', 'Pênaltis (Sofr. × Com.)'];
  const duPos = [Number(s.duelos_terrestres_ganhos || 0), Number(s.duelos_aereos_ganhos || 0), Number(s.faltas_sofridas || 0), Number(s.penaltis_sofridos || 0)];
  const duNeg = [Number(s.duelos_terrestres_perdidos || 0), Number(s.duelos_aereos_perdidos || 0), Number(s.faltas_cometidas || 0), Number(s.penaltis_cometidos || 0)];
  createChart(elDuelos, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
    grid: { left: 48, right: 16, top: 36, bottom: 44 },
    xAxis: {
      type: 'category',
      data: duCats,
      axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { color: P.muted, fontSize: 11, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
      axisLabel: { color: P.muted, fontSize: 11 },
    },
    series: [
      { name: 'Ganhos / Sofridas', type: 'bar', barMaxWidth: 28, data: duPos, itemStyle: { color: P.green, borderRadius: [5, 5, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 11 } },
      { name: 'Perdidos / Cometidas', type: 'bar', barMaxWidth: 28, data: duNeg, itemStyle: { color: P.red, borderRadius: [5, 5, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 11 } },
    ],
  });

  // I. Físico & Zonas de Velocidade (Gauge Velocidade Máxima + Barras Zonas de Distância)
  const elFisZonas = root.querySelector('#ch-fisico-zonas');
  const elFisVel = root.querySelector('#ch-fisico-vel');
  const temFisico = Number(s.jogos_com_fisico || 0) > 0 || Number(s.distancia_percorrida_km || 0) > 0 || s.velocidade_maxima_kmh != null;
  if (!temFisico) {
    emptyBox(elFisZonas, 'Sem dados de tracking físico coletados para este jogador/filtro.');
    emptyBox(elFisVel, 'Sem medições de velocidade registradas.');
  } else {
    const zonas = [
      { name: 'Caminhando', value: Number(s.distancia_caminhando_km || 0), color: P.muted },
      { name: 'Trotando', value: Number(s.distancia_trotando_km || 0), color: P.blue },
      { name: 'Correndo', value: Number(s.distancia_correndo_km || 0), color: P.green },
      { name: 'Alta Velocidade', value: Number(s.distancia_alta_velocidade_km || 0), color: P.yellow },
      { name: 'Sprint', value: Number(s.distancia_sprint_km || 0), color: P.orange },
    ];
    const hasZonas = zonas.some(z => z.value > 0);
    if (!hasZonas) {
      emptyBox(elFisZonas, `Distância total: ${fmtNum(s.distancia_percorrida_km, 2)} km (média ${fmtNum(s.distancia_media_km, 2)} km/j) · Sprints: ${fmtInt(s.sprints || 0)} (sem quebra por zonas).`);
    } else {
      createChart(elFisZonas, {
        tooltip: {
          ...baseTooltip(P, 'axis'),
          axisPointer: { type: 'shadow' },
          formatter: p => `<strong>${p[0].name}</strong><br/>Distância acumulada: <strong>${fmtNum(p[0].value, 2)} km</strong>`,
        },
        grid: { left: 108, right: 48, top: 18, bottom: 26 },
        xAxis: {
          type: 'value',
          splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
          axisLabel: { color: P.muted, fontSize: 11, formatter: '{value} km' },
        },
        yAxis: {
          type: 'category',
          data: zonas.map(z => z.name),
          axisLine: { lineStyle: { color: P.grid } },
          axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 },
        },
        series: [{
          type: 'bar',
          barMaxWidth: 24,
          data: zonas.map(z => ({ value: z.value, itemStyle: { color: z.color, borderRadius: [0, 6, 6, 0] } })),
          label: { show: true, position: 'right', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)} km` },
        }],
      });
    }

    const vmax = Number(s.velocidade_maxima_kmh || 0);
    if (vmax > 0) {
      createChart(elFisVel, {
        series: [{
          type: 'gauge',
          min: 18,
          max: 40,
          progress: { show: true, width: 14, itemStyle: { color: P.orange } },
          axisLine: { lineStyle: { width: 14, color: [[1, P.grid]] } },
          axisTick: { show: false },
          splitLine: { length: 10, lineStyle: { width: 2, color: P.muted } },
          axisLabel: { distance: 20, color: P.muted, fontSize: 10.5 },
          pointer: { itemStyle: { color: P.orange } },
          title: { offsetCenter: [0, '68%'], color: P.muted, fontSize: 12 },
          detail: {
            valueAnimation: true,
            fontSize: 26,
            fontWeight: 900,
            color: P.text,
            offsetCenter: [0, '36%'],
            formatter: v => `${fmtNum(v, 1)} km/h`,
          },
          data: [{ value: vmax, name: `Vel. Média: ${s.velocidade_media_kmh != null ? `${fmtNum(s.velocidade_media_kmh, 1)} km/h` : '—'}` }],
        }],
      });
    } else {
      emptyBox(elFisVel, `Distância média: ${fmtNum(s.distancia_media_km, 2)} km/j · Sprints/j: ${fmtNum(s.sprints_medio, 1)}`);
    }
  }

  // J. Painel de Goleiro (quando for goleiro ou tiver métricas de goleiro)
  const elGk = root.querySelector('#ch-goleiro');
  if (elGk) {
    const gkItems = [
      ['Defesas', Number(s.defesas_goleiro || 0), P.green],
      ['Def. Dentro Área', Number(s.defesas_dentro_area || 0), P.cyan],
      ['Gols Sofridos', Number(s.gols_sofridos || 0), P.red],
      ['Saídas Gol Tot.', Number(s.total_saidas_gol || 0), P.muted],
      ['Saídas Gol Certas', Number(s.saidas_gol_certas || 0), P.blue],
      ['Saídas Alto Seg.', Number(s.saidas_alto_seguras || 0), P.green],
      ['Socos na Bola', Number(s.socos_bola || 0), P.yellow],
      ['Cruz. Não Interc.', Number(s.cruzamentos_nao_interceptados || 0), P.red],
      ['Líbero Totais', Number(s.total_acoes_goleiro_libero || 0), P.muted],
      ['Líbero Certas', Number(s.acoes_goleiro_libero_certas || 0), P.purple],
      ['Pên. Enfrent.', Number(s.penaltis_enfrentados || 0), P.orange],
      ['Pên. Defend.', Number(s.penaltis_defendidos || 0), P.green],
    ];
    createChart(elGk, {
      tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
      grid: { left: 48, right: 16, top: 24, bottom: 62 },
      xAxis: {
        type: 'category',
        data: gkItems.map(x => x[0]),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, rotate: 24, interval: 0 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [{
        type: 'bar',
        barMaxWidth: 28,
        data: gkItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
        label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700 },
      }],
    });
  }
}
