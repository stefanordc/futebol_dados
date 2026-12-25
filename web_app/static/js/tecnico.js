/* Futebol em Dados — Perfil Completo do Técnico (Carreira, Formações Táticas, Clean Sheets/Goals & Estatísticas Coletivas) */
import {
  esc, fmtNum, fmtInt, fmtDate, ratingClass,
  avatarJogador, escudoClube, logoLiga, bandeiraPais
} from './ui.js';
import { disposeCoachCharts, renderCoachCharts } from './tecnico-charts.js';

const root = document.getElementById('conteudo');
const idTecnico = Number(location.pathname.split('/').filter(Boolean).pop());
const urlParams = new URLSearchParams(location.search);
let temporadaAtiva = urlParams.get('temporada') || '';
let clubeAtivo = urlParams.get('clube_id') || '';
let ultimoPayload = null;
let paginaPartidas = 1;
const PARTIDAS_POR_PAGINA = 20;
let sortFormKey = 'jogos';
let sortFormDir = 'desc';

function renderSummaryCards(res, m) {
  return `
    <section class="sm-player-summary-grid">
      <div class="sm-summary-card" style="--card-accent:rgba(117,190,245,.22)">
        <span class="sm-sum-label">Total de Jogos</span>
        <strong class="sm-sum-val" style="color:var(--df-chart-2)">${fmtInt(res.jogos)}</strong>
        <span class="sm-sum-sub">${fmtInt(res.vitorias)}V · ${fmtInt(res.empates)}E · ${fmtInt(res.derrotas)}D</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(255,118,46,.22)">
        <span class="sm-sum-label">Aproveitamento</span>
        <strong class="sm-sum-val" style="color:var(--df-orange)">${res.aproveitamento_pct != null ? `${fmtNum(res.aproveitamento_pct, 1)}%` : '—'}</strong>
        <span class="sm-sum-sub">Pontos / jogo: <strong>${res.pontos_por_jogo != null ? fmtNum(res.pontos_por_jogo, 2) : '—'}</strong> · ${fmtInt(res.pontos)} pts</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(242,191,99,.22)">
        <span class="sm-sum-label">Gols Marcados / Sofridos</span>
        <strong class="sm-sum-val" style="color:var(--df-draw)">${fmtInt(res.gols_pro)} <small style="font-size:18px;color:var(--df-muted)">:</small> ${fmtInt(res.gols_contra)}</strong>
        <span class="sm-sum-sub">Saldo ${res.saldo_gols > 0 ? `+${fmtInt(res.saldo_gols)}` : fmtInt(res.saldo_gols)} · ${fmtNum(res.gols_pro_jogo, 2)} pró / ${fmtNum(res.gols_contra_jogo, 2)} contra</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(187,160,255,.22)">
        <span class="sm-sum-label">Rating Médio</span>
        <strong class="sm-sum-val ${ratingClass(res.rating)}" style="background:none;padding:0;">${res.rating != null ? fmtNum(res.rating, 2) : '—'}</strong>
        <span class="sm-sum-sub">${res.rating_max != null ? `Máx ${fmtNum(res.rating_max, 2)} · Mín ${fmtNum(res.rating_min, 2)}` : 'Avaliação da equipe'} · Posse ${m.posse_bola_pct != null ? `${fmtNum(m.posse_bola_pct, 1)}%` : '—'}</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(56,217,217,.22)">
        <span class="sm-sum-label">Clean Sheets</span>
        <strong class="sm-sum-val" style="color:#38d9d9">${fmtInt(res.clean_sheets)}</strong>
        <span class="sm-sum-sub">${res.clean_sheets_pct != null ? `${fmtNum(res.clean_sheets_pct, 1)}%` : '—'} dos jogos sem sofrer gol</span>
      </div>

      <div class="sm-summary-card" style="--card-accent:rgba(255,115,133,.22)">
        <span class="sm-sum-label">Clean Goals</span>
        <strong class="sm-sum-val" style="color:var(--df-loss)">${fmtInt(res.clean_goals)}</strong>
        <span class="sm-sum-sub">${res.clean_goals_pct != null ? `${fmtNum(res.clean_goals_pct, 1)}%` : '—'} dos jogos sem marcar gol</span>
      </div>
    </section>`;
}

