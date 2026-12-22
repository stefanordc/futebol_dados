"""Motor de Scouting Profissional, Pares Históricos na Mesma Idade (±1 ano) e Projeção de Carreira.

Consome diretamente `estatisticas_jogadores`, `jogos`, `jogadores` e `clubes` no BigQuery:
  - Métricas normalizadas por 90 minutos + indicadores de elite (Eficiência de xG, xGOT-xG,
    npG/90, npxG+xA/90, Eficiência de xA, Ações Progressivas/90, Retenção de Posse %,
    Intensidade Defensiva/90, Alta Velocidade HSR km/90).
  - Faixas etárias oficiais do projeto:
      * Jovem (< 21 anos / Sub-21)
      * Jovem (22–25 anos)
      * Experiente (26+ anos · Inspiração)
  - Regra de corte de 900 minutos profissionais:
      * Atletas com >= 900 min entram no lado de TREINO (além do lado de TESTE).
      * Atletas com < 900 min são avaliados no lado de TESTE com shrinkage de amostra.
  - Motor de Projeção por Pares na Mesma Idade (±1 ano):
      * Nunca compara os números atuais de um atleta de 21 anos com os de um de 31 anos.
      * Mapeia exclusivamente snapshots históricos de atletas da base de treino (900+ min)
        quando tinham idade dentro de [idade_alvo - 1, idade_alvo + 1], traçando o que
        realmente aconteceu nos anos seguintes da carreira — tanto para jovens quanto
        para atletas de 30–34+ anos.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

import analytics_contexto
import db


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v: float | None, digits: int = 2) -> float:
    if v is None:
        return 0.0
    return round(float(v), digits)


def _idade_atual(data_nasc: str | None, idade_fallback: float | None) -> int | None:
    if data_nasc:
        try:
            d = date.fromisoformat(str(data_nasc)[:10])
            hoje = date.today()
            return hoje.year - d.year - ((hoje.month, hoje.day) < (d.month, d.day))
        except ValueError:
            pass
    if idade_fallback is not None:
        return int(math.floor(float(idade_fallback)))
    return None


def _z_para_escala_rigorosa(z: float) -> float:
    score = 50.0 + 12.5 * z
    if score > 82.0:
        score = 82.0 + (score - 82.0) * 0.65
    elif score < 18.0:
        score = 18.0 + (score - 18.0) * 0.65
    return round(min(99.0, max(5.0, score)), 1)


def _weighted_quantile(values_weights: list[tuple[float, float]], q: float) -> float:
    if not values_weights:
        return 0.0
    ordered = sorted(values_weights, key=lambda x: x[0])
    total_w = sum(max(0.0, w) for _, w in ordered)
    if total_w <= 0:
        return ordered[len(ordered) // 2][0]
    target = q * total_w
    acc = 0.0
    for i, (val, w) in enumerate(ordered):
        acc += max(0.0, w)
        if acc >= target:
            if i == 0:
                return val
            prev_val, _ = ordered[i - 1]
            return 0.5 * (val + prev_val) if w == 0 else val
    return ordered[-1][0]


# =============================================================================
# 1. CARGA AGREGADA DE PERFIS DE ATLETAS (BIGQUERY)
# =============================================================================

def _carregar_agregado_sql() -> list[dict[str, Any]]:
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    sql = f"""
    WITH base AS (
      SELECT
        ej.*,
        j.id_campeonato,
        j.pais AS pais_liga,
        COALESCE(j.divisao, 1) AS divisao,
        ROW_NUMBER() OVER (PARTITION BY ej.id_jogador ORDER BY ej.data_partida ASC, ej.id_jogo ASC) AS rn_asc,
        COUNT(*) OVER (PARTITION BY ej.id_jogador) AS total_jogos_atleta
      FROM {t_ej} ej
      LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
      WHERE ej.id_jogador IS NOT NULL AND COALESCE(ej.minutos_jogados, 0) > 0
    ),
    agg AS (
      SELECT
        id_jogador,
        ANY_VALUE(nome_jogador) AS nome_jogador,
        list(id_clube ORDER BY data_partida DESC, id_jogo DESC)[1] AS id_clube,
        list(clube ORDER BY data_partida DESC, id_jogo DESC)[1] AS clube,
        list(id_campeonato ORDER BY data_partida DESC, id_jogo DESC)[1] AS id_campeonato,
        list(campeonato ORDER BY data_partida DESC, id_jogo DESC)[1] AS campeonato,
        list(pais_liga ORDER BY data_partida DESC, id_jogo DESC)[1] AS pais_liga,
        list(divisao ORDER BY data_partida DESC, id_jogo DESC)[1] AS divisao,
        list(temporada ORDER BY data_partida DESC, id_jogo DESC)[1] AS ultima_temporada,
        list(posicao ORDER BY data_partida DESC, id_jogo DESC) FILTER (WHERE posicao IS NOT NULL)[1] AS posicao,
        list(nacionalidade ORDER BY data_partida DESC) FILTER (WHERE nacionalidade IS NOT NULL)[1] AS nacionalidade,
        list(altura_cm ORDER BY data_partida DESC) FILTER (WHERE altura_cm IS NOT NULL)[1] AS altura_cm,
        list(valor_mercado_estimado ORDER BY data_partida DESC) FILTER (WHERE valor_mercado_estimado IS NOT NULL)[1] AS valor_mercado,
        list(moeda_mercado ORDER BY data_partida DESC) FILTER (WHERE moeda_mercado IS NOT NULL)[1] AS moeda_mercado,
        list(idade_na_partida ORDER BY data_partida DESC) FILTER (WHERE idade_na_partida IS NOT NULL)[1] AS ultima_idade,
        list(DISTINCT temporada) FILTER (WHERE temporada IS NOT NULL) AS temporadas,
        list(DISTINCT id_campeonato) FILTER (WHERE id_campeonato IS NOT NULL) AS campeonatos_ids,
        list(DISTINCT id_clube) FILTER (WHERE id_clube IS NOT NULL) AS clubes_ids,
        COUNT(*) AS jogos,
        COUNT(*) FILTER (WHERE titular = 'Sim') AS jogos_titular,
        SUM(COALESCE(minutos_jogados, 0)) AS minutos,
        AVG(rating) AS rating_medio,
        MAX(rating) AS rating_max,
        AVG(CASE WHEN rn_asc <= GREATEST(1, CAST(FLOOR(total_jogos_atleta / 2.0) AS BIGINT)) THEN rating ELSE NULL END) AS rating_primeira_metade,
        AVG(CASE WHEN rn_asc > GREATEST(1, CAST(FLOOR(total_jogos_atleta / 2.0) AS BIGINT)) THEN rating ELSE NULL END) AS rating_segunda_metade,
        SUM(COALESCE(gols, 0)) AS gols,
        SUM(COALESCE(gols_penalti, 0)) AS gols_penalti,
        SUM(COALESCE(penaltis_perdidos, 0)) AS penaltis_perdidos,
        SUM(COALESCE(xg, 0)) AS xg,
        SUM(CASE WHEN xg IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_xg,
        SUM(COALESCE(xgot, 0)) AS xgot,
        SUM(CASE WHEN xgot IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_xgot,
        SUM(COALESCE(assistencias, 0)) AS assistencias,
        SUM(COALESCE(xa, 0)) AS xa,
        SUM(CASE WHEN xa IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_xa,
        SUM(COALESCE(total_finalizacoes, 0)) AS finalizacoes,
        SUM(COALESCE(finalizacoes_no_gol, 0)) AS finalizacoes_no_gol,
        SUM(COALESCE(grandes_chances_criadas, 0)) AS grandes_chances_criadas,
        SUM(COALESCE(grandes_chances_perdidas, 0)) AS grandes_chances_perdidas,
        SUM(CASE WHEN grandes_chances_criadas IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_gcc,
        SUM(COALESCE(passes_decisivos, 0)) AS passes_decisivos,
        SUM(CASE WHEN passes_decisivos IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_kp,
        SUM(COALESCE(total_passes, 0)) AS total_passes,
        SUM(COALESCE(passes_certos, 0)) AS passes_certos,
        SUM(COALESCE(passes_campo_adversario_certos, 0)) AS passes_campo_adv_certos,
        SUM(CASE WHEN passes_campo_adversario_certos IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_pca,
        SUM(COALESCE(passes_terco_final_certos, 0)) AS passes_terco_final_certos,
        SUM(COALESCE(passes_profundidade_certos, 0)) AS passes_profundidade_certos,
        SUM(COALESCE(bolas_longas_certas, 0)) AS bolas_longas_certas,
        SUM(CASE WHEN bolas_longas_certas IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_blong,
        SUM(COALESCE(cruzamentos_certos, 0)) AS cruzamentos_certos,
        SUM(COALESCE(dribles_certos, 0)) AS dribles_certos,
        SUM(COALESCE(dribles_tentados, 0)) AS dribles_tentados,
        SUM(CASE WHEN dribles_certos IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_drib,
        SUM(COALESCE(conducoes_progressivas, 0)) AS conducoes_progressivas,
        SUM(CASE WHEN conducoes_progressivas IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_cprog,
        SUM(COALESCE(progressao_total_m, 0)) AS progressao_total_m,
        SUM(CASE WHEN progressao_total_m IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_progm,
        SUM(COALESCE(acoes_com_bola, 0)) AS acoes_com_bola,
        SUM(CASE WHEN acoes_com_bola IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_acoes,
        SUM(COALESCE(perdas_posse, 0)) AS perdas_posse,
        SUM(COALESCE(desarmado, 0)) AS desarmado,
        SUM(COALESCE(total_desarmes, 0)) AS desarmes,
        SUM(CASE WHEN total_desarmes IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_des,
        SUM(COALESCE(desarmes_ganhos, 0)) AS desarmes_ganhos,
        SUM(CASE WHEN desarmes_ganhos IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_des_g,
        SUM(COALESCE(interceptacoes, 0)) AS interceptacoes,
        SUM(CASE WHEN interceptacoes IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_int,
        SUM(COALESCE(recuperacoes_bola, 0)) AS recuperacoes_bola,
        SUM(CASE WHEN recuperacoes_bola IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_recup,
        SUM(COALESCE(cortes, 0)) AS cortes,
        SUM(CASE WHEN cortes IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_cortes,
        SUM(COALESCE(bloqueios_defensivos, 0)) AS bloqueios,
        SUM(CASE WHEN bloqueios_defensivos IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_bloq,
        SUM(COALESCE(duelos_terrestres_ganhos, 0)) AS duelos_terrestres_ganhos,
        SUM(COALESCE(duelos_terrestres_perdidos, 0)) AS duelos_terrestres_perdidos,
        SUM(COALESCE(duelos_aereos_ganhos, 0)) AS duelos_aereos_ganhos,
        SUM(COALESCE(duelos_aereos_perdidos, 0)) AS duelos_aereos_perdidos,
        SUM(COALESCE(faltas_sofridas, 0)) AS faltas_sofridas,
        SUM(COALESCE(faltas_cometidas, 0)) AS faltas_cometidas,
        -- Físico avançado
        SUM(CASE WHEN distancia_percorrida_km IS NOT NULL AND distancia_percorrida_km > 0 THEN distancia_percorrida_km ELSE 0 END) AS sum_dist_km,
        SUM(CASE WHEN distancia_percorrida_km IS NOT NULL AND distancia_percorrida_km > 0 THEN minutos_jogados ELSE 0 END) AS min_com_dist,
        SUM(CASE WHEN distancia_alta_velocidade_km IS NOT NULL THEN distancia_alta_velocidade_km ELSE 0 END) AS sum_hsr_km,
        SUM(CASE WHEN distancia_alta_velocidade_km IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_com_hsr,
        SUM(CASE WHEN distancia_sprint_km IS NOT NULL THEN distancia_sprint_km ELSE 0 END) AS sum_sprint_km,
        SUM(CASE WHEN distancia_sprint_km IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_com_sprint_km,
        SUM(CASE WHEN corridas_alta_intensidade IS NOT NULL THEN corridas_alta_intensidade ELSE 0 END) AS sum_hi_runs,
        SUM(CASE WHEN corridas_alta_intensidade IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_com_hi_runs,
        SUM(CASE WHEN sprints IS NOT NULL THEN sprints ELSE 0 END) AS sum_sprints,
        SUM(CASE WHEN sprints IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_com_sprints,
        MAX(velocidade_maxima_kmh) AS vel_max_kmh,
        AVG(velocidade_media_kmh) AS vel_media_kmh,
        -- Goleiro
        SUM(COALESCE(defesas_goleiro, 0)) AS defesas_goleiro,
        SUM(COALESCE(defesas_dentro_area, 0)) AS defesas_dentro_area,
        SUM(COALESCE(gols_evitados, 0)) AS gols_evitados,
        SUM(CASE WHEN gols_evitados IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_gev,
        SUM(COALESCE(gols_sofridos, 0)) AS gols_sofridos,
        SUM(COALESCE(saidas_alto_seguras, 0)) AS saidas_alto_seguras,
        SUM(CASE WHEN saidas_alto_seguras IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_salt,
        SUM(COALESCE(socos_bola, 0)) AS socos_bola,
        SUM(COALESCE(acoes_goleiro_libero_certas, 0)) AS libero_certas,
        SUM(COALESCE(saidas_gol_certas, 0)) AS saidas_gol_certas,
        SUM(CASE WHEN acoes_goleiro_libero_certas IS NOT NULL OR saidas_gol_certas IS NOT NULL THEN minutos_jogados ELSE 0 END) AS min_lib
      FROM base
      GROUP BY id_jogador
    )
    SELECT
      a.* EXCLUDE (nome_jogador, clube),
      COALESCE(jog.nome_jogador, a.nome_jogador) AS nome_jogador,
      COALESCE(cl.clube, a.clube) AS clube,
      CAST(jog.data_nascimento AS VARCHAR) AS data_nascimento,
      jog.url_foto,
      cl.url_escudo
    FROM agg a
    LEFT JOIN {t_jog} jog ON jog.id_jogador = a.id_jogador
    LEFT JOIN {t_cl} cl ON cl.id_clube = a.id_clube
    """
    return db.query(sql, cache_key="talentos_agregado_v3")


def _classificar_tier(potencial: float, idade: float | None) -> dict[str, str]:
    if potencial >= 86:
        return {"codigo": "elite", "label": "Elite / Top-5 Ligas Europa", "cor": "#4ad7a0"}
    if potencial >= 78:
        return {"codigo": "internacional", "label": "Alto Potencial Internacional", "cor": "#ff762e"}
    if potencial >= 70:
        return {"codigo": "primeira", "label": "Protagonista 1ª Divisão", "cor": "#75bef5"}
    if potencial >= 60:
        return {"codigo": "rotacao", "label": "Rotação / Em Consolidação", "cor": "#bba0ff"}
    return {
        "codigo": "base",
        "label": "Promessa em Lapidação" if (idade is not None and idade <= 21) else "Composição de Elenco",
        "cor": "#98a7ba",
    }


def _arquetipo(pos: str, radar: list[dict[str, Any]]) -> str:
    mapa = {r["chave"]: r["valor"] for r in radar}
    if pos == "Atacante":
        if mapa.get("finalizacao", 0) >= 68 and mapa.get("criacao", 0) >= 65:
            return "Atacante Completo"
        if mapa.get("finalizacao", 0) >= 68:
            return "Finalizador Clínico"
        if mapa.get("progressao", 0) >= 68:
            return "Ponta Desequilibrante"
        if mapa.get("criacao", 0) >= 66:
            return "Segundo Atacante Criador"
        if mapa.get("fisico", 0) >= 68:
            return "Atacante de Profundidade"
        return "Atacante Móvel"
    if pos == "Meio-campista":
        if mapa.get("criacao", 0) >= 68 and mapa.get("construcao", 0) >= 64:
            return "Meia Armador"
        if mapa.get("defesa", 0) >= 68 and mapa.get("construcao", 0) >= 64:
            return "Volante Construtor"
        if mapa.get("fisico", 0) >= 66 and mapa.get("chegada", 0) >= 62:
            return "Box-to-Box Motor"
        if mapa.get("progressao", 0) >= 68:
            return "Meia Progressivo"
        if mapa.get("defesa", 0) >= 68:
            return "Volante Recuperador"
        return "Meio-campista Equilibrado"
    if pos == "Defensor":
        if mapa.get("saida", 0) >= 68 and mapa.get("progressao", 0) >= 64:
            return "Defensor Construtor"
        if mapa.get("desarmes", 0) >= 68 and mapa.get("duelos", 0) >= 65:
            return "Defensor Impositor"
        if mapa.get("leitura", 0) >= 68:
            return "Defensor de Cobertura"
        if mapa.get("fisico", 0) >= 68:
            return "Lateral / Zagueiro de Alta Intensidade"
        return "Defensor Consistente"
    if pos == "Goleiro":
        if mapa.get("gols_evitados", 0) >= 68:
            return "Shot-Stopper de Elite"
        if mapa.get("distribuicao", 0) >= 66 and mapa.get("libero", 0) >= 62:
            return "Goleiro Moderno / Líbero"
        if mapa.get("aereo", 0) >= 66:
            return "Goleiro Dominante na Área"
        return "Goleiro Seguro"
    return "Atleta Polivalente"


def _curva_prior_idade(idade: float | None, score_atual: float, teto: float, pos: str) -> list[dict[str, Any]]:
    """Curva paramétrica de fallback/prior para qualquer idade (jovens e veteranos 30–37+)."""
    if idade is None:
        return []
    pico = 27.5 if pos == "Goleiro" else 25.8
    idade_ini = max(16, int(math.floor(idade)))
    # Jovens: até 28-29a; Experientes (26+): sempre projeta os próximos 5 anos (ex: 31 -> 36, 33 -> 38)
    idade_fim = min(40, max(idade_ini + 5, 28))
    ano_atual = date.today().year
    pontos = []

    taxa_declinio = 0.55 if pos == "Goleiro" else 1.25
    for ag in range(idade_ini, idade_fim + 1):
        delta_anos = ag - idade_ini
        if delta_anos == 0:
            pontos.append({
                "idade": ag,
                "ano": ano_atual,
                "esperado": _r(score_atual, 1),
                "teto": _r(score_atual, 1),
                "conservador": _r(score_atual, 1),
                "atual": True,
                "n_pares": 0,
            })
            continue

        if idade_ini < pico and ag <= pico:
            denom = max(1.0, pico - idade_ini)
            prog = min(1.0, delta_anos / denom)
            curva = math.pow(prog, 0.78)
            esp = score_atual + (teto - score_atual) * curva
        elif idade_ini < pico:
            anos_pos = ag - pico
            declinio = max(0.0, anos_pos - 2.0) * taxa_declinio
            esp = max(40.0, teto - declinio)
        else:
            # Atleta já experiente (26+ / 30+ / 32+): platô até 29, declínio acelerando após 31
            esp = score_atual
            for y in range(idade_ini + 1, ag + 1):
                if y <= 29:
                    step = -0.15 if pos != "Goleiro" else 0.05
                elif y <= 31:
                    step = -0.85 if pos != "Goleiro" else -0.35
                elif y <= 34:
                    step = -1.45 if pos != "Goleiro" else -0.75
                else:
                    step = -2.10 if pos != "Goleiro" else -1.15
                esp = max(35.0, esp + step)

        margem = min(7.0, 1.35 * math.sqrt(delta_anos))
        pontos.append({
            "idade": ag,
            "ano": ano_atual + delta_anos,
            "esperado": _r(min(97.0, max(35.0, esp)), 1),
            "teto": _r(min(98.5, max(38.0, esp + margem)), 1),
            "conservador": _r(max(30.0, esp - margem * 0.95), 1),
            "atual": False,
            "n_pares": 0,
        })
    return pontos


def _construir_indice_talentos() -> dict[str, Any]:
    brutos = _carregar_agregado_sql()
    forca_ligas = analytics_contexto.obter_forca_ligas()
    atletas: list[dict[str, Any]] = []

    for row in brutos:
        mins = int(_num(row.get("minutos")))
        if mins <= 0:
            continue
        p90 = 90.0 / mins
        pos = row.get("posicao") or "Meio-campista"
        idade = _idade_atual(row.get("data_nascimento"), row.get("ultima_idade"))
        faixa = analytics_contexto.classificar_faixa_etaria(idade)
        papel = analytics_contexto.classificar_papel_modelo(mins)

        jogos = int(_num(row.get("jogos")))
        titular = int(_num(row.get("jogos_titular")))
        pct_titular = (titular / jogos * 100.0) if jogos > 0 else 0.0

        total_passes = _num(row.get("total_passes"))
        passes_certos = _num(row.get("passes_certos"))
        acerto_passe = (passes_certos / total_passes * 100.0) if total_passes > 0 else 0.0

        duelos_t_g = _num(row.get("duelos_terrestres_ganhos"))
        duelos_t_p = _num(row.get("duelos_terrestres_perdidos"))
        duelos_a_g = _num(row.get("duelos_aereos_ganhos"))
        duelos_a_p = _num(row.get("duelos_aereos_perdidos"))
        duelos_tot = duelos_t_g + duelos_t_p + duelos_a_g + duelos_a_p
        pct_duelos = ((duelos_t_g + duelos_a_g) / duelos_tot * 100.0) if duelos_tot > 0 else 0.0

        # Físico avançado
        min_dist = _num(row.get("min_com_dist"))
        dist_p90 = (_num(row.get("sum_dist_km")) * 90.0 / min_dist) if min_dist >= 45 else None
        min_hsr = _num(row.get("min_com_hsr"))
        hsr_p90 = (_num(row.get("sum_hsr_km")) * 90.0 / min_hsr) if min_hsr >= 45 else None
        min_spk = _num(row.get("min_com_sprint_km"))
        sprint_km_p90 = (_num(row.get("sum_sprint_km")) * 90.0 / min_spk) if min_spk >= 45 else None
        min_hi = _num(row.get("min_com_hi_runs"))
        hi_runs_p90 = (_num(row.get("sum_hi_runs")) * 90.0 / min_hi) if min_hi >= 45 else None
        min_spr = _num(row.get("min_com_sprints"))
        sprints_p90 = (_num(row.get("sum_sprints")) * 90.0 / min_spr) if min_spr >= 45 else None
        vel_max = row.get("vel_max_kmh")
        vel_max_f = float(vel_max) if vel_max is not None else None
        vel_med = row.get("vel_media_kmh")
        vel_med_f = float(vel_med) if vel_med is not None else None

        r1 = row.get("rating_primeira_metade")
        r2 = row.get("rating_segunda_metade")
        delta_rating = round(float(r2) - float(r1), 2) if (r1 is not None and r2 is not None and jogos >= 4) else 0.0
        if jogos < 4:
            tendencia = "Amostra inicial"
        elif delta_rating >= 0.12:
            tendencia = "Em ascensão"
        elif delta_rating <= -0.12:
            tendencia = "Em ajuste"
        else:
            tendencia = "Consistente"

        # Métricas ofensivas & eficiência de xG (nível Brighton / Liverpool / Benfica)
        gols = int(_num(row.get("gols")))
        gols_pen = int(_num(row.get("gols_penalti")))
        pen_perd = int(_num(row.get("penaltis_perdidos")))
        npg = max(0, gols - gols_pen)
        assist = int(_num(row.get("assistencias")))
        xg = _num(row.get("xg"))
        xgot = _num(row.get("xgot"))
        xa = _num(row.get("xa"))
        min_xg = _num(row.get("min_xg"))
        min_xgot = _num(row.get("min_xgot"))
        min_xa = _num(row.get("min_xa"))

        npxg = max(0.0, xg - 0.76 * (gols_pen + pen_perd))
        xg_diff = (gols - xg) if min_xg >= 90 else None
        xg_efic = (gols / xg) if (min_xg >= 90 and xg >= 0.8) else None
        xg_efic_pct = ((gols - xg) / xg * 100.0) if (min_xg >= 90 and xg >= 0.8) else None
        xgot_diff = (xgot - xg) if (min_xgot >= 90 and min_xg >= 90 and xg > 0) else None
        xa_diff = (assist - xa) if min_xa >= 90 else None

        fins_tot = _num(row.get("finalizacoes"))
        xg_por_chute = (xg / fins_tot) if (fins_tot >= 5 and min_xg >= 90) else None
        conv_pct = (gols / fins_tot * 100.0) if fins_tot >= 5 else None

        # Progressão, Retenção de Bola & Intensidade Defensiva
        cprog = _num(row.get("conducoes_progressivas"))
        ptf = _num(row.get("passes_terco_final_certos"))
        pprof = _num(row.get("passes_profundidade_certos"))
        acoes_prog = cprog + ptf + pprof

        perdas = _num(row.get("perdas_posse"))
        desarmado = _num(row.get("desarmado"))
        retencao_den = passes_certos + perdas + desarmado
        retencao_pct = (passes_certos / retencao_den * 100.0) if retencao_den >= 40 else None

        des_tot = _num(row.get("desarmes"))
        des_g = _num(row.get("desarmes_ganhos"))
        interc = _num(row.get("interceptacoes"))
        recup = _num(row.get("recuperacoes_bola"))
        acoes_def = des_g + interc + recup
        efic_desarme = (des_g / des_tot * 100.0) if des_tot >= 10 else None

        drib_tent = _num(row.get("dribles_tentados"))
        drib_cert = _num(row.get("dribles_certos"))
        efic_drible = (drib_cert / drib_tent * 100.0) if drib_tent >= 10 else None

        defesas_tot = _num(row.get("defesas_goleiro"))
        gols_sof_tot = _num(row.get("gols_sofridos"))
        chutes_enfrentados = defesas_tot + gols_sof_tot
        save_pct = (defesas_tot / chutes_enfrentados * 100.0) if chutes_enfrentados >= 15 else None

        id_camp = int(row["id_campeonato"]) if row.get("id_campeonato") is not None else None
        div = int(_num(row.get("divisao"), 1))
        forca_liga_atual = analytics_contexto.forca_liga_ajustada(id_camp, div)
        liga_meta = forca_ligas.get(id_camp) if id_camp else None

        atleta = {
            "id_jogador": int(row["id_jogador"]),
            "nome_jogador": row.get("nome_jogador") or f"Atleta {row['id_jogador']}",
            "url_foto": db.img_jogador(row["id_jogador"], row.get("url_foto")),
            "id_clube": int(row["id_clube"]) if row.get("id_clube") is not None else None,
            "clube": row.get("clube"),
            "url_escudo": db.img_clube(row.get("id_clube"), row.get("url_escudo")),
            "id_campeonato": id_camp,
            "campeonato": row.get("campeonato"),
            "url_liga": db.img_liga(id_camp),
            "pais_liga": row.get("pais_liga") or (liga_meta.get("pais") if liga_meta else None),
            "divisao": div,
            "forca_liga": forca_liga_atual,
            "ultima_temporada": row.get("ultima_temporada"),
            "temporadas": sorted([str(t) for t in (row.get("temporadas") or []) if t], reverse=True),
            "campeonatos_ids": [int(c) for c in (row.get("campeonatos_ids") or []) if c is not None],
            "clubes_ids": [int(c) for c in (row.get("clubes_ids") or []) if c is not None],
            "posicao": pos,
            "nacionalidade": row.get("nacionalidade"),
            "data_nascimento": row.get("data_nascimento"),
            "idade": idade,
            "faixa_etaria": faixa,
            "papel_modelo": papel,
            "em_treino": papel["em_treino"],
            "altura_cm": int(row["altura_cm"]) if row.get("altura_cm") is not None else None,
            "valor_mercado": int(row["valor_mercado"]) if row.get("valor_mercado") is not None else None,
            "moeda_mercado": row.get("moeda_mercado") or "EUR",
            "jogos": jogos,
            "jogos_titular": titular,
            "pct_titular": _r(pct_titular, 1),
            "minutos": mins,
            "rating": _r(row.get("rating_medio"), 2),
            "rating_max": _r(row.get("rating_max"), 2),
            "delta_rating": delta_rating,
            "tendencia": tendencia,
            # Totais
            "gols": gols,
            "npg": npg,
            "gols_penalti": gols_pen,
            "assistencias": assist,
            "ga": gols + assist,
            "xg": _r(xg, 2),
            "npxg": _r(npxg, 2),
            "xgot": _r(xgot, 2),
            "xa": _r(xa, 2),
            "finalizacoes": int(fins_tot),
            "finalizacoes_no_gol": int(_num(row.get("finalizacoes_no_gol"))),
            "passes_decisivos": int(_num(row.get("passes_decisivos"))),
            "grandes_chances_criadas": int(_num(row.get("grandes_chances_criadas"))),
            "grandes_chances_perdidas": int(_num(row.get("grandes_chances_perdidas"))),
            "dribles_certos": int(drib_cert),
            "conducoes_progressivas": int(cprog),
            "desarmes": int(des_tot),
            "desarmes_ganhos": int(des_g),
            "interceptacoes": int(interc),
            "recuperacoes_bola": int(recup),
            "cortes": int(_num(row.get("cortes"))),
            "defesas_goleiro": int(defesas_tot),
            "gols_evitados": _r(_num(row.get("gols_evitados")), 2),
            "gols_sofridos": int(gols_sof_tot),
            # Métricas avançadas profissionais (Brighton / Liverpool / Benfica)
            "avancadas": {
                "xg_diff": _r(xg_diff, 2) if xg_diff is not None else None,
                "xg_eficiencia": _r(xg_efic, 2) if xg_efic is not None else None,
                "xg_eficiencia_pct": _r(xg_efic_pct, 1) if xg_efic_pct is not None else None,
                "xgot_diff": _r(xgot_diff, 2) if xgot_diff is not None else None,
                "xg_por_chute": _r(xg_por_chute, 3) if xg_por_chute is not None else None,
                "taxa_conversao_pct": _r(conv_pct, 1) if conv_pct is not None else None,
                "xa_diff": _r(xa_diff, 2) if xa_diff is not None else None,
                "retencao_posse_pct": _r(retencao_pct, 1) if retencao_pct is not None else None,
                "eficiencia_desarme_pct": _r(efic_desarme, 1) if efic_desarme is not None else None,
                "eficiencia_drible_pct": _r(efic_drible, 1) if efic_drible is not None else None,
                "save_pct": _r(save_pct, 1) if save_pct is not None else None,
            },
            # Por 90 min
            "p90": {
                "gols": _r(gols * p90, 2),
                "npg": _r(npg * p90, 2),
                "xg": _r(xg * p90, 2),
                "npxg": _r(npxg * p90, 2),
                "xg_diff": _r(xg_diff * p90, 2) if xg_diff is not None else None,
                "assistencias": _r(assist * p90, 2),
                "xa": _r(xa * p90, 2),
                "ga": _r((gols + assist) * p90, 2),
                "xga": _r((xg + xa) * p90, 2),
                "npxg_xa": _r((npxg + xa) * p90, 2),
                "finalizacoes": _r(fins_tot * p90, 2),
                "finalizacoes_no_gol": _r(_num(row.get("finalizacoes_no_gol")) * p90, 2),
                "passes_decisivos": _r(_num(row.get("passes_decisivos")) * p90, 2),
                "grandes_chances_criadas": _r(_num(row.get("grandes_chances_criadas")) * p90, 2),
                "passes_certos": _r(passes_certos * p90, 1),
                "acerto_passe_pct": _r(acerto_passe, 1),
                "passes_campo_adv": _r(_num(row.get("passes_campo_adv_certos")) * p90, 1),
                "passes_terco_final": _r(ptf * p90, 1),
                "bolas_longas_certas": _r(_num(row.get("bolas_longas_certas")) * p90, 2),
                "cruzamentos_certos": _r(_num(row.get("cruzamentos_certos")) * p90, 2),
                "dribles_certos": _r(drib_cert * p90, 2),
                "conducoes_progressivas": _r(cprog * p90, 2),
                "acoes_progressivas": _r(acoes_prog * p90, 2),
                "progressao_m": _r(_num(row.get("progressao_total_m")) * p90, 1),
                "acoes_com_bola": _r(_num(row.get("acoes_com_bola")) * p90, 1),
                "desarmes": _r(des_tot * p90, 2),
                "desarmes_ganhos": _r(des_g * p90, 2),
                "interceptacoes": _r(interc * p90, 2),
                "recuperacoes_bola": _r(recup * p90, 2),
                "acoes_defensivas": _r(acoes_def * p90, 2),
                "cortes": _r(_num(row.get("cortes")) * p90, 2),
                "bloqueios": _r(_num(row.get("bloqueios")) * p90, 2),
                "duelos_ganhos": _r((duelos_t_g + duelos_a_g) * p90, 2),
                "duelos_aereos_ganhos": _r(duelos_a_g * p90, 2),
                "pct_duelos": _r(pct_duelos, 1),
                "distancia_km": _r(dist_p90, 2) if dist_p90 is not None else None,
                "hsr_km": _r(hsr_p90, 2) if hsr_p90 is not None else None,
                "sprint_km": _r(sprint_km_p90, 2) if sprint_km_p90 is not None else None,
                "corridas_alta_int": _r(hi_runs_p90, 1) if hi_runs_p90 is not None else None,
                "sprints": _r(sprints_p90, 1) if sprints_p90 is not None else None,
                "vel_max_kmh": _r(vel_max_f, 1) if vel_max_f is not None else None,
                "vel_media_kmh": _r(vel_med_f, 2) if vel_med_f is not None else None,
                "defesas": _r(defesas_tot * p90, 2),
                "defesas_dentro_area": _r(_num(row.get("defesas_dentro_area")) * p90, 2),
                "gols_evitados": _r(_num(row.get("gols_evitados")) * p90, 2),
                "gols_sofridos": _r(gols_sof_tot * p90, 2),
                "saidas_alto": _r(_num(row.get("saidas_alto_seguras")) * p90, 2),
                "libero": _r((_num(row.get("libero_certas")) + _num(row.get("saidas_gol_certas"))) * p90, 2),
            },
        }

        def _rate_valid(val_key: str, min_key: str, min_req: int = 90) -> tuple[float | None, int]:
            vm = int(_num(row.get(min_key)))
            if vm < min_req:
                return None, 0
            return _num(row.get(val_key)) * 90.0 / vm, vm

        metricas_radar: dict[str, tuple[float | None, int]] = {
            "rating": (float(row["rating_medio"]) if row.get("rating_medio") is not None else None, mins),
            "gols": (gols * p90, mins),
            "xg": _rate_valid("xg", "min_xg"),
            "fin": (fins_tot * p90, mins),
            "fin_gol": (_num(row.get("finalizacoes_no_gol")) * p90, mins),
            "conv": ((gols / fins_tot * 100.0) if fins_tot >= 10 else None, int(fins_tot * 30)),
            "assist": (assist * p90, mins),
            "xa": _rate_valid("xa", "min_xa"),
            "kp": _rate_valid("passes_decisivos", "min_kp"),
            "gcc": _rate_valid("grandes_chances_criadas", "min_gcc"),
            "drib_c": _rate_valid("dribles_certos", "min_drib"),
            "drib_pct": ((drib_cert / drib_tent * 100.0) if drib_tent >= 15 else None, int(drib_tent * 25)),
            "cprog": _rate_valid("conducoes_progressivas", "min_cprog"),
            "progm": _rate_valid("progressao_total_m", "min_progm"),
            "passes_c": (passes_certos * p90, mins),
            "passe_pct": (acerto_passe if total_passes >= 50 else None, mins),
            "pca": _rate_valid("passes_campo_adv_certos", "min_pca"),
            "blong": _rate_valid("bolas_longas_certas", "min_blong"),
            "acoes": _rate_valid("acoes_com_bola", "min_acoes"),
            "des": _rate_valid("desarmes", "min_des"),
            "des_g": _rate_valid("desarmes_ganhos", "min_des_g"),
            "interc": _rate_valid("interceptacoes", "min_int"),
            "recup": _rate_valid("recuperacoes_bola", "min_recup"),
            "cortes": _rate_valid("cortes", "min_cortes"),
            "bloq": _rate_valid("bloqueios", "min_bloq"),
            "duel_g": ((duelos_t_g + duelos_a_g) * p90, mins),
            "duel_a": (duelos_a_g * p90, mins),
            "duel_pct": (pct_duelos if duelos_tot >= 30 else None, mins),
            "dist": (dist_p90, int(min_dist)) if dist_p90 is not None else (None, 0),
            "spr": (sprints_p90, int(min_spr)) if sprints_p90 is not None else (None, 0),
            "vel": (vel_max_f, int(min_dist or min_spr or mins)) if vel_max_f is not None else (None, 0),
            "defesas": (defesas_tot * p90, mins),
            "def_area": (_num(row.get("defesas_dentro_area")) * p90, mins),
            "save_pct": (save_pct if chutes_enfrentados >= 25 else None, mins),
            "gev": _rate_valid("gols_evitados", "min_gev"),
            "gsof_inv": (-gols_sof_tot * p90, mins),
            "salt": _rate_valid("saidas_alto_seguras", "min_salt"),
            "lib": (
                ((_num(row.get("libero_certas")) + _num(row.get("saidas_gol_certas"))) * 90.0 / _num(row.get("min_lib")), int(_num(row.get("min_lib"))))
                if _num(row.get("min_lib")) >= 90
                else (None, 0)
            ),
        }

        atleta["_m"] = metricas_radar
        atletas.append(atleta)

    # =========================================================================
    # MOTOR RIGOROSO DE PERCENTIS / SCORES DE RADAR POR POSIÇÃO
    # Calibrado estritamente na base de TREINO (>= 900 minutos profissionais)
    # =========================================================================
    K_PRIOR_MIN = 1500.0
    MIN_POOL_REF = analytics_contexto.MIN_MINUTOS_TREINO  # 900 min
    MIN_AXIS_REF = 1200

    por_pos: dict[str, list[dict[str, Any]]] = {}
    for a in atletas:
        por_pos.setdefault(a["posicao"], []).append(a)

    for pos, grupo in por_pos.items():
        if pos == "Atacante":
            eixos_def = [
                ("finalizacao", "Finalização", [("gols", 0.35), ("xg", 0.30), ("fin_gol", 0.20), ("conv", 0.15)]),
                ("criacao", "Criação", [("assist", 0.28), ("xa", 0.28), ("kp", 0.24), ("gcc", 0.20)]),
                ("progressao", "Progressão", [("drib_c", 0.32), ("drib_pct", 0.13), ("cprog", 0.30), ("progm", 0.25)]),
                ("participacao", "Participação", [("passes_c", 0.28), ("passe_pct", 0.22), ("pca", 0.25), ("acoes", 0.25)]),
                ("fisico", "Intensidade Física", [("dist", 0.45), ("spr", 0.35), ("vel", 0.20)]),
                ("defesa", "Pressão Defensiva", [("recup", 0.35), ("des_g", 0.30), ("duel_g", 0.20), ("duel_pct", 0.15)]),
            ]
            pesos = {"finalizacao": 0.30, "criacao": 0.22, "progressao": 0.20, "participacao": 0.12, "fisico": 0.10, "defesa": 0.06}
        elif pos == "Meio-campista":
            eixos_def = [
                ("criacao", "Criação", [("kp", 0.25), ("xa", 0.30), ("gcc", 0.20), ("assist", 0.25)]),
                ("construcao", "Construção", [("passes_c", 0.32), ("passe_pct", 0.28), ("pca", 0.25), ("blong", 0.15)]),
                ("progressao", "Progressão", [("cprog", 0.30), ("drib_c", 0.30), ("drib_pct", 0.15), ("progm", 0.25)]),
                ("chegada", "Chegada Ofensiva", [("gols", 0.35), ("xg", 0.35), ("fin", 0.15), ("fin_gol", 0.15)]),
                ("defesa", "Recuperação & Defesa", [("des_g", 0.30), ("interc", 0.30), ("recup", 0.25), ("duel_pct", 0.15)]),
                ("fisico", "Motor Físico", [("dist", 0.50), ("spr", 0.30), ("vel", 0.20)]),
            ]
            pesos = {"criacao": 0.22, "construcao": 0.22, "progressao": 0.18, "chegada": 0.12, "defesa": 0.16, "fisico": 0.10}
        elif pos == "Defensor":
            eixos_def = [
                ("desarmes", "Desarmes & Cortes", [("des_g", 0.40), ("cortes", 0.30), ("bloq", 0.30)]),
                ("leitura", "Antecipação", [("interc", 0.55), ("recup", 0.45)]),
                ("duelos", "Duelos", [("duel_g", 0.35), ("duel_a", 0.35), ("duel_pct", 0.30)]),
                ("saida", "Saída de Bola", [("passes_c", 0.32), ("passe_pct", 0.33), ("blong", 0.35)]),
                ("progressao", "Progressão", [("cprog", 0.35), ("progm", 0.35), ("pca", 0.30)]),
                ("fisico", "Capacidade Física", [("dist", 0.45), ("spr", 0.30), ("vel", 0.25)]),
            ]
            pesos = {"desarmes": 0.24, "leitura": 0.18, "duelos": 0.20, "saida": 0.18, "progressao": 0.10, "fisico": 0.10}
        else:  # Goleiro
            eixos_def = [
                ("defesas", "Defesas", [("defesas", 0.35), ("def_area", 0.35), ("save_pct", 0.30)]),
                ("gols_evitados", "Gols Evitados", [("gev", 1.0)]),
                ("aereo", "Domínio Aéreo", [("salt", 1.0)]),
                ("libero", "Goleiro-Líbero", [("lib", 1.0)]),
                ("distribuicao", "Distribuição", [("passes_c", 0.30), ("blong", 0.35), ("passe_pct", 0.35)]),
                ("consistencia", "Consistência", [("rating", 0.55), ("gsof_inv", 0.45)]),
            ]
            pesos = {"defesas": 0.22, "gols_evitados": 0.28, "aereo": 0.12, "libero": 0.10, "distribuicao": 0.13, "consistencia": 0.15}

        todas_chaves_m = {"rating"}
        for _, _, comps in eixos_def:
            for mk, _ in comps:
                todas_chaves_m.add(mk)

        ref_stats: dict[str, tuple[float, float]] = {}
        for mk in todas_chaves_m:
            pool_vals = [
                a["_m"][mk][0]
                for a in grupo
                if a["em_treino"] and a["_m"][mk][0] is not None and a["_m"][mk][1] >= MIN_POOL_REF
            ]
            if len(pool_vals) < 12:
                pool_vals = [
                    a["_m"][mk][0]
                    for a in grupo
                    if a["em_treino"] and a["_m"][mk][0] is not None and a["_m"][mk][1] >= 270
                ]
            if len(pool_vals) < 5:
                pool_vals = [a["_m"][mk][0] for a in grupo if a["_m"][mk][0] is not None]
            if not pool_vals:
                ref_stats[mk] = (0.0, 1.0)
                continue
            mu = sum(pool_vals) / len(pool_vals)
            var = sum((x - mu) ** 2 for x in pool_vals) / max(1, len(pool_vals) - 1)
            sd = math.sqrt(var) if var > 1e-9 else 1.0
            ref_stats[mk] = (mu, sd)

        mu_rat, sd_rat = ref_stats["rating"]
        pct_rating: dict[int, float] = {}
        for a in grupo:
            val_r, vmin_r = a["_m"]["rating"]
            if val_r is None or vmin_r <= 0:
                pct_rating[a["id_jogador"]] = 50.0
            else:
                z_r = max(-3.5, min(4.5, (val_r - mu_rat) / sd_rat))
                z_r_shrunk = z_r * (vmin_r / (vmin_r + K_PRIOR_MIN))
                pct_rating[a["id_jogador"]] = _z_para_escala_rigorosa(z_r_shrunk)

        pct_por_eixo: dict[str, dict[int, float]] = {}
        for chave, _, comps in eixos_def:
            raw_por_id: dict[int, float | None] = {}
            shrunk_por_id: dict[int, float | None] = {}
            min_eixo_por_id: dict[int, float] = {}

            for a in grupo:
                jid = a["id_jogador"]
                num_raw = 0.0
                num_shr = 0.0
                den = 0.0
                min_pond = 0.0
                for mk, w in comps:
                    val, vmin = a["_m"][mk]
                    if val is None or vmin <= 0:
                        continue
                    mu, sd = ref_stats[mk]
                    z_raw = max(-3.5, min(4.5, (val - mu) / sd))
                    z_shr = z_raw * (vmin / (vmin + K_PRIOR_MIN))
                    num_raw += z_raw * w
                    num_shr += z_shr * w
                    min_pond += vmin * w
                    den += w
                if den > 0:
                    raw_por_id[jid] = num_raw / den
                    shrunk_por_id[jid] = num_shr / den
                    min_eixo_por_id[jid] = min_pond / den
                else:
                    raw_por_id[jid] = None
                    shrunk_por_id[jid] = None
                    min_eixo_por_id[jid] = 0.0

            ref_eixo = [
                raw_por_id[a["id_jogador"]]
                for a in grupo
                if a["em_treino"] and raw_por_id[a["id_jogador"]] is not None and min_eixo_por_id[a["id_jogador"]] >= MIN_AXIS_REF
            ]
            if len(ref_eixo) < 12:
                ref_eixo = [
                    raw_por_id[a["id_jogador"]]
                    for a in grupo
                    if a["em_treino"] and raw_por_id[a["id_jogador"]] is not None and min_eixo_por_id[a["id_jogador"]] >= 360
                ]
            if len(ref_eixo) < 5:
                ref_eixo = [v for v in raw_por_id.values() if v is not None]

            if ref_eixo:
                mu_ax = sum(ref_eixo) / len(ref_eixo)
                var_ax = sum((x - mu_ax) ** 2 for x in ref_eixo) / max(1, len(ref_eixo) - 1)
                sd_ax = math.sqrt(var_ax) if var_ax > 1e-9 else 1.0
            else:
                mu_ax, sd_ax = 0.0, 1.0

            scores_eixo: dict[int, float] = {}
            for a in grupo:
                jid = a["id_jogador"]
                val_shr = shrunk_por_id[jid]
                if val_shr is None:
                    scores_eixo[jid] = 50.0
                else:
                    z_ax = (val_shr - mu_ax) / sd_ax
                    scores_eixo[jid] = _z_para_escala_rigorosa(z_ax)
            pct_por_eixo[chave] = scores_eixo

        for a in grupo:
            jid = a["id_jogador"]
            radar = [
                {"chave": chave, "label": label, "valor": pct_por_eixo[chave][jid]}
                for chave, label, _ in eixos_def
            ]
            media_pilares = sum(r["valor"] * pesos[r["chave"]] for r in radar)
            pr = pct_rating[jid]

            confianca = min(1.0, math.sqrt(a["minutos"] / float(MIN_POOL_REF)))
            bonus_titular = (a["pct_titular"] / 100.0) * 6.0

            # Ajuste contextual leve pela força da liga atual (evita inflar ligas muito fracas)
            ajuste_liga = (a["forca_liga"] - 76.0) * 0.16

            score_bruto = 0.56 * media_pilares + 0.36 * pr + 0.08 * min(100.0, 45.0 + bonus_titular * 8.0) + ajuste_liga
            score_atual = 50.0 + (score_bruto - 50.0) * (0.45 + 0.55 * confianca)
            score_atual = _r(min(97.0, max(25.0, score_atual)), 1)

            # Projeção base conservadora (sobrescrita pela curva empírica de pares ±1 ano no dossiê)
            idade = a["idade"]
            pico = 27.5 if pos == "Goleiro" else 25.8
            if idade is not None and idade < pico:
                anos_runway = pico - idade
                fator_base = min(16.0, anos_runway * 2.05)  # levemente conservador
                bonus_jovem_titular = (2.4 if (idade <= 21 and a["minutos"] >= 450 and a["divisao"] == 1) else
                                       1.2 if (idade <= 25 and a["minutos"] >= 900 and a["divisao"] == 1) else 0.0)
                bonus_evolucao = max(-2.5, min(3.2, a["delta_rating"] * 9.0))
                pct_fis = next((r["valor"] for r in radar if r["chave"] == "fisico"), 50.0)
                bonus_fisico = 2.0 if pct_fis >= 70 else (0.8 if pct_fis >= 58 else 0.0)
                ganho = (fator_base + bonus_jovem_titular + bonus_evolucao + bonus_fisico) * (0.42 + 0.58 * confianca)
                teto = min(97.5, max(score_atual, score_atual + ganho))
            else:
                teto = score_atual

            teto = _r(teto, 1)
            margem_evolucao = _r(max(0.0, teto - score_atual), 1)
            tier = _classificar_tier(teto, idade)

            ordenados_radar = sorted(radar, key=lambda x: x["valor"], reverse=True)
            fortes = [r["label"] for r in ordenados_radar[:3] if r["valor"] >= 64]
            evoluir = [r["label"] for r in reversed(ordenados_radar) if r["valor"] < 45][:2]

            a.pop("_m", None)
            a["radar"] = radar
            a["score_atual"] = score_atual
            a["potencial"] = teto
            a["margem_evolucao"] = margem_evolucao
            a["confianca_amostra"] = _r(confianca * 100.0, 0)
            a["tier"] = tier
            a["arquetipo"] = _arquetipo(pos, radar)
            a["pontos_fortes"] = fortes
            a["pontos_evoluir"] = evoluir
            a["curva_projecao"] = _curva_prior_idade(idade, score_atual, teto, pos)

    mapa_por_id = {a["id_jogador"]: a for a in atletas}
    return {"lista": atletas, "por_id": mapa_por_id}


def obter_indice_talentos() -> dict[str, Any]:
    return db.cached_compute("indice_talentos_v3", _construir_indice_talentos, persist_disk=False)


# =============================================================================
# 2. MOTOR DE PARES HISTÓRICOS NA MESMA IDADE (±1 ANO) & PROJEÇÃO EMPÍRICA
# =============================================================================

_FEAT_CHAVES_POS: dict[str, list[tuple[str, float]]] = {
    "Atacante": [
        ("rating", 1.35), ("gols_p90", 1.30), ("xg_p90", 1.25), ("assist_p90", 0.90),
        ("xa_p90", 0.90), ("kp_p90", 0.85), ("fin_p90", 0.95), ("drib_p90", 0.90),
        ("passes_p90", 0.65), ("passe_pct", 0.60), ("des_int_p90", 0.50),
    ],
    "Meio-campista": [
        ("rating", 1.35), ("kp_p90", 1.10), ("xa_p90", 1.05), ("assist_p90", 0.85),
        ("gols_p90", 0.85), ("xg_p90", 0.85), ("passes_p90", 1.20), ("passe_pct", 1.05),
        ("drib_p90", 0.90), ("des_int_p90", 1.10), ("recup_p90", 1.00),
    ],
    "Defensor": [
        ("rating", 1.35), ("des_int_p90", 1.30), ("recup_p90", 1.10), ("cortes_p90", 1.15),
        ("duel_g_p90", 1.15), ("duel_pct", 1.00), ("passes_p90", 1.10), ("passe_pct", 1.05),
        ("kp_p90", 0.65), ("drib_p90", 0.65), ("gols_p90", 0.50),
    ],
    "Goleiro": [
        ("rating", 1.45), ("defesas_p90", 1.25), ("gev_p90", 1.35), ("gsof_p90", 1.15),
        ("passes_p90", 0.95), ("passe_pct", 0.95),
    ],
}


def _construir_painel_idades() -> dict[str, Any]:
    """Constrói o painel histórico compacto `(id_jogador, idade_ano)` para matching estrito ±1 ano."""
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    indice = obter_indice_talentos()["por_id"]
    forca_ligas = analytics_contexto.obter_forca_ligas()

    sql = f"""
        SELECT
          ej.id_jogador,
          CAST(FLOOR(ej.idade_na_partida) AS BIGINT) AS idade_ano,
          list(ej.temporada ORDER BY ej.data_partida DESC)[1] AS temporada,
          list(j.id_campeonato ORDER BY ej.data_partida DESC) FILTER (WHERE j.id_campeonato IS NOT NULL)[1] AS id_campeonato,
          list(ej.campeonato ORDER BY ej.data_partida DESC) FILTER (WHERE ej.campeonato IS NOT NULL)[1] AS campeonato,
          list(j.pais ORDER BY ej.data_partida DESC) FILTER (WHERE j.pais IS NOT NULL)[1] AS pais_liga,
          list(COALESCE(j.divisao, 1) ORDER BY ej.data_partida DESC)[1] AS divisao,
          list(ej.id_clube ORDER BY ej.data_partida DESC) FILTER (WHERE ej.id_clube IS NOT NULL)[1] AS id_clube,
          list(ej.clube ORDER BY ej.data_partida DESC) FILTER (WHERE ej.clube IS NOT NULL)[1] AS clube,
          list(ej.posicao ORDER BY ej.data_partida DESC) FILTER (WHERE ej.posicao IS NOT NULL)[1] AS posicao,
          COUNT(*) AS jogos,
          SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
          AVG(ej.rating) AS rating,
          SUM(COALESCE(ej.gols, 0)) AS gols,
          SUM(COALESCE(ej.xg, 0)) AS xg,
          SUM(CASE WHEN ej.xg IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_xg,
          SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
          SUM(COALESCE(ej.xa, 0)) AS xa,
          SUM(CASE WHEN ej.xa IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_xa,
          SUM(COALESCE(ej.passes_decisivos, 0)) AS kp,
          SUM(COALESCE(ej.total_finalizacoes, 0)) AS fin,
          SUM(COALESCE(ej.dribles_certos, 0)) AS drib,
          SUM(COALESCE(ej.passes_certos, 0)) AS passes_c,
          SUM(COALESCE(ej.total_passes, 0)) AS total_passes,
          SUM(COALESCE(ej.desarmes_ganhos, 0) + COALESCE(ej.interceptacoes, 0)) AS des_int,
          SUM(COALESCE(ej.recuperacoes_bola, 0)) AS recup,
          SUM(COALESCE(ej.cortes, 0)) AS cortes,
          SUM(COALESCE(ej.duelos_terrestres_ganhos, 0) + COALESCE(ej.duelos_aereos_ganhos, 0)) AS duel_g,
          SUM(COALESCE(ej.duelos_terrestres_perdidos, 0) + COALESCE(ej.duelos_aereos_perdidos, 0)) AS duel_p,
          SUM(COALESCE(ej.defesas_goleiro, 0)) AS defesas,
          SUM(COALESCE(ej.gols_evitados, 0)) AS gev,
          SUM(COALESCE(ej.gols_sofridos, 0)) AS gsof
        FROM {t_ej} ej
        LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        WHERE ej.id_jogador IS NOT NULL
          AND ej.idade_na_partida IS NOT NULL
          AND ej.idade_na_partida BETWEEN 15 AND 44
          AND COALESCE(ej.minutos_jogados, 0) > 0
        GROUP BY 1, 2
        HAVING SUM(COALESCE(ej.minutos_jogados, 0)) >= 180
    """
    rows = db.query(sql, cache_key="painel_idades_v1")

    snaps: list[dict[str, Any]] = []
    for r in rows:
        jid = int(r["id_jogador"])
        mins = int(_num(r.get("minutos")))
        if mins < 180:
            continue
        p90 = 90.0 / mins
        pos = r.get("posicao") or (indice.get(jid, {}).get("posicao")) or "Meio-campista"
        idade_ano = int(r["idade_ano"])
        cid = int(r["id_campeonato"]) if r.get("id_campeonato") is not None else None
        div = int(_num(r.get("divisao"), 1))
        forca_liga = analytics_contexto.forca_liga_ajustada(cid, div)
        liga_meta = forca_ligas.get(cid) if cid else None

        tot_p = _num(r.get("total_passes"))
        p_c = _num(r.get("passes_c"))
        passe_pct = (p_c / tot_p * 100.0) if tot_p >= 30 else 75.0
        dg = _num(r.get("duel_g"))
        dp = _num(r.get("duel_p"))
        duel_pct = (dg / (dg + dp) * 100.0) if (dg + dp) >= 15 else 50.0

        min_xg = _num(r.get("min_xg"))
        min_xa = _num(r.get("min_xa"))
        xg_p90 = (_num(r.get("xg")) * 90.0 / min_xg) if min_xg >= 90 else (_num(r.get("gols")) * p90 * 0.85)
        xa_p90 = (_num(r.get("xa")) * 90.0 / min_xa) if min_xa >= 90 else (_num(r.get("assistencias")) * p90 * 0.85)
        rat = float(r["rating"]) if r.get("rating") is not None else 6.75

        perfil_p = indice.get(jid)
        em_treino = bool(perfil_p["em_treino"]) if perfil_p else (mins >= analytics_contexto.MIN_MINUTOS_TREINO)

        feats = {
            "rating": rat,
            "gols_p90": _num(r.get("gols")) * p90,
            "xg_p90": xg_p90,
            "assist_p90": _num(r.get("assistencias")) * p90,
            "xa_p90": xa_p90,
            "kp_p90": _num(r.get("kp")) * p90,
            "fin_p90": _num(r.get("fin")) * p90,
            "drib_p90": _num(r.get("drib")) * p90,
            "passes_p90": p_c * p90,
            "passe_pct": passe_pct,
            "des_int_p90": _num(r.get("des_int")) * p90,
            "recup_p90": _num(r.get("recup")) * p90,
            "cortes_p90": _num(r.get("cortes")) * p90,
            "duel_g_p90": dg * p90,
            "duel_pct": duel_pct,
            "defesas_p90": _num(r.get("defesas")) * p90,
            "gev_p90": _num(r.get("gev")) * p90,
            "gsof_p90": _num(r.get("gsof")) * p90,
        }

        snaps.append({
            "id_jogador": jid,
            "idade_ano": idade_ano,
            "temporada": r.get("temporada"),
            "id_campeonato": cid,
            "campeonato": r.get("campeonato"),
            "pais_liga": r.get("pais_liga") or (liga_meta.get("pais") if liga_meta else None),
            "divisao": div,
            "forca_liga": forca_liga,
            "id_clube": int(r["id_clube"]) if r.get("id_clube") is not None else None,
            "clube": r.get("clube"),
            "posicao": pos,
            "jogos": int(_num(r.get("jogos"))),
            "minutos": mins,
            "rating": round(rat, 2),
            "em_treino": em_treino,
            "feats": feats,
        })

    # Normalização Z-score por posição usando snapshots da base de treino (>= 450 min naquela idade)
    por_pos: dict[str, list[dict[str, Any]]] = {}
    for s in snaps:
        por_pos.setdefault(s["posicao"], []).append(s)

    ref_pos: dict[str, dict[str, tuple[float, float]]] = {}
    for pos, lista in por_pos.items():
        chaves_w = _FEAT_CHAVES_POS.get(pos, _FEAT_CHAVES_POS["Meio-campista"])
        treino_lista = [s for s in lista if s["em_treino"] and s["minutos"] >= 450]
        if len(treino_lista) < 20:
            treino_lista = lista
        stats: dict[str, tuple[float, float]] = {}
        for k, _ in chaves_w:
            vals = [s["feats"][k] for s in treino_lista]
            mu = sum(vals) / len(vals)
            var = sum((v - mu) ** 2 for v in vals) / max(1, len(vals) - 1)
            sd = math.sqrt(var) if var > 1e-9 else 1.0
            stats[k] = (mu, sd)
        ref_pos[pos] = stats

        # Score contextual daquela idade (0-100) + vetor padronizado ponderado
        for s in lista:
            vec: list[float] = []
            z_comp = 0.0
            w_tot = 0.0
            shrink = s["minutos"] / (s["minutos"] + 600.0)
            for k, w in chaves_w:
                mu, sd = stats[k]
                z = max(-3.2, min(3.8, (s["feats"][k] - mu) / sd))
                # Para gols sofridos de goleiro, menos é melhor
                if k == "gsof_p90":
                    z = -z
                z_shr = z * shrink
                vec.append(z_shr * math.sqrt(w))
                z_comp += z_shr * w
                w_tot += w
            z_med = (z_comp / w_tot) if w_tot > 0 else 0.0
            # Ajuste contextual pela dificuldade da liga naquela idade
            liga_adj = (s["forca_liga"] - 76.0) * 0.16
            score_id = round(min(97.0, max(25.0, _z_para_escala_rigorosa(z_med * 1.35) + liga_adj)), 1)
            s["vec"] = vec
            s["norm"] = math.sqrt(sum(v * v for v in vec)) or 1.0
            s["score_idade"] = score_id

    # Índices de busca ultra-rápida:
    # 1) por_jogador[id_jogador] -> dict[idade_ano, snapshot]
    # 2) treino_por_pos_idade[(pos, idade_ano)] -> list[snapshot] (somente em_treino e >= 450 min)
    por_jogador: dict[int, dict[int, dict[str, Any]]] = {}
    treino_por_pos_idade: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for s in snaps:
        por_jogador.setdefault(s["id_jogador"], {})[s["idade_ano"]] = s
        if s["em_treino"] and s["minutos"] >= 450:
            treino_por_pos_idade.setdefault((s["posicao"], s["idade_ano"]), []).append(s)

    # Curva média empírica de envelhecimento por posição (delta de score por ano)
    aging_prior: dict[tuple[str, int], float] = {}
    for pos in por_pos:
        deltas_by_age: dict[int, list[float]] = {}
        for jid, mapa_id in por_jogador.items():
            for ag, s_curr in mapa_id.items():
                if not s_curr["em_treino"] or s_curr["posicao"] != pos or s_curr["minutos"] < 450:
                    continue
                s_next = mapa_id.get(ag + 1)
                if s_next and s_next["minutos"] >= 450:
                    deltas_by_age.setdefault(ag, []).append(s_next["score_idade"] - s_curr["score_idade"])
        for ag, ds in deltas_by_age.items():
            if len(ds) >= 15:
                aging_prior[(pos, ag)] = round(sum(ds) / len(ds), 3)

    return {
        "por_jogador": por_jogador,
        "treino_por_pos_idade": treino_por_pos_idade,
        "aging_prior": aging_prior,
    }


def obter_painel_idades() -> dict[str, Any]:
    return db.cached_compute("painel_idades_engine_v1", _construir_painel_idades, persist_disk=False)


def analisar_pares_e_projecao_idade(
    id_jogador: int,
    limite_pares: int = 6,
) -> dict[str, Any]:
    """Encontra pares históricos estritamente na mesma idade (±1 ano) da base de treino (900+ min)
    e constrói a curva empírica de projeção de carreira (tanto para jovens quanto para veteranos 30+).
    """
    indice = obter_indice_talentos()["por_id"]
    alvo = indice.get(id_jogador)
    if not alvo:
        return {"pares": [], "curva_empirica": [], "resumo": None}

    painel = obter_painel_idades()
    snaps_alvo = painel["por_jogador"].get(id_jogador, {})
    idade_alvo = alvo.get("idade")
    pos = alvo["posicao"]

    # Escolhe o snapshot atual do jogador (idade atual ou a idade mais recente registrada)
    snap_atual: dict[str, Any] | None = None
    if snaps_alvo:
        if idade_alvo is not None and idade_alvo in snaps_alvo and snaps_alvo[idade_alvo]["minutos"] >= 270:
            snap_atual = snaps_alvo[idade_alvo]
        else:
            idades_disp = sorted(snaps_alvo.keys(), reverse=True)
            for ag in idades_disp:
                if snaps_alvo[ag]["minutos"] >= 270:
                    snap_atual = snaps_alvo[ag]
                    break
            if snap_atual is None:
                snap_atual = snaps_alvo[idades_disp[0]]

    if snap_atual is None:
        return {
            "pares": [],
            "curva_empirica": alvo.get("curva_projecao") or [],
            "resumo": {
                "idade_referencia": idade_alvo,
                "janela_comparacao": f"{(idade_alvo - 1) if idade_alvo else '—'} a {(idade_alvo + 1) if idade_alvo else '—'} anos",
                "total_pares_base": 0,
                "pares_com_futuro": 0,
                "metodo": "Prior paramétrico (minutos insuficientes na idade atual para matching ±1 ano)",
            },
        }

    idade_ref = int(snap_atual["idade_ano"])
    # REGRA ESTRITA DO USUÁRIO: variação máxima de ±1 ano!
    idades_janela = [idade_ref - 1, idade_ref, idade_ref + 1]

    vec_alvo = snap_atual["vec"]
    norm_alvo = snap_atual["norm"]
    score_ref = snap_atual["score_idade"]
    rat_ref = snap_atual["rating"]
    liga_ref = snap_atual["forca_liga"]

    # Busca candidatos SOMENTE na base de treino (>= 900 min totais) e SOMENTE em [idade_ref - 1, idade_ref + 1]
    melhor_por_peer: dict[int, tuple[float, dict[str, Any]]] = {}
    total_candidatos = 0

    for ag_cand in idades_janela:
        for cand in painel["treino_por_pos_idade"].get((pos, ag_cand), []):
            cid_jog = cand["id_jogador"]
            if cid_jog == id_jogador:
                continue
            total_candidatos += 1

            # 1) Similaridade de perfil técnico/estatístico (cosseno no vetor Z por posição)
            dot = sum(x * y for x, y in zip(vec_alvo, cand["vec"]))
            cos = dot / (norm_alvo * cand["norm"])
            sim_cos = max(0.0, (cos + 1.0) / 2.0)  # [0, 1]

            # 2) Proximidade de nível absoluto (score naquela idade + rating)
            diff_score = abs(score_ref - cand["score_idade"]) / 35.0
            sim_score = max(0.0, 1.0 - diff_score)
            diff_rat = abs(rat_ref - cand["rating"]) / 1.2
            sim_rat = max(0.0, 1.0 - diff_rat)

            # 3) Proximidade do nível competitivo da liga naquela idade
            diff_liga = abs(liga_ref - cand["forca_liga"]) / 45.0
            sim_liga = max(0.0, 1.0 - diff_liga)

            # Bônus leve por idade exata (0 vs ±1 ano)
            pen_idade = 0.0 if ag_cand == idade_ref else 0.018

            sim = (0.50 * sim_cos + 0.25 * sim_score + 0.13 * sim_rat + 0.12 * sim_liga - pen_idade) * 100.0
            sim = max(0.0, min(99.2, sim))

            # Mantém o melhor snapshot dentro da janela ±1 ano para cada jogador histórico
            prev = melhor_por_peer.get(cid_jog)
            if prev is None or sim > prev[0]:
                melhor_por_peer[cid_jog] = (sim, cand)

    candidatos_ord = sorted(melhor_por_peer.values(), key=lambda x: x[0], reverse=True)

    # Separa os top pares que possuem anos futuros observados (para projeção empírica real!)
    pares_com_futuro: list[tuple[float, dict[str, Any], dict[int, dict[str, Any]]]] = []
    for sim, cand in candidatos_ord[:180]:
        hist_peer = painel["por_jogador"].get(cand["id_jogador"], {})
        futuros = {
            ag_f - cand["idade_ano"]: s_f
            for ag_f, s_f in hist_peer.items()
            if ag_f > cand["idade_ano"] and s_f["minutos"] >= 360
        }
        if futuros:
            pares_com_futuro.append((sim, cand, futuros))
        if len(pares_com_futuro) >= 35:
            break

    # =========================================================================
    # CURVA EMPÍRICA DE PROJEÇÃO (Calibração levemente conservadora)
    # =========================================================================
    ano_atual = date.today().year
    horizonte = 6 if idade_ref <= 25 else 5
    max_idade_proj = min(40, idade_ref + horizonte)
    prior_curve = _curva_prior_idade(idade_ref, score_ref, alvo["potencial"], pos)
    prior_by_age = {p["idade"]: p for p in prior_curve}

    curva_empirica: list[dict[str, Any]] = [{
        "idade": idade_ref,
        "ano": ano_atual,
        "esperado": _r(score_ref, 1),
        "teto": _r(score_ref, 1),
        "conservador": _r(score_ref, 1),
        "rating_esperado": _r(rat_ref, 2),
        "atual": True,
        "n_pares": len(pares_com_futuro),
    }]

    for dt in range(1, max_idade_proj - idade_ref + 1):
        ag_fut = idade_ref + dt
        deltas_score: list[tuple[float, float]] = []
        deltas_rat: list[tuple[float, float]] = []

        for sim, cand, futuros in pares_com_futuro:
            s_f = futuros.get(dt)
            if not s_f:
                continue
            peso = math.pow(max(0.1, sim / 100.0), 3.0) * min(1.0, s_f["minutos"] / 900.0)
            deltas_score.append((s_f["score_idade"] - cand["score_idade"], peso))
            deltas_rat.append((s_f["rating"] - cand["rating"], peso))

        prior_p = prior_by_age.get(ag_fut)
        prior_delta = (prior_p["esperado"] - score_ref) if prior_p else (-0.8 * dt if ag_fut >= 30 else 0.0)
        n_obs = len(deltas_score)

        if n_obs >= 3:
            # Calibração conservadora ("melhor errar para menos do que para mais, sem subestimar"):
            # P28 (conservador), P46 (esperado calibrado), P78 (teto)
            d_cons_emp = _weighted_quantile(deltas_score, 0.28)
            d_esp_emp = _weighted_quantile(deltas_score, 0.46)
            d_teto_emp = _weighted_quantile(deltas_score, 0.78)
            d_rat_emp = _weighted_quantile(deltas_rat, 0.46)

            # Shrinkage bayesiano com o prior etário para evitar volatilidade em amostras pequenas
            w_emp = n_obs / (n_obs + 5.0)
            d_esp = w_emp * d_esp_emp + (1.0 - w_emp) * prior_delta
            # Leve amortecimento para projeções excessivamente otimistas (> +14 pts)
            if d_esp > 14.0:
                d_esp = 14.0 + (d_esp - 14.0) * 0.55

            esp = min(97.5, max(32.0, score_ref + d_esp))
            cons = min(esp - 1.2, max(28.0, score_ref + (w_emp * d_cons_emp + (1.0 - w_emp) * (prior_delta - 2.5))))
            teto = max(esp + 1.5, min(98.5, score_ref + (w_emp * d_teto_emp + (1.0 - w_emp) * (prior_delta + 3.0))))
            rat_esp = min(8.2, max(6.0, rat_ref + w_emp * d_rat_emp))
        else:
            esp = prior_p["esperado"] if prior_p else max(35.0, score_ref - 1.0 * dt)
            cons = prior_p["conservador"] if prior_p else max(30.0, esp - 2.5)
            teto = prior_p["teto"] if prior_p else min(98.0, esp + 2.5)
            rat_esp = min(8.1, max(6.0, rat_ref + (esp - score_ref) * 0.015))

        curva_empirica.append({
            "idade": ag_fut,
            "ano": ano_atual + dt,
            "esperado": _r(esp, 1),
            "teto": _r(teto, 1),
            "conservador": _r(cons, 1),
            "rating_esperado": _r(rat_esp, 2),
            "atual": False,
            "n_pares": n_obs,
        })

    # Monta a lista rica de pares históricos para exibição (priorizando quem tem futuro observado!)
    selecionados: list[tuple[float, dict[str, Any], dict[int, dict[str, Any]]]] = list(pares_com_futuro[:limite_pares])
    if len(selecionados) < limite_pares:
        ids_ja = {c["id_jogador"] for _, c, _ in selecionados}
        for sim, cand in candidatos_ord:
            if cand["id_jogador"] in ids_ja:
                continue
            selecionados.append((sim, cand, {}))
            ids_ja.add(cand["id_jogador"])
            if len(selecionados) >= limite_pares:
                break

    pares_out: list[dict[str, Any]] = []
    for sim, cand, futuros in selecionados:
        cid_jog = cand["id_jogador"]
        perfil_peer = indice.get(cid_jog, {})

        # Melhor momento observado após a idade de comparação (ou evolução em +2/+3 anos)
        trajetoria_txt = "Sem temporadas posteriores registradas ainda"
        pico_fut = None
        delta_score_fut = None
        delta_rat_fut = None
        if futuros:
            melhor_dt, melhor_s = max(futuros.items(), key=lambda x: x[1]["score_idade"])
            pico_fut = {
                "idade": melhor_s["idade_ano"],
                "temporada": melhor_s["temporada"],
                "clube": melhor_s["clube"],
                "campeonato": melhor_s["campeonato"],
                "rating": melhor_s["rating"],
                "score": melhor_s["score_idade"],
            }
            # Evolução média nos 1–3 anos seguintes
            prox = [s for dt, s in futuros.items() if 1 <= dt <= 3] or list(futuros.values())
            avg_s_fut = sum(s["score_idade"] for s in prox) / len(prox)
            avg_r_fut = sum(s["rating"] for s in prox) / len(prox)
            delta_score_fut = round(avg_s_fut - cand["score_idade"], 1)
            delta_rat_fut = round(avg_r_fut - cand["rating"], 2)
            sinal = "+" if delta_score_fut >= 0 else ""
            trajetoria_txt = (
                f"Aos {melhor_s['idade_ano']}a ({melhor_s['temporada']}): "
                f"{melhor_s['clube']} · Rating {melhor_s['rating']:.2f} "
                f"(Score {melhor_s['score_idade']:.1f}, {sinal}{delta_score_fut:.1f} pts)"
            )

        pares_out.append({
            "id_jogador": cid_jog,
            "nome_jogador": perfil_peer.get("nome_jogador") or f"Atleta {cid_jog}",
            "url_foto": db.img_jogador(cid_jog),
            "posicao": cand["posicao"],
            "idade_atual_peer": perfil_peer.get("idade"),
            "minutos_carreira": perfil_peer.get("minutos", cand["minutos"]),
            # Dados EXATOS da época em que tinha a mesma idade (±1 ano)
            "idade_comparada": cand["idade_ano"],
            "temporada_comparada": cand["temporada"],
            "id_clube_comparado": cand["id_clube"],
            "clube_comparado": cand["clube"],
            "url_escudo_comparado": db.img_clube(cand["id_clube"]),
            "campeonato_comparado": cand["campeonato"],
            "pais_comparado": cand["pais_liga"],
            "minutos_na_idade": cand["minutos"],
            "rating_na_idade": cand["rating"],
            "score_na_idade": cand["score_idade"],
            "similaridade_pct": round(sim, 1),
            # O que aconteceu depois na carreira
            "pico_posterior": pico_fut,
            "delta_score_3a": delta_score_fut,
            "delta_rating_3a": delta_rat_fut,
            "resumo_trajetoria": trajetoria_txt,
        })

    # Resumo consolidado da projeção
    ponto_pico = max(curva_empirica, key=lambda p: p["esperado"])
    ponto_3a = next((p for p in curva_empirica if p["idade"] == idade_ref + 3), curva_empirica[-1])

    resumo = {
        "idade_referencia": idade_ref,
        "temporada_referencia": snap_atual["temporada"],
        "janela_comparacao": f"{idade_ref - 1} a {idade_ref + 1} anos",
        "total_pares_base": total_candidatos,
        "pares_com_futuro": len(pares_com_futuro),
        "score_atual_idade": _r(score_ref, 1),
        "rating_atual_idade": _r(rat_ref, 2),
        "score_pico_esperado": ponto_pico["esperado"],
        "idade_pico_esperado": ponto_pico["idade"],
        "score_3anos_esperado": ponto_3a["esperado"],
        "score_3anos_conservador": ponto_3a["conservador"],
        "score_3anos_teto": ponto_3a["teto"],
        "rating_3anos_esperado": ponto_3a.get("rating_esperado"),
        "eh_veterano": idade_ref >= 26,
        "metodo": (
            f"Comparação estrita com {len(pares_com_futuro)} pares históricos da base de treino (900+ min) "
            f"na mesma posição quando tinham entre {idade_ref - 1} e {idade_ref + 1} anos "
            f"(calibração conservadora P46 com shrinkage bayesiano)."
        ),
    }

    return {
        "pares": pares_out,
        "curva_empirica": curva_empirica,
        "resumo": resumo,
    }


def atletas_similares(id_jogador: int, limite: int = 6) -> list[dict[str, Any]]:
    """Compatibilidade: retorna os pares históricos na mesma idade (±1 ano)."""
    return analisar_pares_e_projecao_idade(id_jogador, limite_pares=limite)["pares"]
