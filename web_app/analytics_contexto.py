"""Contexto Competitivo: Força Empírica de Ligas, Ecossistema de Clubes e Regras Etárias.

Calcula índices calibrados (0–100) diretamente a partir do BigQuery (`futebol-515411.futebol`):
  - Índice de Força da Liga (valor de mercado dos elencos + qualidade competitiva + ajuste por divisão)
  - Índice de Força & Ecossistema do Clube (força da liga + PPG + xGD/jogo + rating coletivo + valor do elenco)
  - Faixas etárias oficiais do projeto:
      * < 21 anos (Sub-21 / Jovem Promessa)
      * 22 a 25 anos (Jovem em Consolidação)
      * 26+ anos (Experiente / Inspiração)
  - Corte de 900 minutos profissionais para entrada no lado de treino do modelo.
"""

from __future__ import annotations

import math
from typing import Any

import db

MIN_MINUTOS_TREINO = 900


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def classificar_faixa_etaria(idade: float | int | None) -> dict[str, Any]:
    """Classifica o atleta nas faixas oficiais do projeto:
    - Jovens: < 21 anos (<= 21) e Entre 22 e 25 anos (22..25)
    - Experientes (Inspiração): >= 26 anos
    """
    if idade is None:
        return {
            "codigo": "indefinida",
            "label": "Idade não informada",
            "curto": "—",
            "grupo": "indefinido",
            "eh_jovem": False,
        }
    a = int(math.floor(float(idade)))
    if a <= 21:
        return {
            "codigo": "sub21",
            "label": "Jovem (< 21 anos)",
            "curto": "Sub-21",
            "grupo": "jovem",
            "eh_jovem": True,
        }
    if a <= 25:
        return {
            "codigo": "22_25",
            "label": "Jovem (22–25 anos)",
            "curto": "22–25a",
            "grupo": "jovem",
            "eh_jovem": True,
        }
    return {
        "codigo": "26_plus",
        "label": "Experiente (26+ · Inspiração)",
        "curto": "26+ · Exp.",
        "grupo": "experiente",
        "eh_jovem": False,
    }


def classificar_papel_modelo(minutos: int | float) -> dict[str, Any]:
    m = int(_num(minutos))
    em_treino = m >= MIN_MINUTOS_TREINO
    return {
        "em_treino": em_treino,
        "em_teste": True,
        "codigo": "treino_teste" if em_treino else "apenas_teste",
        "label": "Treino + Teste (900+ min)" if em_treino else f"Apenas Teste ({m}/900 min)",
        "minutos_faltantes": max(0, MIN_MINUTOS_TREINO - m),
    }


# =============================================================================
# 1. FORÇA EMPÍRICA DAS LIGAS (0–100)
# =============================================================================

_BONUS_COEF_TOP5: dict[str, float] = {
    "Inglaterra": 3.5,
    "Espanha": 4.2,
    "Alemanha": 2.6,
    "Itália": 2.8,
    "França": 1.2,
    "Brasil": 1.4,
    "Portugal": 1.4,
    "Holanda": 1.2,
    "Bélgica": 0.6,
    "Argentina": 0.8,
}


