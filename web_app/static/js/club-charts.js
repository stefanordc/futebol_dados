/* Futebol em Dados — Motor de Gráficos Interativos e Animados (Apache ECharts 5) para o Perfil do Clube
 * Análise de Desempenho completa: Aproveitamento xG, Curva Acumulada, DNA Tático, Origem das Chances,
 * Qualidade de Chutes, Timing 15 em 15 min, 1T × 2T, Casa × Fora, Timeline c/ Média Móvel 5j,
 * Evolução Multi-Temporada, Estatísticas Coletivas Completas, Inteligência Física e Eficiência do Elenco.
 */
import { fmtNum, fmtInt, fmtDate } from './ui.js';

let activeCharts = [];
let resizeBound = false;

export function disposeClubCharts() {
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
    pink: '#f472b6',
  };
}

function hexRgba(hex, alpha) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map(c => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`;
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
    { offset: 1, color: hexRgba(hex, 0.50) },
  ]);
}

function createChart(el, option) {
  if (!el || typeof window.echarts === 'undefined') return null;
  const inst = window.echarts.init(el, null, { renderer: 'canvas' });
  inst.setOption({
    animation: true,
    animationDuration: 850,
    animationEasing: 'cubicOut',
    animationDurationUpdate: 480,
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

function fmtSigned(v, d = 2) {
  if (v == null || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${fmtNum(n, d)}`;
}