function render(data) {
  ultimoPayload = data;
  disposeCoachCharts();

  const p = data.perfil;
  const res = data.resumo || {};
  const m = data.estatisticas_medias || {};
  const t = data.estatisticas_totais || {};
  const opcoesTemp = data.opcoes_temporadas || [];
  const opcoesClubes = data.opcoes_clubes || [];
  const filtroLabel = [
    temporadaAtiva ? `Temporada ${temporadaAtiva}` : 'Todas as temporadas',
    clubeAtivo ? (opcoesClubes.find(c => String(c.id_clube) === String(clubeAtivo))?.clube || 'Clube filtrado') : 'Todos os clubes',
  ].join(' · ');

  document.title = `${p.nome_tecnico} | Futebol em Dados`;

  root.innerHTML = `
    <!-- CABEÇALHO DO TÉCNICO -->
    <section class="sm-hero-player">
      <div class="sm-hero-left">
        <div class="sm-photo-badge">
          ${avatarJogador(p.url_foto, p.nome_tecnico, 'xl')}
          ${p.url_escudo_atual ? `<img class="sm-crest-pin" style="width:32px;height:32px;" src="${esc(p.url_escudo_atual)}" alt="${esc(p.clube_atual || '')}">` : ''}
        </div>
        <div class="sm-hero-title">
          <div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:5px;">
            <span class="sm-tier-pill" style="color:var(--df-orange)">Treinador</span>
            ${p.formacao_preferida ? `<span class="df-count">Formação preferida: ${esc(p.formacao_preferida)}</span>` : ''}
            <span class="df-count">${fmtInt(p.total_clubes)} ${p.total_clubes === 1 ? 'equipe' : 'equipes'} · ${fmtInt(p.total_temporadas)} temporadas</span>
          </div>

          <div class="sm-name-row"><h1>${esc(p.nome_tecnico)}</h1></div>

          <div class="sm-player-meta-bar">
            ${p.nacionalidade ? `
              <span class="sm-meta-chip">
                ${bandeiraPais(p.nacionalidade, 'xs')}
                <strong>${esc(p.nacionalidade)}</strong>
              </span>` : ''}
            <span class="sm-meta-chip">
              <span>Último clube:</span>
              ${p.id_clube_atual
                ? `<a class="sm-cell-club" href="/clube/${p.id_clube_atual}">${escudoClube(p.url_escudo_atual, p.clube_atual, 'xs')} <strong>${esc(p.clube_atual || '—')}</strong></a>`
                : `<strong>${esc(p.clube_atual || '—')}</strong>`}
            </span>
            ${res.idade_media_escalada != null ? `
              <span class="sm-meta-chip">
                <span>Idade méd. escalada:</span>
                <strong>${fmtNum(res.idade_media_escalada, 1)}</strong>
              </span>` : ''}
            ${res.pct_min_sub23 != null ? `
              <span class="sm-meta-chip">
                <span>Min Sub-23:</span>
                <strong style="color:var(--df-win)">${fmtNum(res.pct_min_sub23, 1)}%</strong>
              </span>` : ''}
            ${p.jogos_selecao > 0 ? `
              <span class="sm-selecao-pill">
                ${bandeiraPais(p.nome_selecao || p.nacionalidade, 'md')}
                <span><strong>${fmtInt(p.jogos_selecao)}</strong> ${p.jogos_selecao === 1 ? 'jogo' : 'jogos'} por seleção</span>
              </span>` : ''}
          </div>
        </div>
      </div>

      <div class="sm-hero-gauges">
        <div class="sm-gauge-box" style="border-color:var(--df-orange)">
          <span>Pontos / Jogo</span>
          <strong style="color:var(--df-orange)">${res.pontos_por_jogo != null ? fmtNum(res.pontos_por_jogo, 2) : '—'}</strong>
          <small>${fmtNum(res.aproveitamento_pct, 1)}% aprov.</small>
        </div>
        <div class="sm-gauge-box">
          <span>Rating Equipe</span>
          <strong class="${ratingClass(res.rating)}" style="background:none;padding:0;font-size:30px;">${res.rating != null ? fmtNum(res.rating, 2) : '—'}</strong>
          <small>${fmtInt(res.jogos)} jogos</small>
        </div>
      </div>
    </section>

    <!-- FILTROS: TEMPORADA E CLUBE -->
    <section class="sm-filter-bar" style="align-items:end;">
      <div class="sm-field" style="min-width:190px;">
        <label for="t-filtro-temp">Filtrar por Temporada</label>
        <select id="t-filtro-temp">
          <option value="">Todas as temporadas</option>
          ${opcoesTemp.map(tp => `<option value="${esc(tp)}" ${temporadaAtiva === tp ? 'selected' : ''}>${esc(tp)}</option>`).join('')}
        </select>
      </div>
      <div class="sm-field sm-field-grow" style="min-width:220px;">
        <label for="t-filtro-clube">Filtrar por Clube / Seleção</label>
        <select id="t-filtro-clube">
          <option value="">Todos os clubes (${opcoesClubes.length})</option>
          ${opcoesClubes.map(c => `<option value="${c.id_clube}" ${String(clubeAtivo) === String(c.id_clube) ? 'selected' : ''}>${esc(c.clube)}${c.eh_selecao ? ' [Seleção]' : ''} (${fmtInt(c.jogos)} ${c.jogos === 1 ? 'jogo' : 'jogos'})</option>`).join('')}
        </select>
      </div>
      ${(temporadaAtiva || clubeAtivo) ? `
        <div>
          <button type="button" class="df-secondary-btn" id="t-limpar-filtros" style="min-height:40px;padding:0 14px;font-size:12px;">Ver tudo (limpar filtros)</button>
        </div>` : ''}
      <div class="df-muted" style="font-size:12px;margin-left:auto;align-self:center;">
        Recorte ativo: <strong style="color:var(--df-text)">${esc(filtroLabel)}</strong>
      </div>
    </section>

    <!-- CARDS DE RESUMO (Jogos, Aproveitamento, Gols, Rating, Clean Sheets, Clean Goals) -->
    ${renderSummaryCards(res, m)}

    <!-- LINHA 1: PONTOS POR JOGO (POR TEMPORADA E POR CLUBE MAIOR -> MENOR) -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Pontos por Jogo ao Longo das Temporadas</h2>
            <small>Evolução da média de pontos (PPG) temporada a temporada</small>
          </div>
        </div>
        <div id="ch-tec-ppg-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Pontos por Jogo por Clube</h2>
            <small>Ordenado do maior para o menor PPG em cada equipe</small>
          </div>
        </div>
        <div id="ch-tec-ppg-clube" class="sm-echart"></div>
      </section>
    </div>

    <!-- LINHA 2: RATING MÉDIO (POR TEMPORADA E POR CLUBE MAIOR -> MENOR) -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Rating Médio por Temporada</h2>
            <small>Desempenho coletivo médio da equipe por temporada</small>
          </div>
        </div>
        <div id="ch-tec-rat-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Rating Médio por Clube</h2>
            <small>Ordenado do maior para o menor rating coletivo por equipe</small>
          </div>
        </div>
        <div id="ch-tec-rat-clube" class="sm-echart"></div>
      </section>
    </div>

    <!-- LINHA 3: APROVEITAMENTO % (POR TEMPORADA E POR CLUBE MAIOR -> MENOR) -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Aproveitamento (%) por Temporada</h2>
            <small>Evolução do percentual de pontos conquistados na carreira</small>
          </div>
        </div>
        <div id="ch-tec-apr-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Aproveitamento (%) por Clube</h2>
            <small>Ordenado do maior para o menor aproveitamento por equipe</small>
          </div>
        </div>
        <div id="ch-tec-apr-clube" class="sm-echart"></div>
      </section>
    </div>

    <!-- TABELA DE DESEMPENHO POR FORMAÇÃO TÁTICA -->
    <section class="sm-card" style="margin-bottom:16px;" id="sm-formacoes-card">
      <div class="sm-card-head">
        <div>
          <h2>Desempenho por Formação Tática (${esc(filtroLabel)})</h2>
          <small>Clique no cabeçalho de qualquer coluna para ordenar · jogos, vitórias, aproveitamento, gols, Clean Sheets e Clean Goals</small>
        </div>
        <span class="df-count">${fmtInt((data.por_formacao || []).length)} formação(ões)</span>
      </div>
      <div id="sm-formacoes-slot"></div>
    </section>

    <!-- CLEAN SHEETS & CLEAN GOALS -->
    <div class="sm-grid-2">
      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Clean Sheets & Clean Goals por Temporada</h2>
            <small>Jogos sem sofrer gol (% Clean Sheets) × jogos sem marcar gol (% Clean Goals)</small>
          </div>
        </div>
        <div id="ch-tec-clean-temp" class="sm-echart"></div>
      </section>

      <section class="sm-card">
        <div class="sm-card-head">
          <div>
            <h2>Raio-X Clean Sheets & Clean Goals</h2>
            <small>Distribuição de jogos sem sofrer gol, sem marcar gol, marcando sem sofrer e 0×0</small>
          </div>
        </div>
        <div id="ch-tec-clean-dist" class="sm-echart"></div>
      </section>
    </div>

    <!-- DEMAIS ESTATÍSTICAS DO BANCO DE DADOS -->
    <section style="margin-bottom:18px;">
      <div class="df-intro" style="margin-bottom:14px;">
        <div>
          <div class="df-eyebrow"><span class="df-live-indicator"></span> ESTATÍSTICAS COLETIVAS COMPLETAS DO BANCO</div>
          <h2 style="margin:4px 0 4px;font-size:22px;">Estilo de Jogo & Métricas Coletivas</h2>
          <p style="margin:0;">Posse de bola, xG, finalizações, passes, dribles, duelos, defesa, disciplina, goleiro e intensidade física das equipes sob comando do treinador.</p>
        </div>
      </div>

      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Posse de Bola Média</h2>
              <small>Controle de jogo médio das equipes comandadas</small>
            </div>
          </div>
          <div id="ch-tec-posse" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Passes/j: <strong>${m.total_passes != null ? fmtNum(m.total_passes, 0) : '—'}</strong></span>
            <span class="sm-kpi-chip">Passes Certos/j: <strong>${m.passes_certos != null ? fmtNum(m.passes_certos, 0) : '—'}</strong></span>
            <span class="sm-kpi-chip">Duelos Ganhos: <strong>${m.duelos_ganhos_pct != null ? `${fmtNum(m.duelos_ganhos_pct, 1)}%` : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Gols, xG, xGOT & Bola Parada (Média / Jogo)</h2>
              <small>Produção ofensiva esperada vs gols marcados e sofridos</small>
            </div>
          </div>
          <div id="ch-tec-xg" class="sm-echart-sm"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">G. Chances Criadas/j: <strong>${m.grandes_chances_criadas != null ? fmtNum(m.grandes_chances_criadas, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Convertidas/j: <strong>${m.grandes_chances_convertidas != null ? fmtNum(m.grandes_chances_convertidas, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Perdidas/j: <strong>${m.grandes_chances_perdidas != null ? fmtNum(m.grandes_chances_perdidas, 2) : '—'}</strong></span>
          </div>
        </section>
      </div>

      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Finalizações & Presença Ofensiva (Média / Jogo)</h2>
              <small>Volume de chutes, área, escanteios e entradas no terço final</small>
            </div>
          </div>
          <div id="ch-tec-fin" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Finalizações Totais: <strong>${fmtInt(t.total_finalizacoes || 0)}</strong></span>
            <span class="sm-kpi-chip">Na Trave: <strong>${fmtInt(t.bolas_na_trave || 0)}</strong></span>
            <span class="sm-kpi-chip">Impedimentos/j: <strong>${m.impedimentos != null ? fmtNum(m.impedimentos, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Faltas Sofr. 3º Final/j: <strong>${m.faltas_sofridas_terco_final != null ? fmtNum(m.faltas_sofridas_terco_final, 2) : '—'}</strong></span>
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Precisão de Passes, Dribles & Duelos (%)</h2>
              <small>Aproveitamento coletivo em construção, dribles e duelos</small>
            </div>
          </div>
          <div id="ch-tec-passes" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Próprio Campo/j: <strong>${m.passes_proprio_campo != null ? fmtNum(m.passes_proprio_campo, 0) : '—'}</strong></span>
            <span class="sm-kpi-chip">Campo Adv./j: <strong>${m.passes_campo_adversario != null ? fmtNum(m.passes_campo_adversario, 0) : '—'}</strong></span>
            <span class="sm-kpi-chip">Profundidade/j: <strong>${m.passes_profundidade_certos != null ? fmtNum(m.passes_profundidade_certos, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Laterais/j: <strong>${m.arremessos_laterais != null ? fmtNum(m.arremessos_laterais, 1) : '—'}</strong></span>
          </div>
        </section>
      </div>

      <div class="sm-grid-2">
        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Defesa, Disciplina & Goleiro (Média / Jogo)</h2>
              <small>Ações defensivas, proteção da meta e cartões</small>
            </div>
          </div>
          <div id="ch-tec-defesa" class="sm-echart"></div>
          <div class="sm-kpi-strip">
            <span class="sm-kpi-chip">Desarmes Ganhos: <strong>${m.desarmes_ganhos_pct != null ? `${fmtNum(m.desarmes_ganhos_pct, 1)}%` : '—'}</strong></span>
            <span class="sm-kpi-chip">Gols Evitados/j: <strong>${m.gols_evitados != null ? fmtNum(m.gols_evitados, 2) : '—'}</strong></span>
            <span class="sm-kpi-chip">Grandes Defesas: <strong>${fmtInt(t.grandes_defesas || 0)}</strong></span>
            <span class="sm-kpi-chip">Pên. Defendidos: <strong>${fmtInt(t.penaltis_defendidos || 0)}</strong></span>
            <span class="sm-kpi-chip">Erros p/ Gol: <strong>${fmtInt(t.erros_gol || 0)}</strong></span>
            <span class="sm-kpi-chip">Distância/j: <strong>${m.distancia_percorrida_km != null ? `${fmtNum(m.distancia_percorrida_km, 1)} km` : '—'}</strong></span>
            <span class="sm-kpi-chip">Sprints/j: <strong>${m.sprints != null ? fmtNum(m.sprints, 0) : '—'}</strong></span>
            ${m.top_speed_max != null ? `<span class="sm-kpi-chip">Vel. Máx.: <strong>${fmtNum(m.top_speed_max, 1)} km/h</strong></span>` : ''}
          </div>
        </section>

        <section class="sm-card">
          <div class="sm-card-head">
            <div>
              <h2>Timeline Jogo a Jogo (Rating × Gols)</h2>
              <small>Use a barra inferior ou o scroll do mouse para dar zoom</small>
            </div>
          </div>
          <div id="ch-tec-timeline" class="sm-echart-lg"></div>
        </section>
      </div>
    </section>

    <!-- TOTAL POR COMPETIÇÃO -->
    ${data.por_competicao?.length ? `
      <section class="sm-card" style="margin-bottom:16px;">
        <div class="sm-card-head">
          <div>
            <h2>Total por Competição (${esc(filtroLabel)})</h2>
            <small>Desempenho consolidado em cada competição com linha de total geral</small>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table sm-table-compact">
            <thead>
              <tr>
                <th>Competição</th>
                <th>Clube</th>
                <th>Jogos</th>
                <th>Vitórias</th>
                <th>Empates</th>
                <th>Derrotas</th>
                <th>Aprov. %</th>
                <th>PPG</th>
                <th>Gols Marcados</th>
                <th>Gols Sofridos</th>
                <th>Clean Sheets</th>
                <th>Clean Goals</th>
                <th>Rating</th>
              </tr>
            </thead>
            <tbody>
              ${data.por_competicao.map((c, idx) => `
                <tr>
                  <td><a class="sm-cell-club" href="/liga/${c.id_campeonato}">${logoLiga(c.url_liga, c.campeonato, 'xs')} <strong>${esc(c.campeonato)}</strong></a></td>
                  <td>
                    <span style="display:inline-flex;align-items:center;gap:6px;">
                      <a class="sm-cell-club" href="/clube/${c.id_clube}">${escudoClube(c.url_escudo, c.clube, 'xs')} ${esc(c.clube || '—')}</a>
                      ${c.qtd_clubes > 1 ? `<span class="sm-clubes-more" data-comp-idx="${idx}" tabindex="0">+${c.qtd_clubes - 1}</span>` : ''}
                    </span>
                  </td>
                  <td><strong>${fmtInt(c.jogos)}</strong></td>
                  <td style="color:var(--df-win);font-weight:700;">${fmtInt(c.vitorias)}</td>
                  <td class="df-muted">${fmtInt(c.empates)}</td>
                  <td style="color:var(--df-loss);">${fmtInt(c.derrotas)}</td>
                  <td><strong style="color:var(--df-orange)">${c.aproveitamento_pct != null ? `${fmtNum(c.aproveitamento_pct, 1)}%` : '—'}</strong></td>
                  <td><strong>${c.pontos_por_jogo != null ? fmtNum(c.pontos_por_jogo, 2) : '—'}</strong></td>
                  <td><strong>${fmtInt(c.gols_pro)}</strong></td>
                  <td class="df-muted">${fmtInt(c.gols_contra)}</td>
                  <td style="color:#38d9d9;">${fmtInt(c.clean_sheets)} <small class="df-muted">(${fmtNum(c.clean_sheets_pct, 0)}%)</small></td>
                  <td style="color:var(--df-loss);">${fmtInt(c.clean_goals)} <small class="df-muted">(${fmtNum(c.clean_goals_pct, 0)}%)</small></td>
                  <td>${c.rating != null ? `<span class="sm-rate ${ratingClass(c.rating)}">${fmtNum(c.rating, 2)}</span>` : '—'}</td>
                </tr>`).join('')}
            </tbody>
            <tfoot>
              <tr class="sm-table-total-row">
                <td colspan="2"><strong>TOTAL GERAL (${data.por_competicao.length} ${data.por_competicao.length === 1 ? 'competição' : 'competições'})</strong></td>
                <td><strong>${fmtInt(res.jogos)}</strong></td>
                <td style="color:var(--df-win);"><strong>${fmtInt(res.vitorias)}</strong></td>
                <td><strong>${fmtInt(res.empates)}</strong></td>
                <td style="color:var(--df-loss);"><strong>${fmtInt(res.derrotas)}</strong></td>
                <td><strong style="color:var(--df-orange)">${res.aproveitamento_pct != null ? `${fmtNum(res.aproveitamento_pct, 1)}%` : '—'}</strong></td>
                <td><strong>${res.pontos_por_jogo != null ? fmtNum(res.pontos_por_jogo, 2) : '—'}</strong></td>
                <td><strong>${fmtInt(res.gols_pro)}</strong></td>
                <td><strong>${fmtInt(res.gols_contra)}</strong></td>
                <td style="color:#38d9d9;"><strong>${fmtInt(res.clean_sheets)} (${fmtNum(res.clean_sheets_pct, 1)}%)</strong></td>
                <td style="color:var(--df-loss);"><strong>${fmtInt(res.clean_goals)} (${fmtNum(res.clean_goals_pct, 1)}%)</strong></td>
                <td>${res.rating != null ? `<span class="sm-rate ${ratingClass(res.rating)}">${fmtNum(res.rating, 2)}</span>` : '—'}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </section>` : ''}

    <!-- ÚLTIMAS PARTIDAS (20 POR PÁGINA) -->
    <section class="sm-card" id="sm-tec-partidas-card">
      <div class="sm-card-head">
        <div><h2>Partidas (${esc(filtroLabel)})</h2><small>Histórico jogo a jogo · 20 partidas por página</small></div>
        <span class="df-count">${fmtInt((data.partidas || []).length)} partida(s)</span>
      </div>
      <div id="sm-tec-partidas-slot"></div>
    </section>
  `;

  // Render tabela ordenável de Formações Táticas
  function renderTabelaFormacoes() {
    const slot = root.querySelector('#sm-formacoes-slot');
    if (!slot) return;
    const base = data.por_formacao || [];
    if (!base.length) {
      slot.innerHTML = '<div class="df-empty"><p>Sem formações táticas registradas para este filtro.</p></div>';
      return;
    }
    const cols = [
      ['formacao', 'Formação'], ['jogos', 'Jogos'], ['vitorias', 'Vitórias'],
      ['empates', 'Empates'], ['derrotas', 'Derrotas'], ['aproveitamento_pct', 'Aproveitamento %'],
      ['pontos_por_jogo', 'PPG'], ['gols_pro', 'Gols Marcados'], ['gols_contra', 'Gols Sofridos'],
      ['clean_sheets', 'Clean Sheets'], ['clean_goals', 'Clean Goals'], ['rating', 'Rating'],
    ];
    const sorted = [...base].sort((a, b) => {
      const va = a[sortFormKey];
      const vb = b[sortFormKey];
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      const cmp = typeof va === 'number' && typeof vb === 'number'
        ? va - vb
        : String(va).localeCompare(String(vb), 'pt-BR');
      return sortFormDir === 'asc' ? cmp : -cmp;
    });

    const th = (k, lbl) => {
      const act = sortFormKey === k;
      const arr = !act ? '↕' : (sortFormDir === 'desc' ? '↓' : '↑');
      return `<th class="sm-th-sort ${act ? 'is-sorted' : ''}" data-form-sort="${k}">${lbl}<span class="sm-sort-arrow">${arr}</span></th>`;
    };

    slot.innerHTML = `
      <div class="table-wrap">
        <table class="data-table sm-table-compact">
          <thead><tr>${cols.map(([k, l]) => th(k, l)).join('')}</tr></thead>
          <tbody>
            ${sorted.map(f => `
              <tr>
                <td><span class="df-count" style="font-weight:800;">${esc(f.formacao)}</span></td>
                <td><strong>${fmtInt(f.jogos)}</strong></td>
                <td style="color:var(--df-win);font-weight:700;">${fmtInt(f.vitorias)}</td>
                <td class="df-muted">${fmtInt(f.empates)}</td>
                <td style="color:var(--df-loss);">${fmtInt(f.derrotas)}</td>
                <td><strong style="color:var(--df-orange)">${f.aproveitamento_pct != null ? `${fmtNum(f.aproveitamento_pct, 1)}%` : '—'}</strong></td>
                <td><strong>${f.pontos_por_jogo != null ? fmtNum(f.pontos_por_jogo, 2) : '—'}</strong></td>
                <td><strong>${fmtInt(f.gols_pro)}</strong></td>
                <td class="df-muted">${fmtInt(f.gols_contra)}</td>
                <td style="color:#38d9d9;">${fmtInt(f.clean_sheets)} <small class="df-muted">(${fmtNum(f.clean_sheets_pct, 0)}%)</small></td>
                <td style="color:var(--df-loss);">${fmtInt(f.clean_goals)} <small class="df-muted">(${fmtNum(f.clean_goals_pct, 0)}%)</small></td>
                <td>${f.rating != null ? `<span class="sm-rate ${ratingClass(f.rating)}">${fmtNum(f.rating, 2)}</span>` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    slot.querySelectorAll('th[data-form-sort]').forEach(el => {
      el.addEventListener('click', () => {
        const k = el.dataset.formSort;
        if (sortFormKey === k) sortFormDir = sortFormDir === 'desc' ? 'asc' : 'desc';
        else { sortFormKey = k; sortFormDir = 'desc'; }
        renderTabelaFormacoes();
      });
    });
  }
  renderTabelaFormacoes();

  // Render tabela paginada de Partidas (20 por página)
  function renderTabelaPartidas() {
    const slot = root.querySelector('#sm-tec-partidas-slot');
    if (!slot) return;
    const todas = data.partidas || [];
    const total = todas.length;
    if (!total) {
      slot.innerHTML = '<div class="df-empty"><p>Sem partidas encontradas para este filtro.</p></div>';
      return;
    }
    const totalPag = Math.max(1, Math.ceil(total / PARTIDAS_POR_PAGINA));
    if (paginaPartidas > totalPag) paginaPartidas = totalPag;
    if (paginaPartidas < 1) paginaPartidas = 1;
    const ini = (paginaPartidas - 1) * PARTIDAS_POR_PAGINA;
    const fatia = todas.slice(ini, ini + PARTIDAS_POR_PAGINA);
    const fim = Math.min(total, ini + PARTIDAS_POR_PAGINA);

    const botoes = [];
    const addBtn = (pg, label = String(pg), active = false, disabled = false) => {
      botoes.push(`<button type="button" class="df-pill ${active ? 'active' : ''}" data-part-pag="${pg}" ${disabled ? 'disabled' : ''}>${label}</button>`);
    };
    addBtn(Math.max(1, paginaPartidas - 1), '← Anterior', false, paginaPartidas <= 1);
    const start = Math.max(1, paginaPartidas - 2);
    const end = Math.min(totalPag, paginaPartidas + 2);
    if (start > 1) {
      addBtn(1, '1', paginaPartidas === 1);
      if (start > 2) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
    }
    for (let pg = start; pg <= end; pg++) addBtn(pg, String(pg), pg === paginaPartidas);
    if (end < totalPag) {
      if (end < totalPag - 1) botoes.push('<span class="df-muted" style="padding:0 4px;">…</span>');
      addBtn(totalPag, String(totalPag), paginaPartidas === totalPag);
    }
    addBtn(Math.min(totalPag, paginaPartidas + 1), 'Próxima →', false, paginaPartidas >= totalPag);

    const corRes = r => r === 'V' ? 'var(--df-win)' : r === 'D' ? 'var(--df-loss)' : 'var(--df-draw)';

    slot.innerHTML = `
      <div class="table-wrap">
        <table class="data-table sm-table-compact">
          <thead>
            <tr>
              <th>Data</th><th>Competição</th><th>Clube</th><th>Adversário</th><th>Placar</th>
              <th>Res.</th><th>Formação</th><th>Rating</th><th>Posse</th><th>xG</th><th>xG Contra</th><th>Chutes</th>
            </tr>
          </thead>
          <tbody>
            ${fatia.map(j => `
              <tr>
                <td class="df-muted">${fmtDate(j.data_partida)}</td>
                <td>${esc(j.campeonato)} <span class="df-muted">${esc(j.temporada)}</span></td>
                <td><a class="sm-cell-club" href="/clube/${j.id_clube}">${escudoClube(j.escudo_clube, j.clube, 'xs')} ${esc(j.clube || '—')}</a></td>
                <td><a class="sm-cell-club" href="/jogo/${j.id_jogo}">${escudoClube(j.escudo_adversario, j.adversario, 'xs')} <span>${j.mando === 'Casa' ? 'vs' : '@'} ${esc(j.adversario || '—')}</span></a></td>
                <td><a href="/jogo/${j.id_jogo}"><strong>${j.gols_mandante ?? '—'} × ${j.gols_visitante ?? '—'}</strong></a></td>
                <td><strong style="color:${corRes(j.resultado)}">${j.resultado}</strong></td>
                <td>${j.formacao ? `<span class="df-count">${esc(j.formacao)}</span>` : '—'}</td>
                <td>${j.rating != null ? `<span class="sm-rate ${ratingClass(j.rating)}">${fmtNum(j.rating, 2)}</span>` : '—'}</td>
                <td>${j.posse_bola_pct != null ? `${fmtNum(j.posse_bola_pct, 1)}%` : '—'}</td>
                <td>${j.xg != null ? fmtNum(j.xg, 2) : '—'}</td>
                <td class="df-muted">${j.xg_contra != null ? fmtNum(j.xg_contra, 2) : '—'}</td>
                <td>${j.finalizacoes != null ? fmtInt(j.finalizacoes) : '—'}</td>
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
          root.querySelector('#sm-tec-partidas-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });
  }
  renderTabelaPartidas();

  // Popover de clubes "+N" na tabela Total por Competição
  let clubPop = document.getElementById('sm-clubes-popover');
  if (!clubPop) {
    clubPop = document.createElement('div');
    clubPop.id = 'sm-clubes-popover';
    clubPop.className = 'sm-clubes-popover';
    clubPop.hidden = true;
    document.body.appendChild(clubPop);
  }
  let popHideTimer;
  const hideClubPop = () => { popHideTimer = setTimeout(() => { clubPop.hidden = true; }, 140); };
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

  // Eventos dos filtros
  root.querySelector('#t-filtro-temp')?.addEventListener('change', ev => {
    temporadaAtiva = ev.target.value;
    paginaPartidas = 1;
    carregar();
  });
  root.querySelector('#t-filtro-clube')?.addEventListener('change', ev => {
    clubeAtivo = ev.target.value;
    paginaPartidas = 1;
    carregar();
  });
  root.querySelector('#t-limpar-filtros')?.addEventListener('click', () => {
    temporadaAtiva = '';
    clubeAtivo = '';
    paginaPartidas = 1;
    carregar();
  });

  // Renderiza gráficos ECharts
  const mount = () => renderCoachCharts(root, data);
  if (typeof window.echarts !== 'undefined') {
    mount();
  } else {
    let tries = 0;
    const iv = setInterval(() => {
      tries++;
      if (typeof window.echarts !== 'undefined' || tries > 40) {
        clearInterval(iv);
        mount();
      }
    }, 100);
  }
}

document.addEventListener('df:theme', () => {
  if (ultimoPayload) {
    disposeCoachCharts();
    renderCoachCharts(root, ultimoPayload);
  }
});

async function carregar() {
  try {
    const qs = new URLSearchParams();
    if (temporadaAtiva) qs.set('temporada', temporadaAtiva);
    if (clubeAtivo) qs.set('clube_id', clubeAtivo);
    const q = qs.toString() ? `?${qs.toString()}` : '';
    const res = await fetch(`/api/tecnico/${idTecnico}${q}`);
    if (!res.ok) throw new Error('Técnico não encontrado no banco.');
    render(await res.json());
  } catch (err) {
    root.innerHTML = `<div class="df-error"><h3>Erro ao carregar técnico</h3><p>${esc(err.message)}</p></div>`;
  }
}

carregar();