def _calcular_forca_ligas() -> dict[int, dict[str, Any]]:
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_c = db.tbl("campeonatos")

    rows = db.query(f"""
        WITH recente AS (
          SELECT
            j.id_campeonato,
            COUNT(DISTINCT ej.id_jogador) AS atletas,
            AVG(IF(ej.valor_mercado_estimado > 0, LOG10(ej.valor_mercado_estimado), NULL)) AS avg_log_val,
            APPROX_QUANTILES(IF(ej.valor_mercado_estimado > 0, ej.valor_mercado_estimado, NULL), 100)[OFFSET(75)] AS p75_val,
            APPROX_QUANTILES(IF(ej.valor_mercado_estimado > 0, ej.valor_mercado_estimado, NULL), 100)[OFFSET(90)] AS p90_val,
            AVG(IF(ej.minutos_jogados >= 45, ej.rating, NULL)) AS avg_rat
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          WHERE j.data_partida >= DATE('2021-01-01')
          GROUP BY 1
        )
        SELECT
          c.id_campeonato,
          c.campeonato,
          c.pais,
          COALESCE(c.divisao, 1) AS divisao,
          c.continente,
          COALESCE(r.atletas, 0) AS atletas,
          r.avg_log_val,
          r.p75_val,
          r.p90_val,
          r.avg_rat
        FROM {t_c} c
        LEFT JOIN recente r ON r.id_campeonato = c.id_campeonato
    """, cache_key="contexto_forca_ligas_v1")

    out: dict[int, dict[str, Any]] = {}
    for r in rows:
        cid = int(r["id_campeonato"])
        pais = r.get("pais") or ""
        div = int(_num(r.get("divisao"), 1))
        logv = r.get("avg_log_val")
        p90 = r.get("p90_val")

        if logv is not None:
            base = 52.0 + (float(logv) - 5.20) * 24.0
            if p90 and float(p90) > 0:
                log_p90 = math.log10(float(p90))
                base = 0.72 * base + 0.28 * (48.0 + (log_p90 - 5.80) * 24.5)
        else:
            base = 60.0

        bonus = _BONUS_COEF_TOP5.get(pais, 0.0) if div == 1 else 0.0
        pen_div = max(0, div - 1) * 11.5
        forca = round(min(98.5, max(42.0, base + bonus - pen_div)), 1)

        if forca >= 88:
            tier_liga = "Tier 1 · Top-5 Europa"
        elif forca >= 77:
            tier_liga = "Tier 2 · Elite Regional / Exportadora"
        elif forca >= 68:
            tier_liga = "Tier 3 · Competitiva Internacional"
        else:
            tier_liga = "Tier 4 · Desenvolvimento"

        out[cid] = {
            "id_campeonato": cid,
            "campeonato": r.get("campeonato"),
            "pais": pais,
            "divisao": div,
            "continente": r.get("continente"),
            "forca": forca,
            "tier_liga": tier_liga,
            "p75_valor_mercado": int(r["p75_val"]) if r.get("p75_val") else None,
            "p90_valor_mercado": int(r["p90_val"]) if r.get("p90_val") else None,
            "rating_medio": round(float(r["avg_rat"]), 2) if r.get("avg_rat") else 6.92,
        }
    return out


def obter_forca_ligas() -> dict[int, dict[str, Any]]:
    return db.cached_compute("forca_ligas_map_v1", _calcular_forca_ligas, persist_disk=False)


def forca_liga_ajustada(id_campeonato: int | None, divisao_alvo: int | None = None) -> float:
    """Retorna a força da liga ajustada caso o usuário simule uma divisão diferente da cadastrada."""
    ligas = obter_forca_ligas()
    info = ligas.get(int(id_campeonato)) if id_campeonato is not None else None
    if not info:
        div = max(1, int(divisao_alvo or 1))
        return round(max(40.0, 72.0 - (div - 1) * 11.5), 1)
    base = float(info["forca"])
    div_orig = int(info["divisao"] or 1)
    div_dest = max(1, int(divisao_alvo or div_orig))
    diff_div = div_dest - div_orig
    if diff_div != 0:
        base = base - diff_div * 11.5
    return round(min(98.5, max(38.0, base)), 1)


# =============================================================================
# 2. FORÇA & ECOSSISTEMA DOS CLUBES (0–100)
# =============================================================================

