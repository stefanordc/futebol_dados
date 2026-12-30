"""Motor Analítico da Nova Página 'Rankings' (Clubes, Jogadores e Técnicos · 50 linhas/página).

Suporta filtragem por Temporada (padrão) ou por Ano Calendário (inicia no ano atual ou soma de todos),
ordenação completa em qualquer coluna (DESC/ASC) e sub-abas dedicadas:
  - Aba 1 — Clubes:
      1.1 Desempenho
      1.2 Jogadores (utilizados por faixas etárias)
      1.3 Gols (marcadores distintos, média/atacante, Clean Sheets, Clean Goals, faixas etárias)
  - Aba 2 — Jogadores:
      2.1 Artilharia (Gols, Média, Gol da vitória, Gol da pontuação, Doublete, Hat-trick, Poker, Manita, 6+)
      2.2 Assistências (Assist., Média, Passes decisivos, Média, 2A, 3A, 4A, 5A, 6+)
  - Aba 3 — Técnicos:
      3.1 Desempenho (médias por clube, pontos, V/E/D, gols, saldo)
      3.2 Gols (Clean Sheets, Clean Goals, marcadores distintos, média/atacante)
"""

from __future__ import annotations

import math
import unicodedata
from datetime import date
from typing import Any

import db
import queries_bq

POR_PAGINA = 50


def _norm(s: Any) -> str:
    raw = unicodedata.normalize("NFD", str(s or ""))
    return "".join(ch for ch in raw if unicodedata.category(ch) != "Mn").lower().strip()


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v: float | None, digits: int = 2) -> float | None:
    if v is None:
        return None
    return round(float(v), digits)


def _calc_idade_dob(dob: Any) -> int | None:
    if not dob:
        return None
    try:
        d = date.fromisoformat(str(dob)[:10])
        hoje = date.today()
        return hoje.year - d.year - ((hoje.month, hoje.day) < (d.month, d.day))
    except ValueError:
        return None


def _opcoes_base() -> dict[str, Any]:
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")
    par = db.run_parallel({
        "ligas": queries_bq.listar_ligas,
        "anos": lambda: db.query(
            f"""
            SELECT DISTINCT EXTRACT(YEAR FROM data_partida)::INT AS ano
            FROM {t_j}
            WHERE data_partida IS NOT NULL
            ORDER BY ano DESC
            """,
            cache_key="rkg_op_anos_v1",
        ),
        "temps": lambda: db.query(
            f"""
            SELECT temporada, MAX(CAST(data_partida AS VARCHAR)) AS ult, COUNT(*) AS n
            FROM {t_j}
            WHERE temporada IS NOT NULL AND TRIM(temporada) <> ''
            GROUP BY temporada
            ORDER BY ult DESC, n DESC
            """,
            cache_key="rkg_op_temps_v1",
        ),
        "paises": lambda: db.query(
            f"""
            SELECT DISTINCT pais FROM (
              SELECT pais FROM {t_j} WHERE pais IS NOT NULL AND TRIM(pais) <> ''
              UNION
              SELECT pais FROM {t_cl} WHERE pais IS NOT NULL AND TRIM(pais) <> ''
            ) ORDER BY pais ASC
            """,
            cache_key="rkg_op_paises_v1",
        ),
    })
    anos = [int(r["ano"]) for r in par["anos"] if r.get("ano") is not None]
    temps = [r["temporada"] for r in par["temps"] if r.get("temporada")]
    ano_atual_padrao = anos[0] if anos else date.today().year
    # Temporada padrão: ano atual (ex: '2026') se existir, senão a mais recente
    temp_padrao = str(ano_atual_padrao) if str(ano_atual_padrao) in temps else (temps[0] if temps else "")
    return {
        "anos": anos,
        "ano_padrao": ano_atual_padrao,
        "temporadas": temps,
        "temporada_padrao": temp_padrao,
        "paises": [r["pais"] for r in par["paises"] if r.get("pais")],
        "ligas": par["ligas"],
        "posicoes": ["Atacante", "Meio-campista", "Defensor", "Goleiro"],
    }


def _resolver_filtro_tempo(
    modo_tempo: str,
    periodo: str | None,
    opcoes: dict[str, Any],
) -> tuple[str, str, str, str]:
    """Retorna (modo_norm, periodo_ativo, where_sql_on_j, cache_tag)."""
    modo_norm = "ano" if (modo_tempo or "").strip().lower() == "ano" else "temporada"
    p_raw = (periodo or "").strip()

    if p_raw.lower() in ("todos", "todas", "__todos__", "all"):
        return modo_norm, "todos", "1=1", f"{modo_norm}_todos"

    if modo_norm == "ano":
        ano_val: int | None = None
        if p_raw.isdigit():
            ano_val = int(p_raw)
        elif not p_raw:
            ano_val = int(opcoes["ano_padrao"])
        if ano_val is not None:
            return "ano", str(ano_val), f"EXTRACT(YEAR FROM j.data_partida) = {ano_val}", f"ano_{ano_val}"
        return "ano", "todos", "1=1", "ano_todos"

    # modo == "temporada"
    if not p_raw:
        tp = opcoes["temporada_padrao"]
        if tp:
            return "temporada", tp, f"j.temporada = {db.sql_str(tp)}", f"temp_{tp}"
        return "temporada", "todos", "1=1", "temp_todos"

    # Match exato (acento/case insensível) nas temporadas conhecidas
    p_norm = _norm(p_raw)
    for tp in opcoes["temporadas"]:
        if _norm(tp) == p_norm:
            return "temporada", tp, f"j.temporada = {db.sql_str(tp)}", f"temp_{tp}"

    return "temporada", p_raw, f"j.temporada = {db.sql_str(p_raw)}", f"temp_{p_raw}"