export function renderClubCharts(root, data) {
  const P = getPalette();
  const an = data.analise || {};
  const ra = an.resumo_analitico || {};
  const m = an.estatisticas_medias || {};
  const t = an.estatisticas_totais || {};
  const curva = an.curva_jogos || [];
  const temps = an.por_temporada || [];
  const fin = an.finalizacoes_analise || {};
  const fis = an.fisico_analise || {};
  const mando = an.mando_split || [];
  const tempos = an.tempos_split || [];
  const topFin = an.top_finalizadores_elenco || [];

  // =========================================================================
  // 1. VELOCÍMETRO DE APROVEITAMENTO DO xG (Gols / xG %)
  // =========================================================================
  const elXgGauge = root.querySelector('#ch-cl-xg-gauge');
  if (ra.xg_aproveitamento_pct == null) {
    emptyBox(elXgGauge, 'Sem amostra de xG disponível neste recorte para medir o aproveitamento de conversão.');
  } else {
    const valRaw = Number(ra.xg_aproveitamento_pct);
    const valClamped = Math.max(40, Math.min(160, valRaw));
    const corClass = ra.xg_classificacao?.cor || P.green;
    createChart(elXgGauge, {
      tooltip: {
        ...baseTooltip(P, 'item'),
        formatter: () => `<strong>Aproveitamento do xG</strong><br/>
          Conversão: <strong style="color:${corClass}">${fmtNum(valRaw, 1)}%</strong> (${ra.xg_eficiencia != null ? `${fmtNum(ra.xg_eficiencia, 2)}x` : '—'})<br/>
          Saldo Gols − xG: <strong>${fmtSigned(ra.xg_diff, 2)}</strong><br/>
          Jogos com xG: ${fmtInt(ra.jogos_xg)}`,
      },
      series: [{
        type: 'gauge',
        min: 40,
        max: 160,
        startAngle: 205,
        endAngle: -25,
        splitNumber: 6,
        axisLine: {
          lineStyle: {
            width: 16,
            color: [
              [0.375, P.red],    // 40..85%
              [0.458, P.yellow], // 85..95%
              [0.542, P.blue],   // 95..105%
              [1.0, P.green],    // 105..160%
            ],
          },
        },
        pointer: {
          icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
          length: '56%',
          width: 9,
          offsetCenter: [0, '-14%'],
          itemStyle: { color: corClass },
        },
        axisTick: { length: 6, lineStyle: { color: 'auto', width: 1.5 } },
        splitLine: { length: 12, lineStyle: { color: 'auto', width: 2.5 } },
        axisLabel: {
          color: P.muted,
          fontSize: 10.5,
          distance: 20,
          formatter: v => (v === 100 ? '100%' : `${v}%`),
        },
        title: {
          offsetCenter: [0, '68%'],
          color: corClass,
          fontSize: 12.5,
          fontWeight: 800,
        },
        detail: {
          valueAnimation: true,
          fontSize: 30,
          fontWeight: 950,
          color: P.text,
          offsetCenter: [0, '36%'],
          formatter: () => `${fmtNum(valRaw, 1)}%`,
        },
        data: [{ value: valClamped, name: ra.xg_classificacao?.label || 'Conversão de xG' }],
      }],
    });
  }

  // =========================================================================
  // 2. RADAR DNA TÁTICO DO CLUBE (8 EIXOS)
  // =========================================================================
  const elRadar = root.querySelector('#ch-cl-dna-radar');
  const dna = an.dna_radar || [];
  if (!dna.length) {
    emptyBox(elRadar, 'Dados insuficientes para traçar o DNA tático do clube.');
  } else {
    createChart(elRadar, {
      tooltip: {
        ...baseTooltip(P, 'item'),
        formatter: () => {
          const rows = dna.map(d => `${d.eixo}: <strong style="color:${P.orange}">${d.raw}</strong> <span style="opacity:.7">(${fmtNum(d.score, 0)}/100)</span>`);
          return `<strong>DNA Tático · ${data.clube?.clube || 'Clube'}</strong><br/>${rows.join('<br/>')}`;
        },
      },
      radar: {
        radius: '64%',
        center: ['50%', '52%'],
        indicator: dna.map(d => ({ name: d.eixo, max: 100 })),
        axisName: { color: P.text, fontSize: 11, fontWeight: 700 },
        splitArea: { areaStyle: { color: [hexRgba(P.blue, 0.03), hexRgba(P.blue, 0.07)] } },
        splitLine: { lineStyle: { color: P.grid } },
        axisLine: { lineStyle: { color: P.grid } },
      },
      series: [{
        name: 'DNA Tático',
        type: 'radar',
        symbol: 'circle',
        symbolSize: 6,
        data: [{
          value: dna.map(d => d.score),
          name: data.clube?.clube || 'Clube',
          lineStyle: { width: 2.8, color: P.green },
          itemStyle: { color: P.green, borderColor: P.surface, borderWidth: 2 },
          areaStyle: { color: hexRgba(P.green, 0.25) },
        }],
      }],
    });
  }

  // =========================================================================
  // 3. CURVA ACUMULADA JOGO A JOGO (Ataque Gols×xG | Defesa GS×xGA | Pontos×xPTS)
  // =========================================================================
  const elCurva = root.querySelector('#ch-cl-xg-curva');
  let curvaChart = null;
  const jogosComXg = curva.filter(j => j.gols_acum != null && j.xg_acum != null);

  function drawCurva(modo) {
    if (!jogosComXg.length) {
      emptyBox(elCurva, 'Sem partidas com xG registrado neste recorte para a curva acumulada.');
      return;
    }
    const labels = jogosComXg.map((j, i) => `J${i + 1}`);
    let s1, s2, yTitle, tooltipFmt;

    if (modo === 'defesa') {
      const lista = curva.filter(j => j.gc_acum != null && j.xga_acum != null);
      s1 = { name: 'Gols Sofridos (Acum.)', data: lista.map(j => j.gc_acum), color: P.red };
      s2 = { name: 'xGA Cedido (Acum.)', data: lista.map(j => j.xga_acum), color: P.blue };
      yTitle = 'Gols / xGA';
      tooltipFmt = p => {
        const j = lista[p[0].dataIndex];
        const diff = Number(j.xga_acum) - Number(j.gc_acum);
        return `<strong>${fmtDate(j.data_partida)} · ${j.mando} vs ${j.adversario}</strong> (${j.placar})<br/>
          Gols Sofridos acum.: <strong style="color:${P.red}">${j.gc_acum}</strong> (no jogo: ${j.gols_contra})<br/>
          xGA Cedido acum.: <strong style="color:${P.blue}">${fmtNum(j.xga_acum, 2)}</strong> (no jogo: ${fmtNum(j.xg_contra, 2)})<br/>
          Gols Evitados (xGA − GS): <strong style="color:${diff >= 0 ? P.green : P.red}">${fmtSigned(diff, 2)}</strong>`;
      };
    } else if (modo === 'pontos') {
      const lista = curva.filter(j => j.pts_acum != null && j.xpts_acum != null);
      s1 = { name: 'Pontos Reais (Acum.)', data: lista.map(j => j.pts_acum), color: P.orange };
      s2 = { name: 'xPTS Esperados (Acum.)', data: lista.map(j => j.xpts_acum), color: P.cyan };
      yTitle = 'Pontos';
      tooltipFmt = p => {
        const j = lista[p[0].dataIndex];
        const diff = Number(j.pts_acum) - Number(j.xpts_acum);
        return `<strong>${fmtDate(j.data_partida)} · ${j.mando} vs ${j.adversario}</strong> (${j.placar} · ${j.resultado})<br/>
          Pontos Reais acum.: <strong style="color:${P.orange}">${j.pts_acum}</strong><br/>
          xPTS acum.: <strong style="color:${P.cyan}">${fmtNum(j.xpts_acum, 1)}</strong><br/>
          Saldo Pts − xPTS: <strong style="color:${diff >= 0 ? P.green : P.red}">${fmtSigned(diff, 1)}</strong>`;
      };
    } else {
      s1 = { name: 'Gols Marcados (Acum.)', data: jogosComXg.map(j => j.gols_acum), color: P.green };
      s2 = { name: 'xG Criado (Acum.)', data: jogosComXg.map(j => j.xg_acum), color: P.orange };
      yTitle = 'Gols / xG';
      tooltipFmt = p => {
        const j = jogosComXg[p[0].dataIndex];
        const diff = Number(j.xg_diff_acum);
        const aprov = j.xg_acum > 0 ? (j.gols_acum / j.xg_acum * 100) : 0;
        return `<strong>${fmtDate(j.data_partida)} · ${j.mando} vs ${j.adversario}</strong> (${j.placar})<br/>
          Gols acum.: <strong style="color:${P.green}">${j.gols_acum}</strong> (no jogo: ${j.gols_pro})<br/>
          xG Criado acum.: <strong style="color:${P.orange}">${fmtNum(j.xg_acum, 2)}</strong> (no jogo: ${fmtNum(j.xg_pro, 2)})<br/>
          Saldo (Gols − xG): <strong style="color:${diff >= 0 ? P.green : P.red}">${fmtSigned(diff, 2)}</strong> · Conversão: <strong>${fmtNum(aprov, 1)}%</strong>`;
      };
    }

    const opt = {
      tooltip: { ...baseTooltip(P, 'axis'), formatter: tooltipFmt },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 20, top: 36, bottom: 34 },
      xAxis: {
        type: 'category',
        data: s1.data.map((_, i) => `J${i + 1}`),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5 },
      },
      yAxis: {
        type: 'value',
        name: yTitle,
        nameTextStyle: { color: P.muted, fontSize: 11 },
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [
        {
          name: s1.name,
          type: 'line',
          smooth: 0.25,
          symbol: 'circle',
          symbolSize: s1.data.length > 40 ? 4 : 6,
          data: s1.data,
          itemStyle: { color: s1.color },
          lineStyle: { width: 3, color: s1.color },
          areaStyle: { color: areaGrad(s1.color, 0.22, 0.01) },
        },
        {
          name: s2.name,
          type: 'line',
          smooth: 0.25,
          symbol: 'none',
          data: s2.data,
          itemStyle: { color: s2.color },
          lineStyle: { width: 2.5, type: 'dashed', color: s2.color },
        },
      ],
    };
    if (curvaChart) curvaChart.setOption(opt, true);
    else curvaChart = createChart(elCurva, opt);
  }
  drawCurva('ataque');
  root.querySelectorAll('[data-curva-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-curva-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawCurva(btn.dataset.curvaTab);
    });
  });

  // =========================================================================
  // 4. CONVERSÃO DE xG POR ORIGEM DA JOGADA (Bola Rolando, Contra-ataque, Bola Parada, Pênalti)
  // =========================================================================
  const elSit = root.querySelector('#ch-cl-xg-situacao');
  let sitChart = null;
  const sits = fin.por_situacao || [];

  function drawSituacao(lado) {
    if (!sits.length) {
      emptyBox(elSit, 'Sem dados de finalizações por origem de jogada neste recorte.');
      return;
    }
    const suf = lado === 'contra' ? 'contra' : 'pro';
    const corG = lado === 'contra' ? P.red : P.green;
    const corX = lado === 'contra' ? P.yellow : P.orange;
    const opt = {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const r = sits[params[0].dataIndex];
          const ch = r[`chutes_${suf}`];
          const gl = r[`gols_${suf}`];
          const glXg = r[`gols_xg_${suf}`];
          const xg = r[`xg_${suf}`];
          const conv = r[`conv_xg_${suf}_pct`];
          const notaXg = (glXg != null && glXg !== gl) ? ` <span style="opacity:.75">(${fmtInt(glXg)} c/ xG)</span>` : '';
          return `<strong>${r.grupo} (${lado === 'contra' ? 'Contra' : 'Pró'})</strong><br/>
            Finalizações: <strong>${fmtInt(ch)}</strong><br/>
            Gols: <strong style="color:${corG}">${fmtInt(gl)}</strong>${notaXg} · xG: <strong style="color:${corX}">${fmtNum(xg, 2)}</strong><br/>
            Aproveitamento xG: <strong style="color:${P.cyan}">${conv != null ? `${fmtNum(conv, 1)}%` : '—'}</strong>`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 46, right: 48, top: 36, bottom: 52 },
      xAxis: {
        type: 'category',
        data: sits.map(s => s.grupo),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, rotate: 16, interval: 0 },
      },
      yAxis: [
        { type: 'value', name: 'Gols / xG', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        { type: 'value', name: 'Conv. xG %', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
      ],
      series: [
        { name: 'Gols', type: 'bar', barMaxWidth: 24, data: sits.map(s => s[`gols_${suf}`]), itemStyle: { color: corG, borderRadius: [5, 5, 0, 0] } },
        { name: 'xG', type: 'bar', barMaxWidth: 24, data: sits.map(s => s[`xg_${suf}`]), itemStyle: { color: corX, borderRadius: [5, 5, 0, 0] } },
        {
          name: 'Aproveitamento xG %',
          type: 'line',
          yAxisIndex: 1,
          smooth: 0.3,
          connectNulls: true,
          symbol: 'circle',
          symbolSize: 8,
          data: sits.map(s => s[`conv_xg_${suf}_pct`]),
          itemStyle: { color: P.cyan, borderColor: P.surface, borderWidth: 2 },
          lineStyle: { width: 2.5, color: P.cyan },
          label: { show: true, position: 'top', color: P.cyan, fontSize: 10.5, fontWeight: 700, formatter: p => p.value != null ? `${fmtNum(p.value, 0)}%` : '' },
        },
      ],
    };
    if (sitChart) sitChart.setOption(opt, true);
    else sitChart = createChart(elSit, opt);
  }
  drawSituacao('pro');
  root.querySelectorAll('[data-sit-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-sit-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawSituacao(btn.dataset.sitTab);
    });
  });

  // =========================================================================
  // 5. QUALIDADE DAS CHANCES (Distribuição por Faixa de xG: Pró × Contra)
  // =========================================================================
  const elFxg = root.querySelector('#ch-cl-xg-faixas');
  const faixasXg = fin.por_faixa_xg || [];
  const temFxg = faixasXg.some(x => x.chutes_pro > 0 || x.chutes_contra > 0);
  if (!temFxg) {
    emptyBox(elFxg, 'Sem distribuição de xG por finalização neste recorte.');
  } else {
    createChart(elFxg, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const r = faixasXg[params[0].dataIndex];
          return `<strong>Chance ${r.faixa}</strong><br/>
            Pró: <strong style="color:${P.green}">${fmtInt(r.chutes_pro)} chutes</strong> · ${fmtInt(r.gols_pro)} gols (${r.conv_pro_pct != null ? `${fmtNum(r.conv_pro_pct, 1)}%` : '—'}) · xG ${fmtNum(r.xg_pro, 2)}<br/>
            Contra: <strong style="color:${P.red}">${fmtInt(r.chutes_contra)} chutes</strong> · ${fmtInt(r.gols_contra)} gols (${r.conv_contra_pct != null ? `${fmtNum(r.conv_contra_pct, 1)}%` : '—'}) · xGA ${fmtNum(r.xg_contra, 2)}`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 20, top: 36, bottom: 42 },
      xAxis: {
        type: 'category',
        data: faixasXg.map(x => x.faixa),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: 'Chutes',
        nameTextStyle: { color: P.muted, fontSize: 11 },
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [
        { name: 'Chutes Pró', type: 'bar', barMaxWidth: 28, data: faixasXg.map(x => x.chutes_pro), itemStyle: { color: P.green, borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700 } },
        { name: 'Chutes Contra', type: 'bar', barMaxWidth: 28, data: faixasXg.map(x => x.chutes_contra), itemStyle: { color: hexRgba(P.red, 0.78), borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.muted, fontSize: 10.5 } },
      ],
    });
  }

  // =========================================================================
  // 6. TIMING DO JOGO (15 em 15 MINUTOS — Gols ou xG)
  // =========================================================================
  const elTiming = root.querySelector('#ch-cl-timing');
  let timingChart = null;
  const faixasMin = fin.por_faixa_minuto || [];
  const temTiming = faixasMin.some(x => x.chutes_pro > 0 || x.chutes_contra > 0);

  function drawTiming(modo) {
    if (!temTiming) {
      emptyBox(elTiming, 'Sem dados de finalizações por minuto para este recorte.');
      return;
    }
    const ehXg = modo === 'xg';
    const opt = {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const r = faixasMin[params[0].dataIndex];
          return `<strong>Minutos ${r.faixa}</strong><br/>
            Pró: <strong style="color:${P.green}">${fmtInt(r.gols_pro)} gols</strong> · xG ${fmtNum(r.xg_pro, 2)} · ${fmtInt(r.chutes_pro)} chutes<br/>
            Contra: <strong style="color:${P.red}">${fmtInt(r.gols_contra)} gols</strong> · xGA ${fmtNum(r.xg_contra, 2)} · ${fmtInt(r.chutes_contra)} chutes`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 46, right: 18, top: 36, bottom: 34 },
      xAxis: {
        type: 'category',
        data: faixasMin.map(x => x.faixa),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.text, fontSize: 11, fontWeight: 700 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [
        {
          name: ehXg ? 'xG Pró' : 'Gols Marcados',
          type: 'bar',
          barMaxWidth: 26,
          data: faixasMin.map(x => ehXg ? x.xg_pro : x.gols_pro),
          itemStyle: { color: P.green, borderRadius: [6, 6, 0, 0] },
          label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => ehXg ? fmtNum(p.value, 1) : fmtInt(p.value) },
        },
        {
          name: ehXg ? 'xGA Contra' : 'Gols Sofridos',
          type: 'bar',
          barMaxWidth: 26,
          data: faixasMin.map(x => ehXg ? x.xg_contra : x.gols_contra),
          itemStyle: { color: P.red, borderRadius: [6, 6, 0, 0] },
          label: { show: true, position: 'top', color: P.muted, fontSize: 10.5, formatter: p => ehXg ? fmtNum(p.value, 1) : fmtInt(p.value) },
        },
      ],
    };
    if (timingChart) timingChart.setOption(opt, true);
    else timingChart = createChart(elTiming, opt);
  }
  drawTiming('gols');
  root.querySelectorAll('[data-timing-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-timing-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawTiming(btn.dataset.timingTab);
    });
  });

  // =========================================================================
  // 7. 1º TEMPO vs 2º TEMPO
  // =========================================================================
  const elTempos = root.querySelector('#ch-cl-tempos');
  if (tempos.length < 2) {
    emptyBox(elTempos, 'Dados por tempo (1ºT / 2ºT) indisponíveis para este recorte.');
  } else {
    const t1 = tempos.find(x => x.periodo === '1') || tempos[0];
    const t2 = tempos.find(x => x.periodo === '2') || tempos[1];
    const cats = ['Gols Pró', 'Gols Contra', 'xG Pró', 'xG Contra', 'Chutes / j', 'Posse (%)'];
    const v1 = [t1.gols_pro || 0, t1.gols_contra || 0, t1.xg_pro || 0, t1.xg_contra || 0, t1.finalizacoes_jogo || 0, t1.posse_media || 0];
    const v2 = [t2.gols_pro || 0, t2.gols_contra || 0, t2.xg_pro || 0, t2.xg_contra || 0, t2.finalizacoes_jogo || 0, t2.posse_media || 0];
    createChart(elTempos, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const i = params[0].dataIndex;
          const isPct = i === 5;
          const dec = (i === 0 || i === 1) ? 0 : 1;
          const fmt = v => isPct ? `${fmtNum(v, 1)}%` : (dec === 0 ? fmtInt(v) : fmtNum(v, 2));
          return `<strong>${cats[i]}</strong><br/>
            1º Tempo: <strong style="color:${P.blue}">${fmt(v1[i])}</strong><br/>
            2º Tempo: <strong style="color:${P.orange}">${fmt(v2[i])}</strong>`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 18, top: 36, bottom: 38 },
      xAxis: {
        type: 'category',
        data: cats,
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, interval: 0 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [
        { name: '1º Tempo', type: 'bar', barMaxWidth: 26, data: v1, itemStyle: { color: P.blue, borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10, formatter: p => p.dataIndex <= 1 ? fmtInt(p.value) : fmtNum(p.value, 1) } },
        { name: '2º Tempo', type: 'bar', barMaxWidth: 26, data: v2, itemStyle: { color: P.orange, borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10, formatter: p => p.dataIndex <= 1 ? fmtInt(p.value) : fmtNum(p.value, 1) } },
      ],
    });
  }

  // =========================================================================
  // 8. MANDANTE (CASA) vs VISITANTE (FORA)
  // =========================================================================
  const elMando = root.querySelector('#ch-cl-mando');
  const mCasa = mando.find(x => x.mando === 'Casa');
  const mFora = mando.find(x => x.mando === 'Fora');
  if (!mCasa || !mFora || (!mCasa.jogos && !mFora.jogos)) {
    emptyBox(elMando, 'Sem partidas suficientes para comparar Casa × Fora.');
  } else {
    const cats = ['Aproveitamento %', 'Posse %', 'Clean Sheets %', 'Conv. xG %'];
    const vCasa = [mCasa.aproveitamento_pct || 0, mCasa.posse_media || 0, mCasa.clean_sheets_pct || 0, mCasa.xg_aproveitamento_pct || 0];
    const vFora = [mFora.aproveitamento_pct || 0, mFora.posse_media || 0, mFora.clean_sheets_pct || 0, mFora.xg_aproveitamento_pct || 0];
    createChart(elMando, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const i = params[0].dataIndex;
          return `<strong>${cats[i]}</strong><br/>
            Casa (${mCasa.jogos}j · ${mCasa.vitorias}V ${mCasa.empates}E ${mCasa.derrotas}D): <strong style="color:${P.green}">${fmtNum(vCasa[i], 1)}%</strong><br/>
            Fora (${mFora.jogos}j · ${mFora.vitorias}V ${mFora.empates}E ${mFora.derrotas}D): <strong style="color:${P.purple}">${fmtNum(vFora[i], 1)}%</strong>`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: 18, top: 36, bottom: 38 },
      xAxis: {
        type: 'category',
        data: cats,
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, interval: 0 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' },
      },
      series: [
        { name: `Casa (${mCasa.jogos}j)`, type: 'bar', barMaxWidth: 30, data: vCasa, itemStyle: { color: P.green, borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` } },
        { name: `Fora (${mFora.jogos}j)`, type: 'bar', barMaxWidth: 30, data: vFora, itemStyle: { color: P.purple, borderRadius: [6, 6, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` } },
      ],
    });
  }

  // =========================================================================
  // 9. RAIO-X FINALIZAÇÕES DONUT (Desfecho | Parte do Corpo | Situação | Região Gol)
  // =========================================================================
  const elFinBreak = root.querySelector('#ch-cl-fin-break');
  let finBreakChart = null;
  const finPalette = [P.green, P.blue, P.orange, P.purple, P.yellow, P.red, P.cyan, P.pink];

  function drawFinBreak(modo) {
    let items = [];
    if (modo === 'desfecho') {
      items = (fin.por_desfecho || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    } else if (modo === 'corpo') {
      items = (fin.por_parte_corpo || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    } else if (modo === 'situacao') {
      items = (fin.por_situacao || []).filter(x => x.chutes_pro > 0).map(x => ({ name: x.grupo, value: x.chutes_pro, gols: x.gols_pro, xg: x.xg_pro }));
    } else {
      items = (fin.por_regiao_gol || []).map(x => ({ name: x.label, value: x.total, gols: x.gols, xg: x.xg }));
    }
    if (!items.length) {
      if (finBreakChart) { finBreakChart.dispose(); finBreakChart = null; }
      emptyBox(elFinBreak, 'Sem registros de finalizações nessa dimensão para este recorte.');
      return;
    }
    const opt = {
      color: finPalette,
      tooltip: {
        ...baseTooltip(P, 'item'),
        formatter: p => {
          const d = p.data;
          return `<strong>${d.name}</strong><br/>Finalizações: <strong>${fmtInt(d.value)}</strong> (${p.percent}%)<br/>Gols: <strong>${fmtInt(d.gols)}</strong> · xG: <strong>${fmtNum(d.xg, 2)}</strong>`;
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
    if (finBreakChart && !finBreakChart.isDisposed()) {
      finBreakChart.setOption(opt, true);
    } else {
      elFinBreak.innerHTML = '';
      elFinBreak.style.height = '310px';
      finBreakChart = createChart(elFinBreak, opt);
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

  // =========================================================================
  // 10. TIMELINE JOGO A JOGO COM ZOOM (Rolling 5-game xG | Rating × Posse)
  // =========================================================================
  const elTimeline = root.querySelector('#ch-cl-timeline');
  let timelineChart = null;

  function drawTimeline(modo) {
    if (!curva.length) {
      emptyBox(elTimeline, 'Sem partidas registradas neste recorte.');
      return;
    }
    const startZoom = curva.length > 32 ? Math.round((1 - 32 / curva.length) * 100) : 0;
    const labels = curva.map(j => `${fmtDate(j.data_partida)} ${j.adversario || ''}`);

    if (modo === 'xg' && jogosComXg.length >= 2) {
      const opt = {
        tooltip: {
          ...baseTooltip(P, 'axis'),
          formatter: params => {
            const j = curva[params[0].dataIndex];
            return `<strong>${fmtDate(j.data_partida)} · ${j.mando} vs ${j.adversario}</strong> (${j.placar} · ${j.resultado})<br/>
              xG Pró: <strong style="color:${P.green}">${j.xg_pro != null ? fmtNum(j.xg_pro, 2) : '—'}</strong> (MM5: ${j.xg_mm5 != null ? fmtNum(j.xg_mm5, 2) : '—'})<br/>
              xGA Contra: <strong style="color:${P.red}">${j.xg_contra != null ? fmtNum(j.xg_contra, 2) : '—'}</strong> (MM5: ${j.xga_mm5 != null ? fmtNum(j.xga_mm5, 2) : '—'})<br/>
              Gols no jogo: ${j.gols_pro ?? '—'} × ${j.gols_contra ?? '—'} · Formação: ${j.formacao || '—'}`;
          },
        },
        legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
        grid: { left: 46, right: 20, top: 36, bottom: 68 },
        dataZoom: [
          { type: 'inside', start: startZoom, end: 100 },
          { type: 'slider', start: startZoom, end: 100, height: 20, bottom: 8, borderColor: P.grid, fillerColor: hexRgba(P.green, 0.2), textStyle: { color: P.muted } },
        ],
        xAxis: { type: 'category', data: labels, axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.muted, fontSize: 10, formatter: v => v.slice(0, 10) } },
        yAxis: { type: 'value', name: 'xG / jogo', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        series: [
          { name: 'xG Pró (jogo)', type: 'bar', barMaxWidth: 11, data: curva.map(j => j.xg_pro), itemStyle: { color: hexRgba(P.green, 0.30), borderRadius: [3, 3, 0, 0] } },
          { name: 'xGA Contra (jogo)', type: 'bar', barMaxWidth: 11, data: curva.map(j => j.xg_contra), itemStyle: { color: hexRgba(P.red, 0.26), borderRadius: [3, 3, 0, 0] } },
          { name: 'xG Pró (Média Móvel 5j)', type: 'line', smooth: 0.35, connectNulls: true, symbol: 'none', data: curva.map(j => j.xg_mm5), itemStyle: { color: P.green }, lineStyle: { width: 3, color: P.green } },
          { name: 'xGA Contra (Média Móvel 5j)', type: 'line', smooth: 0.35, connectNulls: true, symbol: 'none', data: curva.map(j => j.xga_mm5), itemStyle: { color: P.red }, lineStyle: { width: 2.6, type: 'dashed', color: P.red } },
        ],
      };
      if (timelineChart) timelineChart.setOption(opt, true);
      else timelineChart = createChart(elTimeline, opt);
    } else {
      const opt = {
        tooltip: {
          ...baseTooltip(P, 'axis'),
          formatter: params => {
            const j = curva[params[0].dataIndex];
            return `<strong>${fmtDate(j.data_partida)} · ${j.mando} vs ${j.adversario}</strong> (${j.placar} · ${j.resultado})<br/>
              Rating: <strong style="color:${P.orange}">${j.rating != null ? fmtNum(j.rating, 2) : '—'}</strong> · Posse: <strong style="color:${P.blue}">${j.posse != null ? `${fmtNum(j.posse, 1)}%` : '—'}</strong><br/>
              Gols: ${j.gols_pro ?? '—'} × ${j.gols_contra ?? '—'} · Formação: ${j.formacao || '—'}`;
          },
        },
        legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
        grid: { left: 46, right: 48, top: 36, bottom: 68 },
        dataZoom: [
          { type: 'inside', start: startZoom, end: 100 },
          { type: 'slider', start: startZoom, end: 100, height: 20, bottom: 8, borderColor: P.grid, fillerColor: hexRgba(P.orange, 0.2), textStyle: { color: P.muted } },
        ],
        xAxis: { type: 'category', data: labels, axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.muted, fontSize: 10, formatter: v => v.slice(0, 10) } },
        yAxis: [
          { type: 'value', name: 'Rating', min: 5.5, max: 8.5, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
          { type: 'value', name: 'Posse %', min: 0, max: 100, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
        ],
        series: [
          { name: 'Posse de Bola (%)', type: 'bar', yAxisIndex: 1, barMaxWidth: 12, data: curva.map(j => j.posse), itemStyle: { color: hexRgba(P.blue, 0.26), borderRadius: [4, 4, 0, 0] } },
          { name: 'Rating Equipe', type: 'line', yAxisIndex: 0, smooth: 0.3, connectNulls: true, symbolSize: 5, data: curva.map(j => j.rating), itemStyle: { color: P.orange }, lineStyle: { width: 2.8, color: P.orange }, areaStyle: { color: areaGrad(P.orange, 0.18, 0.01) } },
        ],
      };
      if (timelineChart) timelineChart.setOption(opt, true);
      else timelineChart = createChart(elTimeline, opt);
    }
  }
  drawTimeline(jogosComXg.length >= 2 ? 'xg' : 'rating');
  root.querySelectorAll('[data-tl-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-tl-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawTimeline(btn.dataset.tlTab);
    });
  });

  // =========================================================================
  // 11. EVOLUÇÃO MULTI-TEMPORADA (5 abas interativas)
  // =========================================================================
  const elHist = root.querySelector('#ch-cl-historico');
  let histChart = null;

  function drawHist(modo) {
    if (!temps.length) {
      emptyBox(elHist, 'Sem histórico multi-temporada disponível.');
      return;
    }
    const xCats = temps.map(x => x.temporada);
    let yAxis, series;

    if (modo === 'xg') {
      yAxis = [
        { type: 'value', name: 'Gols / xG', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        { type: 'value', name: 'Aprov. xG %', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
      ];
      series = [
        { name: 'Gols Pró / j', type: 'bar', barMaxWidth: 22, data: temps.map(x => x.gols_pro_jogo), itemStyle: { color: P.green, borderRadius: [5, 5, 0, 0] } },
        { name: 'xG Pró / j', type: 'bar', barMaxWidth: 22, data: temps.map(x => x.xg_pro_jogo), itemStyle: { color: P.orange, borderRadius: [5, 5, 0, 0] } },
        { name: 'Aproveitamento xG (%)', type: 'line', yAxisIndex: 1, smooth: 0.35, connectNulls: true, symbolSize: 7, data: temps.map(x => x.xg_aproveitamento_pct), itemStyle: { color: P.cyan }, lineStyle: { width: 3, color: P.cyan } },
      ];
    } else if (modo === 'posse') {
      yAxis = [
        { type: 'value', name: 'Rating', min: 5.8, max: 8.2, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        { type: 'value', name: 'Posse %', min: 30, max: 75, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
      ];
      series = [
        { name: 'Rating Médio', type: 'line', yAxisIndex: 0, smooth: 0.35, connectNulls: true, symbolSize: 8, data: temps.map(x => x.rating), itemStyle: { color: P.orange }, lineStyle: { width: 3, color: P.orange }, areaStyle: { color: areaGrad(P.orange, 0.22, 0.01) } },
        { name: 'Posse de Bola (%)', type: 'line', yAxisIndex: 1, smooth: 0.35, connectNulls: true, symbolSize: 7, data: temps.map(x => x.posse_media), itemStyle: { color: P.blue }, lineStyle: { width: 2.6, type: 'dashed', color: P.blue } },
      ];
    } else if (modo === 'defesa') {
      yAxis = [
        { type: 'value', name: 'Gols / xGA / j', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        { type: 'value', name: 'Clean Sheets %', min: 0, max: 100, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
      ];
      series = [
        { name: 'Gols Sofridos / j', type: 'bar', barMaxWidth: 22, data: temps.map(x => x.gols_contra_jogo), itemStyle: { color: P.red, borderRadius: [5, 5, 0, 0] } },
        { name: 'xGA / j', type: 'bar', barMaxWidth: 22, data: temps.map(x => x.xg_contra_jogo), itemStyle: { color: P.yellow, borderRadius: [5, 5, 0, 0] } },
        { name: 'Clean Sheets (%)', type: 'line', yAxisIndex: 1, smooth: 0.35, connectNulls: true, symbolSize: 7, data: temps.map(x => x.clean_sheets_pct), itemStyle: { color: P.cyan }, lineStyle: { width: 3, color: P.cyan } },
      ];
    } else if (modo === 'fisico') {
      yAxis = [{ type: 'value', name: 'km / jogo', nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11, formatter: '{value} km' } }];
      series = [
        { name: 'Distância Média (km/j)', type: 'line', smooth: 0.35, connectNulls: true, symbolSize: 8, data: temps.map(x => x.km_jogo), itemStyle: { color: P.cyan }, lineStyle: { width: 3, color: P.cyan }, areaStyle: { color: areaGrad(P.cyan, 0.25, 0.01) } },
      ];
    } else {
      yAxis = [
        { type: 'value', name: 'PPG', min: 0, max: 3, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
        { type: 'value', name: 'Aprov. %', min: 0, max: 100, nameTextStyle: { color: P.muted, fontSize: 11 }, splitLine: { show: false }, axisLabel: { color: P.muted, fontSize: 10.5, formatter: '{value}%' } },
      ];
      series = [
        { name: 'PPG (Pontos/Jogo)', type: 'bar', barMaxWidth: 26, data: temps.map(x => x.ppg), itemStyle: { color: barGradV(P.orange), borderRadius: [6, 6, 0, 0] } },
        { name: 'Aproveitamento (%)', type: 'line', yAxisIndex: 1, smooth: 0.35, symbolSize: 7, data: temps.map(x => x.aproveitamento_pct), itemStyle: { color: P.green }, lineStyle: { width: 3, color: P.green } },
      ];
    }

    const opt = {
      tooltip: baseTooltip(P, 'axis'),
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 48, right: yAxis.length > 1 ? 52 : 20, top: 36, bottom: 36 },
      xAxis: { type: 'category', data: xCats, axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.muted, fontSize: 11 } },
      yAxis,
      series,
    };
    if (histChart) histChart.setOption(opt, true);
    else histChart = createChart(elHist, opt);
  }
  drawHist('campanha');
  root.querySelectorAll('[data-hist-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-hist-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      drawHist(btn.dataset.histTab);
    });
  });

  // =========================================================================
  // 12. ATAQUE, FINALIZAÇÕES & PRESENÇA OFENSIVA (MÉDIA / JOGO)
  // =========================================================================
  const elOf = root.querySelector('#ch-cl-ofensivo');
  const ofItems = [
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
  createChart(elOf, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 58 },
    xAxis: { type: 'category', data: ofItems.map(x => x[0]), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
    series: [{
      type: 'bar',
      barMaxWidth: 28,
      data: ofItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 1) },
    }],
  });

  // =========================================================================
  // 13. CONSTRUÇÃO, PASSES, DRIBLES & DUELOS (% ACERTO)
  // =========================================================================
  const elPasses = root.querySelector('#ch-cl-passes');
  const passDefs = [
    ['Passes Totais', t.passes_certos, t.total_passes],
    ['Terço Final', t.passes_terco_final_certos, t.total_passes_terco_final],
    ['Bolas Longas', t.bolas_longas_certas, t.total_bolas_longas],
    ['Cruzamentos', t.cruzamentos_certos, t.total_cruzamentos],
    ['Dribles', t.dribles_certos, t.total_dribles],
    ['Duelos Terrestres', t.duelos_terrestres_ganhos, t.total_duelos_terrestres],
    ['Duelos Aéreos', t.duelos_aereos_ganhos, t.total_duelos_aereos],
    ['Desarmes Ganhos', t.desarmes_ganhos, t.desarmes],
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
    grid: { left: 122, right: 54, top: 18, bottom: 24 },
    xAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' } },
    yAxis: { type: 'category', inverse: true, data: passDefs.map(d => d.lbl), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 } },
    series: [
      {
        name: 'Eficiência %',
        type: 'bar',
        stack: 'p',
        barMaxWidth: 20,
        data: passDefs.map(d => Number(d.pct.toFixed(1))),
        itemStyle: { color: P.green, borderRadius: [4, 0, 0, 4] },
        label: { show: true, position: 'right', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)}%` },
      },
      {
        name: 'Restante',
        type: 'bar',
        stack: 'p',
        barMaxWidth: 20,
        data: passDefs.map(d => d.total > 0 ? Number((100 - d.pct).toFixed(1)) : 0),
        itemStyle: { color: hexRgba(P.muted, 0.22), borderRadius: [0, 4, 4, 0] },
      },
    ],
  });

  // =========================================================================
  // 14. DEFESA, PRESSÃO, GOLEIRO & DISCIPLINA (MÉDIA / JOGO)
  // =========================================================================
  const elDef = root.querySelector('#ch-cl-defesa');
  const defItems = [
    ['Desarmes', Number(m.desarmes || 0), P.orange],
    ['Des. Ganhos', Number(m.desarmes_ganhos || 0), P.green],
    ['Interceptações', Number(m.interceptacoes || 0), P.blue],
    ['Recuperações', Number(m.recuperacoes_bola || 0), P.cyan],
    ['Cortes', Number(m.cortes || 0), P.purple],
    ['Defesas GK', Number(m.defesas_goleiro || 0), P.green],
    ['Saídas Alto', Number(m.saidas_alto_seguras || 0), P.blue],
    ['Faltas Com.', Number(m.faltas_cometidas || 0), P.yellow],
    ['Cart. Amar.', Number(m.cartoes_amarelos || 0), P.yellow],
    ['Cart. Verm.', Number(m.cartoes_vermelhos || 0), P.red],
  ];
  createChart(elDef, {
    tooltip: { ...baseTooltip(P, 'axis'), axisPointer: { type: 'shadow' } },
    grid: { left: 46, right: 16, top: 24, bottom: 58 },
    xAxis: { type: 'category', data: defItems.map(x => x[0]), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.muted, fontSize: 10.5, rotate: 22, interval: 0 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11 } },
    series: [{
      type: 'bar',
      barMaxWidth: 28,
      data: defItems.map(x => ({ value: x[1], itemStyle: { color: x[2], borderRadius: [6, 6, 0, 0] } })),
      label: { show: true, position: 'top', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => fmtNum(p.value, 1) },
    }],
  });

  // =========================================================================
  // 15. INTELIGÊNCIA FÍSICA: CORRELAÇÃO CORRIDA × RESULTADO
  // =========================================================================
  const elFisCorr = root.querySelector('#ch-cl-fisico-corr');
  const cm = fis.correu_mais || {};
  const cmen = fis.correu_menos || {};
  const ms = fis.mais_sprints || {};
  const msm = fis.menos_sprints || {};
  const fisRows = [
    { lbl: `Correu + (${cm.jogos || 0}j)`, ...cm },
    { lbl: `Correu − (${cmen.jogos || 0}j)`, ...cmen },
    { lbl: `Mais Sprints (${ms.jogos || 0}j)`, ...ms },
    { lbl: `Menos Sprints (${msm.jogos || 0}j)`, ...msm },
  ].filter(r => (r.jogos || 0) > 0);

  if (!fisRows.length) {
    emptyBox(elFisCorr, 'Sem partidas com tracking físico comparativo (clube × adversário) neste recorte.');
  } else {
    createChart(elFisCorr, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const r = fisRows[p[0].dataIndex];
          return `<strong>${r.lbl}</strong><br/>
            Vitórias: <strong style="color:${P.green}">${fmtNum(r.pct_vitoria, 1)}%</strong> (${r.vitorias})<br/>
            Empates: <strong style="color:${P.yellow}">${fmtNum(r.pct_empate, 1)}%</strong> (${r.empates})<br/>
            Derrotas: <strong style="color:${P.red}">${fmtNum(r.pct_derrota, 1)}%</strong> (${r.derrotas})<br/>
            PPG: <strong>${r.ppg != null ? fmtNum(r.ppg, 2) : '—'}</strong>`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 122, right: 24, top: 34, bottom: 24 },
      xAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11, formatter: '{value}%' } },
      yAxis: { type: 'category', inverse: true, data: fisRows.map(r => r.lbl), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 } },
      series: [
        { name: 'Vitórias %', type: 'bar', stack: 'res', barMaxWidth: 24, data: fisRows.map(r => r.pct_vitoria || 0), itemStyle: { color: P.green }, label: { show: true, position: 'inside', color: '#0c0e13', fontSize: 10.5, fontWeight: 800, formatter: p => p.value >= 14 ? `${fmtNum(p.value, 0)}%` : '' } },
        { name: 'Empates %', type: 'bar', stack: 'res', barMaxWidth: 24, data: fisRows.map(r => r.pct_empate || 0), itemStyle: { color: P.yellow }, label: { show: true, position: 'inside', color: '#0c0e13', fontSize: 10.5, fontWeight: 800, formatter: p => p.value >= 14 ? `${fmtNum(p.value, 0)}%` : '' } },
        { name: 'Derrotas %', type: 'bar', stack: 'res', barMaxWidth: 24, data: fisRows.map(r => r.pct_derrota || 0), itemStyle: { color: P.red }, label: { show: true, position: 'inside', color: '#ffffff', fontSize: 10.5, fontWeight: 800, formatter: p => p.value >= 14 ? `${fmtNum(p.value, 0)}%` : '' } },
      ],
    });
  }

  // =========================================================================
  // 16. ZONAS DE VELOCIDADE COLETIVAS (km / jogo)
  // =========================================================================
  const elFisZonas = root.querySelector('#ch-cl-fisico-zonas');
  const zonas = fis.zonas || [];
  if (!zonas.length) {
    emptyBox(elFisZonas, fis.km_jogo ? `Média coletiva de ${fmtNum(fis.km_jogo, 1)} km/j · ${fis.sprints_jogo != null ? fmtInt(fis.sprints_jogo) : '—'} sprints/j (sem quebra por zonas de velocidade).` : 'Sem dados de tracking físico por zona de velocidade neste recorte.');
  } else {
    const zColors = [P.muted, P.blue, P.green, P.yellow, P.orange];
    createChart(elFisZonas, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: p => {
          const z = zonas[p[0].dataIndex];
          return `<strong>${z.zona}</strong><br/>Média por jogo: <strong>${fmtNum(z.km_jogo, 2)} km</strong> (${fmtNum(z.pct, 1)}%)<br/>Acumulado no recorte: ${fmtNum(z.km_total, 1)} km`;
        },
      },
      grid: { left: 138, right: 56, top: 18, bottom: 24 },
      xAxis: { type: 'value', splitLine: { lineStyle: { color: P.grid, type: 'dashed' } }, axisLabel: { color: P.muted, fontSize: 11, formatter: '{value} km' } },
      yAxis: { type: 'category', data: zonas.map(z => z.zona), axisLine: { lineStyle: { color: P.grid } }, axisLabel: { color: P.text, fontSize: 11.5, fontWeight: 600 } },
      series: [{
        type: 'bar',
        barMaxWidth: 24,
        data: zonas.map((z, i) => ({ value: z.km_jogo, itemStyle: { color: zColors[i % zColors.length], borderRadius: [0, 6, 6, 0] } })),
        label: { show: true, position: 'right', color: P.text, fontSize: 11, fontWeight: 700, formatter: p => `${fmtNum(p.value, 1)} km (${fmtNum(zonas[p.dataIndex].pct, 0)}%)` },
      }],
    });
  }

  // =========================================================================
  // 17. EFICIÊNCIA DE xG DOS PRINCIPAIS FINALIZADORES DO ELENCO
  // =========================================================================
  const elElencoXg = root.querySelector('#ch-cl-elenco-xg');
  if (!topFin.length) {
    emptyBox(elElencoXg, 'Sem finalizadores com gols/xG suficientes neste recorte.');
  } else {
    const rot = topFin.length > 5 ? 20 : 0;
    createChart(elElencoXg, {
      tooltip: {
        ...baseTooltip(P, 'axis'),
        axisPointer: { type: 'shadow' },
        formatter: params => {
          const r = topFin[params[0].dataIndex];
          return `<strong>${r.nome_jogador}</strong> (${r.posicao || '—'})<br/>
            Gols: <strong style="color:${P.green}">${fmtInt(r.gols)}</strong> · xG: <strong style="color:${P.orange}">${fmtNum(r.xg, 2)}</strong><br/>
            Saldo (Gols − xG): <strong style="color:${r.xg_diff >= 0 ? P.green : P.red}">${fmtSigned(r.xg_diff, 2)}</strong>${r.xg_aproveitamento_pct != null ? ` (${fmtNum(r.xg_aproveitamento_pct, 1)}%)` : ''}<br/>
            Assistências: ${fmtInt(r.assistencias)} (xA ${fmtNum(r.xa, 2)}) · ${fmtInt(r.minutos)}' min`;
        },
      },
      legend: { top: 0, textStyle: { color: P.muted, fontSize: 11.5 } },
      grid: { left: 46, right: 18, top: 36, bottom: rot ? 66 : 40 },
      xAxis: {
        type: 'category',
        data: topFin.map(x => x.nome_jogador),
        axisLine: { lineStyle: { color: P.grid } },
        axisLabel: { color: P.muted, fontSize: 10.5, rotate: rot, interval: 0, width: 96, overflow: 'truncate' },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: P.grid, type: 'dashed' } },
        axisLabel: { color: P.muted, fontSize: 11 },
      },
      series: [
        { name: 'Gols Marcados', type: 'bar', barMaxWidth: 24, data: topFin.map(x => x.gols), itemStyle: { color: P.green, borderRadius: [5, 5, 0, 0] }, label: { show: true, position: 'top', color: P.text, fontSize: 10.5, fontWeight: 700 } },
        { name: 'xG Criado', type: 'bar', barMaxWidth: 24, data: topFin.map(x => x.xg), itemStyle: { color: P.orange, borderRadius: [5, 5, 0, 0] }, label: { show: true, position: 'top', color: P.muted, fontSize: 10, formatter: p => fmtNum(p.value, 1) } },
      ],
    });
  }
}