def _calcular_forca_clubes() -> dict[int, dict[str, Any]]:
    ligas = obter_forca_ligas()
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")
    t_cl = db.tbl("clubes")

    rows = db.query(f"""
        WITH jogos_cl AS (
          SELECT
            j.id_jogo,
            j.data_partida,
            j.id_campeonato,
            j.campeonato,
            j.pais,
            COALESCE(j.divisao, 1) AS divisao,
            j.id_mandante AS id_clube,
            j.gols_mandante AS gp,
            j.gols_visitante AS gc,
            CASE WHEN j.gols_mandante > j.gols_visitante THEN 3 WHEN j.gols_mandante = j.gols_visitante THEN 1 ELSE 0 END AS pts
          FROM {t_j} j
          WHERE j.data_partida >= DATE('2023-01-01') AND j.gols_mandante IS NOT NULL AND j.gols_visitante IS NOT NULL
          UNION ALL
          SELECT
            j.id_jogo,
            j.data_partida,
            j.id_campeonato,
            j.campeonato,
            j.pais,
            COALESCE(j.divisao, 1) AS divisao,
            j.id_visitante AS id_clube,
            j.gols_visitante AS gp,
            j.gols_mandante AS gc,
            CASE WHEN j.gols_visitante > j.gols_mandante THEN 3 WHEN j.gols_visitante = j.gols_mandante THEN 1 ELSE 0 END AS pts
          FROM {t_j} j
          WHERE j.data_partida >= DATE('2023-01-01') AND j.gols_mandante IS NOT NULL AND j.gols_visitante IS NOT NULL
        ),
        ec_paired AS (
          SELECT
            a.id_jogo,
            a.id_clube,
            a.rating,
            a.posse_bola_pct,
            a.xg AS xg_pro,
            b.xg AS xg_contra
          FROM {t_ec} a
          LEFT JOIN {t_ec} b ON b.id_jogo = a.id_jogo AND b.id_clube != a.id_clube AND b.periodo = 'Completo'
          WHERE a.periodo = 'Completo' AND a.data_partida >= DATE('2023-01-01')
        ),
        agg_j AS (
          SELECT
            jc.id_clube,
            ARRAY_AGG(jc.id_campeonato ORDER BY jc.data_partida DESC LIMIT 1)[OFFSET(0)] AS id_campeonato,
            ARRAY_AGG(jc.campeonato ORDER BY jc.data_partida DESC LIMIT 1)[OFFSET(0)] AS campeonato,
            ARRAY_AGG(jc.pais ORDER BY jc.data_partida DESC LIMIT 1)[OFFSET(0)] AS pais_liga,
            ARRAY_AGG(jc.divisao ORDER BY jc.data_partida DESC LIMIT 1)[OFFSET(0)] AS divisao,
            COUNT(*) AS jogos,
            AVG(jc.pts) AS ppg,
            AVG(jc.gp - jc.gc) AS gd_jogo,
            AVG(ep.rating) AS rating_coletivo,
            AVG(ep.posse_bola_pct) AS posse_media,
            AVG(ep.xg_pro) AS xg_pro_jogo,
            AVG(ep.xg_contra) AS xg_contra_jogo
          FROM jogos_cl jc
          LEFT JOIN ec_paired ep ON ep.id_jogo = jc.id_jogo AND ep.id_clube = jc.id_clube
          GROUP BY 1
        ),
        val_cl AS (
          SELECT
            ej.id_clube,
            AVG(IF(ej.valor_mercado_estimado > 0, LOG10(ej.valor_mercado_estimado), NULL)) AS avg_log_val,
            APPROX_QUANTILES(IF(ej.valor_mercado_estimado > 0, ej.valor_mercado_estimado, NULL), 100)[OFFSET(75)] AS p75_val,
            AVG(IF(ej.titular = 'Sim' AND ej.minutos_jogados >= 45, ej.rating, NULL)) AS rating_titulares
          FROM {t_ej} ej
          WHERE ej.data_partida >= DATE('2023-01-01')
          GROUP BY 1
        )
        SELECT
          cl.id_clube,
          cl.clube,
          cl.pais,
          aj.id_campeonato,
          aj.campeonato,
          aj.pais_liga,
          COALESCE(aj.divisao, 1) AS divisao,
          COALESCE(aj.jogos, 0) AS jogos,
          aj.ppg,
          aj.gd_jogo,
          aj.rating_coletivo,
          aj.posse_media,
          aj.xg_pro_jogo,
          aj.xg_contra_jogo,
          vc.avg_log_val,
          vc.p75_val,
          vc.rating_titulares
        FROM {t_cl} cl
        LEFT JOIN agg_j aj ON aj.id_clube = cl.id_clube
        LEFT JOIN val_cl vc ON vc.id_clube = cl.id_clube
    """, cache_key="contexto_forca_clubes_v1")

    out: dict[int, dict[str, Any]] = {}
    for r in rows:
        cid = int(r["id_clube"])
        liga_id = int(r["id_campeonato"]) if r.get("id_campeonato") is not None else None
        div = int(_num(r.get("divisao"), 1))
        forca_liga = forca_liga_ajustada(liga_id, div)

        jogos = int(_num(r.get("jogos")))
        ppg = _num(r.get("ppg"), 1.35)
        xg_pro = _num(r.get("xg_pro_jogo"), 1.3)
        xg_con = _num(r.get("xg_contra_jogo"), 1.3)
        xgd = xg_pro - xg_con
        posse = _num(r.get("posse_media"), 50.0)
        rat_col = _num(r.get("rating_coletivo"), 6.90)
        rat_tit = _num(r.get("rating_titulares"), 6.92)
        logv = r.get("avg_log_val")

        shrink = min(1.0, jogos / 25.0)
        dom_ppg = (ppg - 1.38) * 9.5
        dom_xgd = xgd * 5.2
        dom_posse = (posse - 50.0) * 0.16
        dom_rat = (rat_col - 6.92) * 14.0
        dominancia_local = max(-12.0, min(13.5, (0.40 * dom_ppg + 0.30 * dom_xgd + 0.15 * dom_rat + 0.15 * dom_posse) * shrink))

        if logv is not None:
            score_valor = 50.0 + (float(logv) - 5.20) * 24.5
            score_clube = 0.62 * (forca_liga + dominancia_local) + 0.38 * score_valor
        else:
            score_clube = forca_liga + dominancia_local

        forca_clube = round(min(99.0, max(35.0, score_clube)), 1)

        if forca_clube >= 90:
            tier_clube = "Gigante Mundial / Candidato UCL"
        elif forca_clube >= 83:
            tier_clube = "Elite / Protagonista Continental"
        elif forca_clube >= 75:
            tier_clube = "Forte 1ª Divisão"
        elif forca_clube >= 66:
            tier_clube = "Competitivo / Meio de Tabela"
        else:
            tier_clube = "Em Desenvolvimento / Formador"

        out[cid] = {
            "id_clube": cid,
            "clube": r.get("clube"),
            "pais": r.get("pais") or r.get("pais_liga"),
            "id_campeonato": liga_id,
            "campeonato": r.get("campeonato"),
            "pais_liga": r.get("pais_liga") or (ligas.get(liga_id, {}).get("pais") if liga_id else None),
            "divisao": div,
            "jogos_recentes": jogos,
            "forca_liga": forca_liga,
            "dominancia_local": round(dominancia_local, 1),
            "forca_clube": forca_clube,
            "tier_clube": tier_clube,
            "ppg": round(ppg, 2),
            "xg_pro_jogo": round(xg_pro, 2),
            "xg_contra_jogo": round(xg_con, 2),
            "xgd_jogo": round(xgd, 2),
            "posse_media": round(posse, 1),
            "rating_coletivo": round(rat_col, 2),
            "rating_titulares": round(rat_tit, 2),
            "p75_valor_mercado": int(r["p75_val"]) if r.get("p75_val") else None,
            "url_escudo": db.img_clube(cid),
        }
    return out


def obter_forca_clubes() -> dict[int, dict[str, Any]]:
    return db.cached_compute("forca_clubes_map_v1", _calcular_forca_clubes, persist_disk=False)