# =============================================================================
# ABA 1 — CLUBES (1.1 Desempenho | 1.2 Jogadores | 1.3 Gols)
# =============================================================================

_SORT_CLUBES: dict[str, tuple[str, str]] = {
    "clube": ("text", "clube"),
    "pais": ("text", "pais"),
    "jogos": ("num", "jogos"),
    # 1.1 Desempenho
    "pontos": ("num", "pontos"),
    "ppg": ("num", "ppg"),
    "vitorias": ("num", "vitorias"),
    "pct_vitorias": ("num", "pct_vitorias"),
    "empates": ("num", "empates"),
    "pct_empates": ("num", "pct_empates"),
    "derrotas": ("num", "derrotas"),
    "pct_derrotas": ("num", "pct_derrotas"),
    "gols_pro": ("num", "gols_pro"),
    "gols_pro_jogo": ("num", "gols_pro_jogo"),
    "gols_contra": ("num", "gols_contra"),
    "gols_contra_jogo": ("num", "gols_contra_jogo"),
    "saldo_gols": ("num", "saldo_gols"),
    # 1.2 Jogadores
    "total_jogadores": ("num", "total_jogadores"),
    "idade_media": ("num", "idade_media"),
    "jog_sub23": ("num", "jog_sub23"),
    "jog_sub25": ("num", "jog_sub25"),
    "jog_25_30": ("num", "jog_25_30"),
    "jog_mais25": ("num", "jog_mais25"),
    "jog_mais30": ("num", "jog_mais30"),
    "jog_mais32": ("num", "jog_mais32"),
    "jog_mais35": ("num", "jog_mais35"),
    # 1.3 Gols
    "jog_distintos_gol": ("num", "jog_distintos_gol"),
    "media_gols_atacante": ("num", "media_gols_atacante"),
    "clean_sheets": ("num", "clean_sheets"),
    "clean_sheets_pct": ("num", "clean_sheets_pct"),
    "clean_goals": ("num", "clean_goals"),
    "clean_goals_pct": ("num", "clean_goals_pct"),
    "jog_gol_sub25": ("num", "jog_gol_sub25"),
    "jog_gol_sub30": ("num", "jog_gol_sub30"),
    "jog_gol_mais30": ("num", "jog_gol_mais30"),
}


def _carregar_clubes_raw(where_tempo: str, cache_tag: str, campeonato_id: int | None) -> list[dict[str, Any]]:
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")
    t_ej = db.tbl("estatisticas_jogadores")

    wheres = [where_tempo, "j.gols_mandante IS NOT NULL", "j.gols_visitante IS NOT NULL"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    cond_j = " AND ".join(wheres)

    sql = f"""
        WITH jogos_rec AS (
          SELECT
            j.id_jogo, j.data_partida, j.id_campeonato, j.campeonato, j.pais AS pais_liga,
            j.id_mandante, j.mandante, j.gols_mandante,
            j.id_visitante, j.visitante, j.gols_visitante
          FROM {t_j} j
          WHERE {cond_j}
        ),
        clubes_jogos AS (
          SELECT id_jogo, data_partida, id_campeonato, campeonato, pais_liga,
                 id_mandante AS id_clube, mandante AS clube_j,
                 gols_mandante AS gp, gols_visitante AS gc
          FROM jogos_rec
          WHERE id_mandante IS NOT NULL
          UNION ALL
          SELECT id_jogo, data_partida, id_campeonato, campeonato, pais_liga,
                 id_visitante AS id_clube, visitante AS clube_j,
                 gols_visitante AS gp, gols_mandante AS gc
          FROM jogos_rec
          WHERE id_visitante IS NOT NULL
        ),
        desemp AS (
          SELECT
            id_clube,
            arg_max(clube_j, data_partida) AS clube_j,
            arg_max(pais_liga, data_partida) AS pais_liga,
            arg_max(campeonato, data_partida) AS campeonato,
            COUNT(*) AS jogos,
            COUNT(*) FILTER (WHERE gp > gc) AS vitorias,
            COUNT(*) FILTER (WHERE gp = gc) AS empates,
            COUNT(*) FILTER (WHERE gp < gc) AS derrotas,
            SUM(gp) AS gols_pro,
            SUM(gc) AS gols_contra,
            COUNT(*) FILTER (WHERE gc = 0) AS clean_sheets,
            COUNT(*) FILTER (WHERE gp = 0) AS clean_goals
          FROM clubes_jogos
          GROUP BY id_clube
        ),
        ej_por_atleta AS (
          SELECT
            ej.id_clube,
            ej.id_jogador,
            AVG(ej.idade_na_partida) AS idade_med_atleta,
            MAX(ej.idade_na_partida) AS idade_max_atleta,
            arg_max(ej.posicao, ej.data_partida) FILTER (WHERE ej.posicao IS NOT NULL) AS pos_atleta,
            SUM(COALESCE(ej.gols, 0)) AS gols_atleta
          FROM {t_ej} ej
          JOIN jogos_rec jr ON jr.id_jogo = ej.id_jogo
          WHERE ej.id_clube IS NOT NULL AND ej.id_jogador IS NOT NULL AND COALESCE(ej.minutos_jogados, 0) > 0
          GROUP BY ej.id_clube, ej.id_jogador
        ),
        ej_agg AS (
          SELECT
            id_clube,
            COUNT(*) AS total_jogadores,
            ROUND(AVG(idade_med_atleta), 1) AS idade_media,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta < 23) AS jog_sub23,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta < 25) AS jog_sub25,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta >= 25 AND idade_med_atleta <= 30) AS jog_25_30,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta > 25) AS jog_mais25,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta > 30) AS jog_mais30,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta > 32) AS jog_mais32,
            COUNT(*) FILTER (WHERE idade_med_atleta IS NOT NULL AND idade_med_atleta > 35) AS jog_mais35,
            COUNT(*) FILTER (WHERE gols_atleta > 0) AS jog_distintos_gol,
            COUNT(*) FILTER (WHERE pos_atleta = 'Atacante') AS qtd_atacantes,
            SUM(CASE WHEN pos_atleta = 'Atacante' THEN gols_atleta ELSE 0 END) AS gols_atacantes,
            COUNT(*) FILTER (WHERE gols_atleta > 0 AND idade_med_atleta IS NOT NULL AND idade_med_atleta < 25) AS jog_gol_sub25,
            COUNT(*) FILTER (WHERE gols_atleta > 0 AND idade_med_atleta IS NOT NULL AND idade_med_atleta < 30) AS jog_gol_sub30,
            COUNT(*) FILTER (WHERE gols_atleta > 0 AND idade_med_atleta IS NOT NULL AND idade_med_atleta > 30) AS jog_gol_mais30
          FROM ej_por_atleta
          GROUP BY id_clube
        )
        SELECT
          d.id_clube,
          COALESCE(cl.clube, d.clube_j) AS clube,
          COALESCE(cl.pais, d.pais_liga) AS pais,
          d.campeonato,
          d.jogos, d.vitorias, d.empates, d.derrotas,
          d.gols_pro, d.gols_contra,
          d.clean_sheets, d.clean_goals,
          e.total_jogadores, e.idade_media,
          e.jog_sub23, e.jog_sub25, e.jog_25_30, e.jog_mais25,
          e.jog_mais30, e.jog_mais32, e.jog_mais35,
          e.jog_distintos_gol, e.qtd_atacantes, e.gols_atacantes,
          e.jog_gol_sub25, e.jog_gol_sub30, e.jog_gol_mais30
        FROM desemp d
        LEFT JOIN {t_cl} cl ON cl.id_clube = d.id_clube
        LEFT JOIN ej_agg e ON e.id_clube = d.id_clube
    """
    return db.query(sql, cache_key=f"rkg_clubes_v1_{cache_tag}_{campeonato_id}")


# =============================================================================
# ABA 2 — JOGADORES (2.1 Artilharia | 2.2 Assistências)
# =============================================================================

_SORT_JOGADORES: dict[str, tuple[str, str]] = {
    "nome_jogador": ("text", "nome_jogador"),
    "posicao": ("text", "posicao"),
    "clube": ("text", "clube"),
    "idade": ("num", "idade"),
    "jogos": ("num", "jogos"),
    # 2.1 Artilharia
    "gols": ("num", "gols"),
    "gols_jogo": ("num", "gols_jogo"),
    "gol_vitoria": ("num", "gol_vitoria"),
    "gol_pontuacao": ("num", "gol_pontuacao"),
    "doublete": ("num", "doublete"),
    "hat_trick": ("num", "hat_trick"),
    "poker_trick": ("num", "poker_trick"),
    "manita": ("num", "manita"),
    "gols_6_mais": ("num", "gols_6_mais"),
    # 2.2 Assistências
    "assistencias": ("num", "assistencias"),
    "assistencias_jogo": ("num", "assistencias_jogo"),
    "passes_decisivos": ("num", "passes_decisivos"),
    "passes_decisivos_jogo": ("num", "passes_decisivos_jogo"),
    "assist_2": ("num", "assist_2"),
    "assist_3": ("num", "assist_3"),
    "assist_4": ("num", "assist_4"),
    "assist_5": ("num", "assist_5"),
    "assist_6_mais": ("num", "assist_6_mais"),
}


def _carregar_jogadores_raw(where_tempo: str, cache_tag: str, campeonato_id: int | None) -> list[dict[str, Any]]:
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")
    t_fin = db.tbl("finalizacoes")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    wheres = [where_tempo]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    cond_j = " AND ".join(wheres)

    sql = f"""
        WITH jogos_rec AS (
          SELECT
            j.id_jogo, j.data_partida, j.id_campeonato, j.campeonato, j.pais AS pais_liga,
            j.id_mandante, j.gols_mandante, j.id_visitante, j.gols_visitante
          FROM {t_j} j
          WHERE {cond_j}
        ),
        fins_gols AS (
          SELECT
            f.id_jogo,
            f.id_clube,
            f.id_jogador,
            f.tipo_gol,
            CASE WHEN f.id_clube = jr.id_mandante THEN jr.gols_mandante ELSE jr.gols_visitante END AS gp,
            CASE WHEN f.id_clube = jr.id_mandante THEN jr.gols_visitante ELSE jr.gols_mandante END AS gc,
            ROW_NUMBER() OVER (
              PARTITION BY f.id_jogo
              ORDER BY COALESCE(f.segundos_jogo, COALESCE(f.minuto, 0) * 60 + COALESCE(f.acrescimo, 0)) DESC,
                       COALESCE(f.minuto, 0) DESC, COALESCE(f.acrescimo, 0) DESC, f.id_finalizacao DESC
            ) AS rn_jogo,
            ROW_NUMBER() OVER (
              PARTITION BY f.id_jogo, f.id_clube
              ORDER BY COALESCE(f.segundos_jogo, COALESCE(f.minuto, 0) * 60 + COALESCE(f.acrescimo, 0)) DESC,
                       COALESCE(f.minuto, 0) DESC, COALESCE(f.acrescimo, 0) DESC, f.id_finalizacao DESC
            ) AS rn_clube
          FROM {t_fin} f
          JOIN jogos_rec jr ON jr.id_jogo = f.id_jogo
          WHERE f.desfecho = 'Gol'
            AND COALESCE(f.situacao, '') <> 'Disputa de pênaltis'
            AND jr.gols_mandante IS NOT NULL AND jr.gols_visitante IS NOT NULL
        ),
        gols_decisivos AS (
          SELECT
            id_jogador,
            COUNT(*) FILTER (WHERE gp - gc = 1 AND rn_clube = 1 AND COALESCE(tipo_gol, '') <> 'Gol contra') AS gol_vitoria,
            COUNT(*) FILTER (WHERE gp >= gc AND rn_jogo = 1 AND COALESCE(tipo_gol, '') <> 'Gol contra') AS gol_pontuacao
          FROM fins_gols
          WHERE id_jogador IS NOT NULL
          GROUP BY id_jogador
        ),
        ej_agg AS (
          SELECT
            ej.id_jogador,
            ANY_VALUE(ej.nome_jogador) AS nome_ej,
            arg_max(ej.posicao, ej.data_partida) FILTER (WHERE ej.posicao IS NOT NULL) AS posicao,
            arg_max(ej.id_clube, ej.data_partida) AS id_clube_atual,
            arg_max(ej.clube, ej.data_partida) AS clube_atual_ej,
            list(DISTINCT ej.id_clube) FILTER (WHERE ej.id_clube IS NOT NULL) AS clubes_ids,
            arg_max(jr.pais_liga, ej.data_partida) AS pais_liga,
            arg_max(ej.nacionalidade, ej.data_partida) FILTER (WHERE ej.nacionalidade IS NOT NULL) AS nac_ej,
            MAX(ej.idade_na_partida) AS idade_ej,
            COUNT(*) AS jogos,
            SUM(COALESCE(ej.gols, 0)) AS gols,
            COUNT(*) FILTER (WHERE COALESCE(ej.gols, 0) = 2) AS doublete,
            COUNT(*) FILTER (WHERE COALESCE(ej.gols, 0) = 3) AS hat_trick,
            COUNT(*) FILTER (WHERE COALESCE(ej.gols, 0) = 4) AS poker_trick,
            COUNT(*) FILTER (WHERE COALESCE(ej.gols, 0) = 5) AS manita,
            COUNT(*) FILTER (WHERE COALESCE(ej.gols, 0) >= 6) AS gols_6_mais,
            SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
            SUM(COALESCE(ej.passes_decisivos, 0)) AS passes_decisivos,
            COUNT(*) FILTER (WHERE COALESCE(ej.assistencias, 0) = 2) AS assist_2,
            COUNT(*) FILTER (WHERE COALESCE(ej.assistencias, 0) = 3) AS assist_3,
            COUNT(*) FILTER (WHERE COALESCE(ej.assistencias, 0) = 4) AS assist_4,
            COUNT(*) FILTER (WHERE COALESCE(ej.assistencias, 0) = 5) AS assist_5,
            COUNT(*) FILTER (WHERE COALESCE(ej.assistencias, 0) >= 6) AS assist_6_mais
          FROM {t_ej} ej
          JOIN jogos_rec jr ON jr.id_jogo = ej.id_jogo
          WHERE ej.id_jogador IS NOT NULL AND COALESCE(ej.minutos_jogados, 0) > 0
          GROUP BY ej.id_jogador
        )
        SELECT
          e.*,
          COALESCE(jog.nome_jogador, e.nome_ej) AS nome_jogador,
          COALESCE(jog.nacionalidade, e.nac_ej) AS nacionalidade,
          CAST(jog.data_nascimento AS VARCHAR) AS data_nascimento,
          COALESCE(cl.clube, e.clube_atual_ej) AS clube_atual,
          COALESCE(cl.pais, e.pais_liga) AS pais_clube,
          COALESCE(gd.gol_vitoria, 0) AS gol_vitoria,
          COALESCE(gd.gol_pontuacao, 0) AS gol_pontuacao
        FROM ej_agg e
        LEFT JOIN {t_jog} jog ON jog.id_jogador = e.id_jogador
        LEFT JOIN {t_cl} cl ON cl.id_clube = e.id_clube_atual
        LEFT JOIN gols_decisivos gd ON gd.id_jogador = e.id_jogador
    """
    return db.query(sql, cache_key=f"rkg_jogadores_v1_{cache_tag}_{campeonato_id}")


# =============================================================================
# ABA 3 — TÉCNICOS (3.1 Desempenho | 3.2 Gols)
# =============================================================================

_SORT_TECNICOS: dict[str, tuple[str, str]] = {
    "nome_tecnico": ("text", "nome_tecnico"),
    "pais": ("text", "pais"),
    "clube": ("text", "clube"),
    "idade": ("num", "idade"),
    "jogos": ("num", "jogos"),
    # 3.1 Desempenho
    "jogos_por_clube": ("num", "jogos_por_clube"),
    "pontos": ("num", "pontos"),
    "ppg": ("num", "ppg"),
    "pontos_por_clube": ("num", "pontos_por_clube"),
    "vitorias": ("num", "vitorias"),
    "pct_vitorias": ("num", "pct_vitorias"),
    "vitorias_por_clube": ("num", "vitorias_por_clube"),
    "empates": ("num", "empates"),
    "pct_empates": ("num", "pct_empates"),
    "empates_por_clube": ("num", "empates_por_clube"),
    "derrotas": ("num", "derrotas"),
    "pct_derrotas": ("num", "pct_derrotas"),
    "derrotas_por_clube": ("num", "derrotas_por_clube"),
    "gols_pro": ("num", "gols_pro"),
    "gols_pro_jogo": ("num", "gols_pro_jogo"),
    "gols_pro_clube": ("num", "gols_pro_clube"),
    "gols_contra": ("num", "gols_contra"),
    "gols_contra_jogo": ("num", "gols_contra_jogo"),
    "gols_contra_clube": ("num", "gols_contra_clube"),
    "saldo_gols": ("num", "saldo_gols"),
    # 3.2 Gols
    "clean_sheets": ("num", "clean_sheets"),
    "clean_sheets_pct": ("num", "clean_sheets_pct"),
    "clean_goals": ("num", "clean_goals"),
    "clean_goals_pct": ("num", "clean_goals_pct"),
    "jog_distintos_gol": ("num", "jog_distintos_gol"),
    "media_gols_atacante": ("num", "media_gols_atacante"),
}


def _carregar_tecnicos_raw(where_tempo: str, cache_tag: str, campeonato_id: int | None) -> list[dict[str, Any]]:
    t_tec = db.tbl("tecnicos")
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    wheres = [where_tempo, "j.gols_mandante IS NOT NULL", "j.gols_visitante IS NOT NULL"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    cond_j = " AND ".join(wheres)

    sql = f"""
        WITH jogos_rec AS (
          SELECT
            j.id_jogo, j.data_partida, j.id_campeonato, j.campeonato, j.pais AS pais_liga,
            j.id_mandante, j.gols_mandante, j.id_visitante, j.gols_visitante
          FROM {t_j} j
          WHERE {cond_j}
        ),
        tec_jogos AS (
          SELECT
            t.id_tecnico,
            t.nome_tecnico,
            t.id_jogo,
            t.id_clube,
            t.clube AS clube_t,
            jr.data_partida,
            jr.pais_liga,
            CASE WHEN t.id_clube = jr.id_mandante THEN jr.gols_mandante ELSE jr.gols_visitante END AS gp,
            CASE WHEN t.id_clube = jr.id_mandante THEN jr.gols_visitante ELSE jr.gols_mandante END AS gc
          FROM {t_tec} t
          JOIN jogos_rec jr ON jr.id_jogo = t.id_jogo
          WHERE t.id_tecnico IS NOT NULL
        ),
        tec_desemp AS (
          SELECT
            id_tecnico,
            ANY_VALUE(nome_tecnico) AS nome_tecnico,
            arg_max(id_clube, data_partida) AS id_clube_atual,
            arg_max(clube_t, data_partida) AS clube_atual_t,
            arg_max(pais_liga, data_partida) AS pais_liga,
            list(DISTINCT id_clube) FILTER (WHERE id_clube IS NOT NULL) AS clubes_ids,
            COUNT(DISTINCT id_clube) AS qtd_clubes,
            COUNT(*) AS jogos,
            COUNT(*) FILTER (WHERE gp > gc) AS vitorias,
            COUNT(*) FILTER (WHERE gp = gc) AS empates,
            COUNT(*) FILTER (WHERE gp < gc) AS derrotas,
            SUM(gp) AS gols_pro,
            SUM(gc) AS gols_contra,
            COUNT(*) FILTER (WHERE gc = 0) AS clean_sheets,
            COUNT(*) FILTER (WHERE gp = 0) AS clean_goals
          FROM tec_jogos
          GROUP BY id_tecnico
        ),
        tec_atletas AS (
          SELECT
            tj.id_tecnico,
            ej.id_jogador,
            arg_max(ej.posicao, ej.data_partida) FILTER (WHERE ej.posicao IS NOT NULL) AS pos_a,
            SUM(COALESCE(ej.gols, 0)) AS gols_a
          FROM tec_jogos tj
          JOIN {t_ej} ej ON ej.id_jogo = tj.id_jogo AND ej.id_clube = tj.id_clube
          WHERE ej.id_jogador IS NOT NULL AND COALESCE(ej.minutos_jogados, 0) > 0
          GROUP BY tj.id_tecnico, ej.id_jogador
        ),
        tec_gols_agg AS (
          SELECT
            id_tecnico,
            COUNT(*) FILTER (WHERE gols_a > 0) AS jog_distintos_gol,
            COUNT(*) FILTER (WHERE pos_a = 'Atacante') AS qtd_atacantes,
            SUM(CASE WHEN pos_a = 'Atacante' THEN gols_a ELSE 0 END) AS gols_atacantes
          FROM tec_atletas
          GROUP BY id_tecnico
        ),
        jog_ref AS (
          SELECT
            LOWER(TRIM(nome_jogador)) AS nome_key,
            ANY_VALUE(nacionalidade) AS nac_jog,
            ANY_VALUE(CAST(data_nascimento AS VARCHAR)) AS dob_jog
          FROM {t_jog}
          WHERE nome_jogador IS NOT NULL
          GROUP BY 1
          HAVING COUNT(*) = 1
        )
        SELECT
          d.*,
          COALESCE(cl.clube, d.clube_atual_t) AS clube_atual,
          COALESCE(cl.pais, d.pais_liga) AS pais_clube,
          g.jog_distintos_gol,
          g.qtd_atacantes,
          g.gols_atacantes,
          jr.nac_jog,
          jr.dob_jog
        FROM tec_desemp d
        LEFT JOIN {t_cl} cl ON cl.id_clube = d.id_clube_atual
        LEFT JOIN tec_gols_agg g ON g.id_tecnico = d.id_tecnico
        LEFT JOIN jog_ref jr ON jr.nome_key = LOWER(TRIM(d.nome_tecnico))
    """
    return db.query(sql, cache_key=f"rkg_tecnicos_v1_{cache_tag}_{campeonato_id}")


# =============================================================================
# CONSULTA UNIFICADA (/api/ranking)
# =============================================================================

_DEFAULT_SORT: dict[tuple[str, str], str] = {
    ("clubes", "desempenho"): "pontos",
    ("clubes", "jogadores"): "total_jogadores",
    ("clubes", "gols"): "jog_distintos_gol",
    ("jogadores", "artilharia"): "gols",
    ("jogadores", "assistencias"): "assistencias",
    ("tecnicos", "desempenho"): "pontos",
    ("tecnicos", "gols"): "clean_sheets",
}


def consultar_ranking_geral(
    *,
    aba: str = "clubes",
    subaba: str | None = None,
    modo_tempo: str = "temporada",
    periodo: str | None = None,
    pais: str | None = None,
    campeonato_id: int | None = None,
    clube: str | None = None,
    posicao: str | None = None,
    busca: str | None = None,
    min_jogos: int = 1,
    ordenar: str | None = None,
    ordem: str = "desc",
    pagina: int = 1,
) -> dict[str, Any]:
    aba_n = aba if aba in ("clubes", "jogadores", "tecnicos") else "clubes"
    valid_subs = {
        "clubes": ("desempenho", "jogadores", "gols"),
        "jogadores": ("artilharia", "assistencias"),
        "tecnicos": ("desempenho", "gols"),
    }[aba_n]
    sub_n = subaba if subaba in valid_subs else valid_subs[0]

    opcoes = _opcoes_base()
    modo_t, periodo_ativo, where_tempo, cache_tag = _resolver_filtro_tempo(modo_tempo, periodo, opcoes)
    mapas = queries_bq._mapas_nomes()

    q_pais = _norm(pais)
    q_clube = _norm(clube)
    q_pos = _norm(posicao)
    q_busca = _norm(busca)
    min_j = max(0, int(min_jogos or 0))
    reverso = (ordem or "desc").lower() != "asc"

    clubes_opts_set: set[str] = set()
    nomes_opts: list[str] = []
    paises_opts_set: set[str] = set(opcoes["paises"])
    itens_all: list[dict[str, Any]] = []

    if aba_n == "clubes":
        raw = _carregar_clubes_raw(where_tempo, cache_tag, campeonato_id)
        sort_map = _SORT_CLUBES
        for r in raw:
            cid = int(r["id_clube"])
            cname = mapas["clubes"].get(cid, r.get("clube") or "")
            p_cl = r.get("pais") or ""
            jogos = int(_num(r.get("jogos")))
            if cname:
                clubes_opts_set.add(cname)
            if p_cl:
                paises_opts_set.add(p_cl)
            if jogos < min_j:
                continue
            if q_pais and q_pais not in _norm(p_cl):
                continue
            if q_clube and q_clube not in _norm(cname):
                continue
            if q_busca and q_busca not in _norm(cname):
                continue

            vit = int(_num(r.get("vitorias")))
            emp = int(_num(r.get("empates")))
            der = int(_num(r.get("derrotas")))
            pts = vit * 3 + emp
            gp = int(_num(r.get("gols_pro")))
            gc = int(_num(r.get("gols_contra")))
            cs = int(_num(r.get("clean_sheets")))
            cg = int(_num(r.get("clean_goals")))
            qtd_at = int(_num(r.get("qtd_atacantes")))
            gols_at = int(_num(r.get("gols_atacantes")))

            itens_all.append({
                "id_clube": cid,
                "clube": cname,
                "url_escudo": db.img_clube(cid),
                "pais": p_cl or None,
                "campeonato": r.get("campeonato"),
                "jogos": jogos,
                "pontos": pts,
                "ppg": _r(pts / jogos, 2) if jogos else None,
                "vitorias": vit,
                "pct_vitorias": _r(vit * 100.0 / jogos, 1) if jogos else None,
                "empates": emp,
                "pct_empates": _r(emp * 100.0 / jogos, 1) if jogos else None,
                "derrotas": der,
                "pct_derrotas": _r(der * 100.0 / jogos, 1) if jogos else None,
                "gols_pro": gp,
                "gols_pro_jogo": _r(gp / jogos, 2) if jogos else None,
                "gols_contra": gc,
                "gols_contra_jogo": _r(gc / jogos, 2) if jogos else None,
                "saldo_gols": gp - gc,
                # 1.2 Jogadores
                "total_jogadores": int(_num(r.get("total_jogadores"))),
                "idade_media": _r(r.get("idade_media"), 1) if r.get("idade_media") is not None else None,
                "jog_sub23": int(_num(r.get("jog_sub23"))),
                "jog_sub25": int(_num(r.get("jog_sub25"))),
                "jog_25_30": int(_num(r.get("jog_25_30"))),
                "jog_mais25": int(_num(r.get("jog_mais25"))),
                "jog_mais30": int(_num(r.get("jog_mais30"))),
                "jog_mais32": int(_num(r.get("jog_mais32"))),
                "jog_mais35": int(_num(r.get("jog_mais35"))),
                # 1.3 Gols
                "jog_distintos_gol": int(_num(r.get("jog_distintos_gol"))),
                "media_gols_atacante": _r(gols_at / qtd_at, 2) if qtd_at > 0 else None,
                "clean_sheets": cs,
                "clean_sheets_pct": _r(cs * 100.0 / jogos, 1) if jogos else None,
                "clean_goals": cg,
                "clean_goals_pct": _r(cg * 100.0 / jogos, 1) if jogos else None,
                "jog_gol_sub25": int(_num(r.get("jog_gol_sub25"))),
                "jog_gol_sub30": int(_num(r.get("jog_gol_sub30"))),
                "jog_gol_mais30": int(_num(r.get("jog_gol_mais30"))),
            })

    elif aba_n == "jogadores":
        raw = _carregar_jogadores_raw(where_tempo, cache_tag, campeonato_id)
        sort_map = _SORT_JOGADORES
        for r in raw:
            jid = int(r["id_jogador"])
            nome = mapas["jogadores"].get(jid, r.get("nome_jogador") or "")
            pos = r.get("posicao") or "Meio-campista"
            cid = r.get("id_clube_atual")
            cname = mapas["clubes"].get(int(cid), r.get("clube_atual") or "") if cid is not None else (r.get("clube_atual") or "")
            cids = [int(x) for x in (r.get("clubes_ids") or []) if x is not None]
            outros = []
            for ocid in cids:
                if cid is not None and ocid == int(cid):
                    continue
                oname = mapas["clubes"].get(ocid) or f"Clube #{ocid}"
                outros.append({"id_clube": ocid, "clube": oname, "url_escudo": db.img_clube(ocid)})
            all_clube_names = [cname] + [o["clube"] for o in outros]
            for cn in all_clube_names:
                if cn:
                    clubes_opts_set.add(cn)

            nac = r.get("nacionalidade") or ""
            pais_cl = r.get("pais_clube") or ""
            if nac:
                paises_opts_set.add(nac)
            if pais_cl:
                paises_opts_set.add(pais_cl)

            jogos = int(_num(r.get("jogos")))
            if jogos < min_j:
                continue
            if q_pais and (q_pais not in _norm(nac) and q_pais not in _norm(pais_cl)):
                continue
            if q_clube and not any(q_clube in _norm(cn) for cn in all_clube_names):
                continue
            if q_pos and q_pos not in _norm(pos):
                continue
            if q_busca and q_busca not in _norm(nome):
                continue

            if len(nomes_opts) < 300 and nome:
                nomes_opts.append(nome)

            idade = _calc_idade_dob(r.get("data_nascimento"))
            if idade is None and r.get("idade_ej") is not None:
                idade = int(float(r["idade_ej"]))

            gols = int(_num(r.get("gols")))
            assist = int(_num(r.get("assistencias")))
            pdec = int(_num(r.get("passes_decisivos")))

            itens_all.append({
                "id_jogador": jid,
                "nome_jogador": nome,
                "url_foto": db.img_jogador(jid),
                "posicao": pos,
                "nacionalidade": nac or None,
                "id_clube": int(cid) if cid is not None else None,
                "clube": cname,
                "url_escudo": db.img_clube(cid),
                "outros_clubes": outros,
                "qtd_outros_clubes": len(outros),
                "idade": idade,
                "jogos": jogos,
                # 2.1 Artilharia
                "gols": gols,
                "gols_jogo": _r(gols / jogos, 2) if jogos else None,
                "gol_vitoria": int(_num(r.get("gol_vitoria"))),
                "gol_pontuacao": int(_num(r.get("gol_pontuacao"))),
                "doublete": int(_num(r.get("doublete"))),
                "hat_trick": int(_num(r.get("hat_trick"))),
                "poker_trick": int(_num(r.get("poker_trick"))),
                "manita": int(_num(r.get("manita"))),
                "gols_6_mais": int(_num(r.get("gols_6_mais"))),
                # 2.2 Assistências
                "assistencias": assist,
                "assistencias_jogo": _r(assist / jogos, 2) if jogos else None,
                "passes_decisivos": pdec,
                "passes_decisivos_jogo": _r(pdec / jogos, 2) if jogos else None,
                "assist_2": int(_num(r.get("assist_2"))),
                "assist_3": int(_num(r.get("assist_3"))),
                "assist_4": int(_num(r.get("assist_4"))),
                "assist_5": int(_num(r.get("assist_5"))),
                "assist_6_mais": int(_num(r.get("assist_6_mais"))),
            })

    else:  # tecnicos
        raw = _carregar_tecnicos_raw(where_tempo, cache_tag, campeonato_id)
        mapa_nac_tec = queries_bq._carregar_mapa_nacionalidades_tecnicos()
        sort_map = _SORT_TECNICOS
        for r in raw:
            tid = int(r["id_tecnico"])
            nome = r.get("nome_tecnico") or ""
            cid = r.get("id_clube_atual")
            cname = mapas["clubes"].get(int(cid), r.get("clube_atual") or "") if cid is not None else (r.get("clube_atual") or "")
            cids = [int(x) for x in (r.get("clubes_ids") or []) if x is not None]
            outros = []
            for ocid in cids:
                if cid is not None and ocid == int(cid):
                    continue
                oname = mapas["clubes"].get(ocid) or f"Clube #{ocid}"
                outros.append({"id_clube": ocid, "clube": oname, "url_escudo": db.img_clube(ocid)})
            all_clube_names = [cname] + [o["clube"] for o in outros]
            for cn in all_clube_names:
                if cn:
                    clubes_opts_set.add(cn)

            pais_tec = mapa_nac_tec.get(tid) or r.get("nac_jog") or ""
            pais_cl = r.get("pais_clube") or ""
            if pais_tec:
                paises_opts_set.add(pais_tec)
            if pais_cl:
                paises_opts_set.add(pais_cl)

            jogos = int(_num(r.get("jogos")))
            if jogos < min_j:
                continue
            if q_pais and (q_pais not in _norm(pais_tec) and q_pais not in _norm(pais_cl)):
                continue
            if q_clube and not any(q_clube in _norm(cn) for cn in all_clube_names):
                continue
            if q_busca and q_busca not in _norm(nome):
                continue

            if len(nomes_opts) < 300 and nome:
                nomes_opts.append(nome)

            qtd_cl = max(1, int(_num(r.get("qtd_clubes"), 1)))
            vit = int(_num(r.get("vitorias")))
            emp = int(_num(r.get("empates")))
            der = int(_num(r.get("derrotas")))
            pts = vit * 3 + emp
            gp = int(_num(r.get("gols_pro")))
            gc = int(_num(r.get("gols_contra")))
            cs = int(_num(r.get("clean_sheets")))
            cg = int(_num(r.get("clean_goals")))
            qtd_at = int(_num(r.get("qtd_atacantes")))
            gols_at = int(_num(r.get("gols_atacantes")))

            itens_all.append({
                "id_tecnico": tid,
                "nome_tecnico": nome,
                "url_foto": db.img_tecnico(tid),
                "pais": pais_tec or None,
                "id_clube": int(cid) if cid is not None else None,
                "clube": cname,
                "url_escudo": db.img_clube(cid),
                "outros_clubes": outros,
                "qtd_outros_clubes": len(outros),
                "qtd_clubes": qtd_cl,
                "idade": _calc_idade_dob(r.get("dob_jog")),
                "jogos": jogos,
                # 3.1 Desempenho
                "jogos_por_clube": _r(jogos / qtd_cl, 1),
                "pontos": pts,
                "ppg": _r(pts / jogos, 2) if jogos else None,
                "pontos_por_clube": _r(pts / qtd_cl, 1),
                "vitorias": vit,
                "pct_vitorias": _r(vit * 100.0 / jogos, 1) if jogos else None,
                "vitorias_por_clube": _r(vit / qtd_cl, 1),
                "empates": emp,
                "pct_empates": _r(emp * 100.0 / jogos, 1) if jogos else None,
                "empates_por_clube": _r(emp / qtd_cl, 1),
                "derrotas": der,
                "pct_derrotas": _r(der * 100.0 / jogos, 1) if jogos else None,
                "derrotas_por_clube": _r(der / qtd_cl, 1),
                "gols_pro": gp,
                "gols_pro_jogo": _r(gp / jogos, 2) if jogos else None,
                "gols_pro_clube": _r(gp / qtd_cl, 1),
                "gols_contra": gc,
                "gols_contra_jogo": _r(gc / jogos, 2) if jogos else None,
                "gols_contra_clube": _r(gc / qtd_cl, 1),
                "saldo_gols": gp - gc,
                # 3.2 Gols
                "clean_sheets": cs,
                "clean_sheets_pct": _r(cs * 100.0 / jogos, 1) if jogos else None,
                "clean_goals": cg,
                "clean_goals_pct": _r(cg * 100.0 / jogos, 1) if jogos else None,
                "jog_distintos_gol": int(_num(r.get("jog_distintos_gol"))),
                "media_gols_atacante": _r(gols_at / qtd_at, 2) if qtd_at > 0 else None,
            })

    # Ordenação completa sobre todos os registros filtrados
    default_sort = _DEFAULT_SORT[(aba_n, sub_n)]
    sort_key = ordenar if ordenar in sort_map else default_sort
    sort_kind, sort_field = sort_map[sort_key]

    if sort_kind == "text":
        itens_all.sort(key=lambda x: _norm(x.get(sort_field)), reverse=reverso)
    else:
        com_v = [x for x in itens_all if x.get(sort_field) is not None]
        sem_v = [x for x in itens_all if x.get(sort_field) is None]
        com_v.sort(key=lambda x: (float(x[sort_field]), int(x.get("jogos") or 0)), reverse=reverso)
        itens_all = com_v + sem_v

    total = len(itens_all)
    total_paginas = max(1, math.ceil(total / POR_PAGINA))
    pag = max(1, min(int(pagina or 1), total_paginas))
    ini = (pag - 1) * POR_PAGINA
    pagina_itens = [
        {**it, "rank": idx}
        for idx, it in enumerate(itens_all[ini:ini + POR_PAGINA], start=ini + 1)
    ]

    return {
        "aba": aba_n,
        "subaba": sub_n,
        "modo_tempo": modo_t,
        "periodo": periodo_ativo,
        "ordenar": sort_key,
        "ordem": "desc" if reverso else "asc",
        "total": total,
        "pagina": pag,
        "por_pagina": POR_PAGINA,
        "total_paginas": total_paginas,
        "itens": pagina_itens,
        "filtros": {
            "anos": opcoes["anos"],
            "ano_padrao": opcoes["ano_padrao"],
            "temporadas": opcoes["temporadas"],
            "temporada_padrao": opcoes["temporada_padrao"],
            "paises": sorted(paises_opts_set),
            "ligas": opcoes["ligas"],
            "clubes": sorted(clubes_opts_set),
            "posicoes": opcoes["posicoes"],
            "nomes": nomes_opts,
        },
    }
