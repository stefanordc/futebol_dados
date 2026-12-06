"""Simulador Profissional de Transferência (Liga + Divisão + Clube Destino + Corredor Histórico).

Projeta o rendimento esperado de um atleta ao se transferir para uma nova liga, divisão e clube:
  1. Dificuldade competitiva da liga destino vs origem (incluindo ajuste por divisão)
  2. Ecossistema e força do clube destino vs origem (ex.: Atlético-MG -> Real Madrid:
     liga mais difícil, porém clube muito superior que eleva o entorno tático)
  3. Precedentes históricos reais da MESMA POSIÇÃO que fizeram a MESMA TRAJETÓRIA
     (País Origem -> País Destino), com peso e destaque especial para quem foi ao
     MESMO CLUBE DE DESTINO
  4. Curva etária + calibração conservadora ("melhor errar para menos do que para mais,
     sem subestimar atletas de alto nível")
  5. Projeção Ano 1 (Adaptação) vs Ano 2–3 (Consolidado) + métricas por 90 + aderência ao elenco.
"""

from __future__ import annotations

import math
from typing import Any

import analytics_contexto
import analytics_talentos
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


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def opcoes_transferencia(
    campeonato_id: int | None = None,
    divisao: int | None = None,
) -> dict[str, Any]:
    """Lista ligas (com força e divisão) e clubes filtráveis automaticamente por liga + divisão."""
    forca_ligas = analytics_contexto.obter_forca_ligas()
    forca_clubes = analytics_contexto.obter_forca_clubes()

    ligas = sorted(
        [
            {
                **info,
                "url_logo": db.img_liga(cid),
            }
            for cid, info in forca_ligas.items()
        ],
        key=lambda x: (-x["forca"], x["pais"], x["campeonato"] or ""),
    )

    clubes = []
    for cl in forca_clubes.values():
        if not cl.get("id_campeonato"):
            continue
        if campeonato_id is not None and int(cl["id_campeonato"]) != int(campeonato_id):
            continue
        if divisao is not None and int(cl.get("divisao") or 1) != int(divisao):
            continue
        clubes.append(cl)

    clubes.sort(key=lambda x: (-x["forca_clube"], x["clube"] or ""))
    divisoes_disponiveis = sorted({int(c.get("divisao") or 1) for c in clubes}) if clubes else [1]

    return {
        "ligas": ligas,
        "clubes": clubes,
        "divisoes_disponiveis": divisoes_disponiveis,
    }


def _buscar_precedentes_internacionais(
    pais_origem: str,
    pais_destino: str,
    posicao: str,
    id_clube_destino: int | None,
    id_jogador_excluir: int,
) -> list[dict[str, Any]]:
    """Detecta transições cronológicas reais (stint em `pais_origem` -> stint seguinte em `pais_destino`)
    para atletas da mesma posição, preservando exatamente os números pré e pós-transferência.
    """
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    sql = f"""
        WITH jog_partidas AS (
          SELECT
            ej.id_jogador,
            ej.data_partida,
            ej.id_jogo,
            ej.temporada,
            ej.posicao,
            ej.id_clube,
            ej.clube,
            j.id_campeonato,
            j.campeonato,
            j.pais,
            COALESCE(j.divisao, 1) AS divisao,
            ej.idade_na_partida,
            COALESCE(ej.minutos_jogados, 0) AS minutos,
            ej.rating,
            COALESCE(ej.gols, 0) AS gols,
            COALESCE(ej.xg, 0) AS xg,
            COALESCE(ej.assistencias, 0) AS assistencias,
            COALESCE(ej.xa, 0) AS xa,
            COALESCE(ej.passes_decisivos, 0) AS kp,
            COALESCE(ej.dribles_certos, 0) AS dribles,
            COALESCE(ej.desarmes_ganhos, 0) + COALESCE(ej.interceptacoes, 0) AS des_int,
            COALESCE(ej.defesas_goleiro, 0) AS defesas
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          WHERE ej.id_jogador IS NOT NULL
            AND ej.id_jogador != {db.sql_int(id_jogador_excluir)}
            AND COALESCE(ej.minutos_jogados, 0) > 0
            AND j.pais IS NOT NULL
        ),
        candidatos AS (
          SELECT id_jogador
          FROM jog_partidas
          WHERE pais IN ({db.sql_str(pais_origem)}, {db.sql_str(pais_destino)})
          GROUP BY 1
          HAVING COUNTIF(pais = {db.sql_str(pais_origem)}) >= 4
             AND COUNTIF(pais = {db.sql_str(pais_destino)}) >= 4
        ),
        ord AS (
          SELECT
            p.*,
            LAG(p.pais) OVER (PARTITION BY p.id_jogador ORDER BY p.data_partida ASC, p.id_jogo ASC) AS prev_pais
          FROM jog_partidas p
          JOIN candidatos c ON c.id_jogador = p.id_jogador
        ),
        stints_raw AS (
          SELECT
            *,
            SUM(IF(prev_pais IS NULL OR pais != prev_pais, 1, 0))
              OVER (PARTITION BY id_jogador ORDER BY data_partida ASC, id_jogo ASC) AS stint_seq
          FROM ord
        ),
        stints AS (
          SELECT
            id_jogador,
            stint_seq,
            ANY_VALUE(pais) AS pais,
            ARRAY_AGG(posicao IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS posicao,
            ARRAY_AGG(id_clube ORDER BY data_partida DESC LIMIT 1)[OFFSET(0)] AS id_clube_fim,
            ARRAY_AGG(clube ORDER BY data_partida DESC LIMIT 1)[OFFSET(0)] AS clube_fim,
            ARRAY_AGG(id_clube ORDER BY data_partida ASC LIMIT 1)[OFFSET(0)] AS id_clube_ini,
            ARRAY_AGG(clube ORDER BY data_partida ASC LIMIT 1)[OFFSET(0)] AS clube_ini,
            ARRAY_AGG(campeonato ORDER BY data_partida DESC LIMIT 1)[OFFSET(0)] AS campeonato_fim,
            ARRAY_AGG(campeonato ORDER BY data_partida ASC LIMIT 1)[OFFSET(0)] AS campeonato_ini,
            ARRAY_AGG(temporada ORDER BY data_partida DESC LIMIT 1)[OFFSET(0)] AS temp_fim,
            ARRAY_AGG(temporada ORDER BY data_partida ASC LIMIT 1)[OFFSET(0)] AS temp_ini,
            MIN(data_partida) AS d_ini,
            MAX(data_partida) AS d_fim,
            AVG(idade_na_partida) AS idade_media,
            MAX(idade_na_partida) AS idade_fim,
            MIN(idade_na_partida) AS idade_ini,
            COUNT(*) AS jogos,
            SUM(minutos) AS total_minutos,
            AVG(rating) AS rating,
            SUM(gols) * 90.0 / NULLIF(SUM(minutos), 0) AS gols_p90,
            SUM(xg) * 90.0 / NULLIF(SUM(minutos), 0) AS xg_p90,
            SUM(assistencias) * 90.0 / NULLIF(SUM(minutos), 0) AS assist_p90,
            SUM(xa) * 90.0 / NULLIF(SUM(minutos), 0) AS xa_p90,
            SUM(kp) * 90.0 / NULLIF(SUM(minutos), 0) AS kp_p90,
            SUM(dribles) * 90.0 / NULLIF(SUM(minutos), 0) AS drib_p90,
            SUM(des_int) * 90.0 / NULLIF(SUM(minutos), 0) AS des_int_p90,
            SUM(defesas) * 90.0 / NULLIF(SUM(minutos), 0) AS defesas_p90
          FROM stints_raw
          GROUP BY 1, 2
          HAVING SUM(minutos) >= 270
        ),
        pares AS (
          SELECT
            a.id_jogador,
            a.posicao,
            a.id_clube_fim AS id_clube_origem,
            a.clube_fim AS clube_origem,
            a.campeonato_fim AS liga_origem,
            a.temp_fim AS temp_origem,
            a.idade_fim AS idade_transferencia,
            a.jogos AS jogos_antes,
            a.total_minutos AS min_antes,
            a.rating AS rating_antes,
            a.gols_p90 AS gols_p90_antes,
            a.xg_p90 AS xg_p90_antes,
            a.assist_p90 AS assist_p90_antes,
            a.xa_p90 AS xa_p90_antes,
            a.kp_p90 AS kp_p90_antes,
            a.drib_p90 AS drib_p90_antes,
            a.des_int_p90 AS des_int_p90_antes,
            b.id_clube_ini AS id_clube_destino,
            b.clube_ini AS clube_destino,
            b.campeonato_ini AS liga_destino,
            b.temp_ini AS temp_destino,
            b.jogos AS jogos_depois,
            b.total_minutos AS min_depois,
            b.rating AS rating_depois,
            b.gols_p90 AS gols_p90_depois,
            b.xg_p90 AS xg_p90_depois,
            b.assist_p90 AS assist_p90_depois,
            b.xa_p90 AS xa_p90_depois,
            b.kp_p90 AS kp_p90_depois,
            b.drib_p90 AS drib_p90_depois,
            b.des_int_p90 AS des_int_p90_depois,
            (b.stint_seq - a.stint_seq) AS salto_stint,
            ROW_NUMBER() OVER (PARTITION BY a.id_jogador ORDER BY (b.stint_seq - a.stint_seq) ASC, b.d_ini ASC) AS rn
          FROM stints a
          JOIN stints b
            ON b.id_jogador = a.id_jogador
           AND b.stint_seq > a.stint_seq
           AND b.stint_seq <= a.stint_seq + 2
           AND DATE_DIFF(b.d_ini, a.d_fim, DAY) <= 900
          WHERE a.pais = {db.sql_str(pais_origem)}
            AND b.pais = {db.sql_str(pais_destino)}
            AND (a.posicao = {db.sql_str(posicao)} OR b.posicao = {db.sql_str(posicao)})
            AND a.rating IS NOT NULL
            AND b.rating IS NOT NULL
        )
        SELECT
          p.* EXCEPT (rn),
          COALESCE(jog.nome_jogador, CAST(p.id_jogador AS STRING)) AS nome_jogador,
          COALESCE(co.clube, p.clube_origem) AS clube_origem_of,
          COALESCE(cd.clube, p.clube_destino) AS clube_destino_of
        FROM pares p
        LEFT JOIN {t_jog} jog ON jog.id_jogador = p.id_jogador
        LEFT JOIN {t_cl} co ON co.id_clube = p.id_clube_origem
        LEFT JOIN {t_cl} cd ON cd.id_clube = p.id_clube_destino
        WHERE p.rn = 1
        ORDER BY p.min_depois DESC
        LIMIT 80
    """
    cache_k = f"transf_corr_{pais_origem}_{pais_destino}_{posicao}"
    rows = db.query(sql, cache_key=cache_k)

    out = []
    for r in rows:
        if int(r["id_jogador"]) == int(id_jogador_excluir):
            continue
        rat_a = _num(r.get("rating_antes"))
        rat_d = _num(r.get("rating_depois"))
        delta_rat = round(rat_d - rat_a, 2)
        mesmo_clube = (id_clube_destino is not None and r.get("id_clube_destino") is not None and int(r["id_clube_destino"]) == int(id_clube_destino))
        status_adap = (
            "Evoluiu" if delta_rat >= 0.08 else
            "Manteve nível" if delta_rat >= -0.10 else
            "Teve dificuldade"
        )
        out.append({
            "id_jogador": int(r["id_jogador"]),
            "nome_jogador": r.get("nome_jogador"),
            "url_foto": db.img_jogador(r["id_jogador"]),
            "posicao": r.get("posicao") or posicao,
            "id_clube_origem": r.get("id_clube_origem"),
            "clube_origem": r.get("clube_origem_of") or r.get("clube_origem"),
            "url_escudo_origem": db.img_clube(r.get("id_clube_origem")),
            "liga_origem": r.get("liga_origem"),
            "temp_origem": r.get("temp_origem"),
            "id_clube_destino": r.get("id_clube_destino"),
            "clube_destino": r.get("clube_destino_of") or r.get("clube_destino"),
            "url_escudo_destino": db.img_clube(r.get("id_clube_destino")),
            "liga_destino": r.get("liga_destino"),
            "temp_destino": r.get("temp_destino"),
            "idade_transferencia": int(math.floor(float(r["idade_transferencia"]))) if r.get("idade_transferencia") else None,
            "min_antes": int(_num(r.get("min_antes"))),
            "min_depois": int(_num(r.get("min_depois"))),
            "rating_antes": round(rat_a, 2),
            "rating_depois": round(rat_d, 2),
            "delta_rating": delta_rat,
            "gols_p90_antes": _r(r.get("gols_p90_antes"), 2),
            "gols_p90_depois": _r(r.get("gols_p90_depois"), 2),
            "xg_p90_antes": _r(r.get("xg_p90_antes"), 2),
            "xg_p90_depois": _r(r.get("xg_p90_depois"), 2),
            "assist_p90_antes": _r(r.get("assist_p90_antes"), 2),
            "assist_p90_depois": _r(r.get("assist_p90_depois"), 2),
            "xa_p90_antes": _r(r.get("xa_p90_antes"), 2),
            "xa_p90_depois": _r(r.get("xa_p90_depois"), 2),
            "kp_p90_antes": _r(r.get("kp_p90_antes"), 2),
            "kp_p90_depois": _r(r.get("kp_p90_depois"), 2),
            "drib_p90_antes": _r(r.get("drib_p90_antes"), 2),
            "drib_p90_depois": _r(r.get("drib_p90_depois"), 2),
            "des_int_p90_antes": _r(r.get("des_int_p90_antes"), 2),
            "des_int_p90_depois": _r(r.get("des_int_p90_depois"), 2),
            "mesmo_clube_destino": mesmo_clube,
            "status_adaptacao": status_adap,
            "direto": int(_num(r.get("salto_stint"), 1)) == 1,
        })
    return out


def _buscar_precedentes_domesticos(
    pais: str,
    posicao: str,
    id_clube_destino: int | None,
    id_jogador_excluir: int,
) -> list[dict[str, Any]]:
    """Precedentes para transferências dentro do mesmo país (destacando chegadas ao mesmo clube destino)."""
    if not id_clube_destino:
        return []
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    sql = f"""
        WITH jog_cl AS (
          SELECT
            ej.id_jogador,
            ej.id_clube,
            ANY_VALUE(ej.clube) AS clube,
            ARRAY_AGG(ej.posicao IGNORE NULLS ORDER BY ej.data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS posicao,
            ARRAY_AGG(ej.campeonato ORDER BY ej.data_partida DESC LIMIT 1)[OFFSET(0)] AS liga,
            ARRAY_AGG(ej.temporada ORDER BY ej.data_partida ASC LIMIT 1)[OFFSET(0)] AS temp_ini,
            ARRAY_AGG(ej.temporada ORDER BY ej.data_partida DESC LIMIT 1)[OFFSET(0)] AS temp_fim,
            MIN(ej.data_partida) AS d_ini,
            MAX(ej.data_partida) AS d_fim,
            MAX(ej.idade_na_partida) AS idade_fim,
            SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
            AVG(ej.rating) AS rating,
            SUM(COALESCE(ej.gols, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS gols_p90,
            SUM(COALESCE(ej.xg, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS xg_p90,
            SUM(COALESCE(ej.assistencias, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS assist_p90,
            SUM(COALESCE(ej.xa, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS xa_p90,
            SUM(COALESCE(ej.passes_decisivos, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS kp_p90,
            SUM(COALESCE(ej.dribles_certos, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS drib_p90,
            SUM(COALESCE(ej.desarmes_ganhos, 0) + COALESCE(ej.interceptacoes, 0)) * 90.0 / NULLIF(SUM(ej.minutos_jogados), 0) AS des_int_p90
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          WHERE j.pais = {db.sql_str(pais)}
            AND ej.id_jogador != {db.sql_int(id_jogador_excluir)}
            AND COALESCE(ej.minutos_jogados, 0) > 0
          GROUP BY 1, 2
          HAVING SUM(COALESCE(ej.minutos_jogados, 0)) >= 270
        ),
        pares AS (
          SELECT
            a.id_jogador,
            a.posicao,
            a.id_clube AS id_clube_origem,
            a.clube AS clube_origem,
            a.liga AS liga_origem,
            a.temp_fim AS temp_origem,
            a.idade_fim AS idade_transferencia,
            a.minutos AS min_antes,
            a.rating AS rating_antes,
            a.gols_p90 AS gols_p90_antes,
            a.xg_p90 AS xg_p90_antes,
            a.assist_p90 AS assist_p90_antes,
            a.xa_p90 AS xa_p90_antes,
            a.kp_p90 AS kp_p90_antes,
            a.drib_p90 AS drib_p90_antes,
            a.des_int_p90 AS des_int_p90_antes,
            b.id_clube AS id_clube_destino,
            b.clube AS clube_destino,
            b.liga AS liga_destino,
            b.temp_ini AS temp_destino,
            b.minutos AS min_depois,
            b.rating AS rating_depois,
            b.gols_p90 AS gols_p90_depois,
            b.xg_p90 AS xg_p90_depois,
            b.assist_p90 AS assist_p90_depois,
            b.xa_p90 AS xa_p90_depois,
            b.kp_p90 AS kp_p90_depois,
            b.drib_p90 AS drib_p90_depois,
            b.des_int_p90 AS des_int_p90_depois,
            ROW_NUMBER() OVER (PARTITION BY a.id_jogador ORDER BY a.d_fim DESC) AS rn
          FROM jog_cl a
          JOIN jog_cl b ON b.id_jogador = a.id_jogador AND b.id_clube != a.id_clube AND b.d_ini > a.d_ini
          WHERE b.id_clube = {db.sql_int(id_clube_destino)}
            AND (a.posicao = {db.sql_str(posicao)} OR b.posicao = {db.sql_str(posicao)})
            AND a.rating IS NOT NULL AND b.rating IS NOT NULL
        )
        SELECT
          p.* EXCEPT (rn),
          COALESCE(jog.nome_jogador, CAST(p.id_jogador AS STRING)) AS nome_jogador,
          COALESCE(co.clube, p.clube_origem) AS clube_origem_of,
          COALESCE(cd.clube, p.clube_destino) AS clube_destino_of
        FROM pares p
        LEFT JOIN {t_jog} jog ON jog.id_jogador = p.id_jogador
        LEFT JOIN {t_cl} co ON co.id_clube = p.id_clube_origem
        LEFT JOIN {t_cl} cd ON cd.id_clube = p.id_clube_destino
        WHERE p.rn = 1
        ORDER BY p.min_depois DESC
        LIMIT 30
    """
    rows = db.query(sql, cache_key=f"transf_dom_{pais}_{id_clube_destino}_{posicao}")
    out = []
    for r in rows:
        rat_a = _num(r.get("rating_antes"))
        rat_d = _num(r.get("rating_depois"))
        delta_rat = round(rat_d - rat_a, 2)
        out.append({
            "id_jogador": int(r["id_jogador"]),
            "nome_jogador": r.get("nome_jogador"),
            "url_foto": db.img_jogador(r["id_jogador"]),
            "posicao": r.get("posicao") or posicao,
            "id_clube_origem": r.get("id_clube_origem"),
            "clube_origem": r.get("clube_origem_of") or r.get("clube_origem"),
            "url_escudo_origem": db.img_clube(r.get("id_clube_origem")),
            "liga_origem": r.get("liga_origem"),
            "temp_origem": r.get("temp_origem"),
            "id_clube_destino": r.get("id_clube_destino"),
            "clube_destino": r.get("clube_destino_of") or r.get("clube_destino"),
            "url_escudo_destino": db.img_clube(r.get("id_clube_destino")),
            "liga_destino": r.get("liga_destino"),
            "temp_destino": r.get("temp_destino"),
            "idade_transferencia": int(math.floor(float(r["idade_transferencia"]))) if r.get("idade_transferencia") else None,
            "min_antes": int(_num(r.get("min_antes"))),
            "min_depois": int(_num(r.get("min_depois"))),
            "rating_antes": round(rat_a, 2),
            "rating_depois": round(rat_d, 2),
            "delta_rating": delta_rat,
            "gols_p90_antes": _r(r.get("gols_p90_antes"), 2),
            "gols_p90_depois": _r(r.get("gols_p90_depois"), 2),
            "xg_p90_antes": _r(r.get("xg_p90_antes"), 2),
            "xg_p90_depois": _r(r.get("xg_p90_depois"), 2),
            "assist_p90_antes": _r(r.get("assist_p90_antes"), 2),
            "assist_p90_depois": _r(r.get("assist_p90_depois"), 2),
            "xa_p90_antes": _r(r.get("xa_p90_antes"), 2),
            "xa_p90_depois": _r(r.get("xa_p90_depois"), 2),
            "kp_p90_antes": _r(r.get("kp_p90_antes"), 2),
            "kp_p90_depois": _r(r.get("kp_p90_depois"), 2),
            "drib_p90_antes": _r(r.get("drib_p90_antes"), 2),
            "drib_p90_depois": _r(r.get("drib_p90_depois"), 2),
            "des_int_p90_antes": _r(r.get("des_int_p90_antes"), 2),
            "des_int_p90_depois": _r(r.get("des_int_p90_depois"), 2),
            "mesmo_clube_destino": True,
            "status_adaptacao": "Evoluiu" if delta_rat >= 0.08 else ("Manteve nível" if delta_rat >= -0.10 else "Teve dificuldade"),
            "direto": True,
        })
    return out


def simular_transferencia(
    id_jogador: int,
    campeonato_destino_id: int,
    divisao_destino: int = 1,
    clube_destino_id: int | None = None,
) -> dict[str, Any] | None:
    """Projeta o desempenho do jogador em uma transferência para uma liga, divisão e clube."""
    indice = analytics_talentos.obter_indice_talentos()["por_id"]
    atleta = indice.get(int(id_jogador))
    if not atleta:
        return None

    forca_ligas = analytics_contexto.obter_forca_ligas()
    forca_clubes = analytics_contexto.obter_forca_clubes()

    liga_dest = forca_ligas.get(int(campeonato_destino_id))
    if not liga_dest:
        return None

    div_dest = max(1, int(divisao_destino or liga_dest.get("divisao") or 1))
    forca_liga_dest = analytics_contexto.forca_liga_ajustada(campeonato_destino_id, div_dest)

    # Contexto de origem do jogador
    id_liga_orig = atleta.get("id_campeonato")
    div_orig = int(atleta.get("divisao") or 1)
    forca_liga_orig = analytics_contexto.forca_liga_ajustada(id_liga_orig, div_orig)
    liga_orig = forca_ligas.get(id_liga_orig) if id_liga_orig else None
    pais_orig = atleta.get("pais_liga") or (liga_orig.get("pais") if liga_orig else None) or ""
    pais_dest = liga_dest.get("pais") or ""

    clube_orig = forca_clubes.get(atleta.get("id_clube")) if atleta.get("id_clube") else None
    clube_dest = forca_clubes.get(int(clube_destino_id)) if clube_destino_id else None

    forca_clube_orig = clube_orig["forca_clube"] if clube_orig else forca_liga_orig
    dom_orig = clube_orig["dominancia_local"] if clube_orig else 0.0
    rat_col_orig = clube_orig["rating_coletivo"] if clube_orig else 6.90
    posse_orig = clube_orig["posse_media"] if clube_orig else 50.0
    xg_orig = clube_orig["xg_pro_jogo"] if clube_orig else 1.30

    if clube_dest:
        # Ajusta força do clube se o usuário simulou divisão diferente da atual do clube
        diff_div_cl = div_dest - int(clube_dest.get("divisao") or 1)
        forca_clube_dest = _clamp(clube_dest["forca_clube"] - diff_div_cl * 10.0, 35.0, 99.0)
        dom_dest = clube_dest["dominancia_local"]
        rat_col_dest = clube_dest["rating_coletivo"]
        rat_tit_dest = clube_dest["rating_titulares"]
        posse_dest = clube_dest["posse_media"]
        xg_dest = clube_dest["xg_pro_jogo"]
        nome_clube_dest = clube_dest["clube"]
    else:
        forca_clube_dest = forca_liga_dest
        dom_dest = 0.0
        rat_col_dest = liga_dest.get("rating_medio") or 6.92
        rat_tit_dest = rat_col_dest
        posse_dest = 50.0
        xg_dest = 1.35
        nome_clube_dest = f"Clube médio ({liga_dest['campeonato']} · {div_dest}ª Div.)"

    # 1. Busca precedentes históricos reais do corredor (País Origem -> País Destino, mesma posição)
    pos = atleta["posicao"]
    eh_internacional = bool(pais_orig and pais_dest and pais_orig != pais_dest)
    if eh_internacional:
        precedentes = _buscar_precedentes_internacionais(
            pais_orig, pais_dest, pos, clube_destino_id, int(id_jogador)
        )
    else:
        precedentes = _buscar_precedentes_domesticos(
            pais_dest or pais_orig, pos, clube_destino_id, int(id_jogador)
        )

    # Ordena precedentes: MESMO CLUBE DESTINO primeiro, depois maior proximidade de rating/idade e minutos
    rat_atual = float(atleta.get("rating") or 6.80)
    score_atual = float(atleta.get("score_atual") or 60.0)
    idade_atual = atleta.get("idade") or 23

    def _peso_precedente(p: dict[str, Any]) -> float:
        w_clube = 2.6 if p["mesmo_clube_destino"] else 1.0
        w_dir = 1.2 if p.get("direto") else 0.75
        w_min = min(1.0, math.sqrt(min(p["min_antes"], p["min_depois"]) / 1200.0))
        diff_r = abs(p["rating_antes"] - rat_atual)
        w_rat = max(0.35, 1.0 - diff_r / 1.2)
        return w_clube * w_dir * w_min * w_rat

    precedentes.sort(
        key=lambda p: (1 if p["mesmo_clube_destino"] else 0, _peso_precedente(p), p["min_depois"]),
        reverse=True,
    )

    precedentes_mesmo_clube = [p for p in precedentes if p["mesmo_clube_destino"]]

    # Estatísticas do corredor histórico
    n_prec = len(precedentes)
    n_mesmo_clube = len(precedentes_mesmo_clube)
    if n_prec > 0:
        pesos_p = [_peso_precedente(p) for p in precedentes]
        soma_w = sum(pesos_p) or 1.0
        delta_rat_corredor_raw = sum(p["delta_rating"] * w for p, w in zip(precedentes, pesos_p)) / soma_w
        pct_evoluiu = round(sum(1 for p in precedentes if p["status_adaptacao"] == "Evoluiu") / n_prec * 100.0, 1)
        pct_manteve = round(sum(1 for p in precedentes if p["status_adaptacao"] == "Manteve nível") / n_prec * 100.0, 1)
        pct_dificuldade = round(sum(1 for p in precedentes if p["status_adaptacao"] == "Teve dificuldade") / n_prec * 100.0, 1)
    else:
        delta_rat_corredor_raw = 0.0
        pct_evoluiu = pct_manteve = pct_dificuldade = None

    # =========================================================================
    # 2. MODELO ESTRUTURAL + EMPÍRICO (CALIBRAÇÃO CONSERVADORA)
    # =========================================================================
    diff_liga = forca_liga_dest - forca_liga_orig
    diff_clube = forca_clube_dest - forca_clube_orig
    diff_dom = dom_dest - dom_orig

    # A) Impacto da Dificuldade da Liga (assimétrico: subir de liga exige mais; descer ajuda moderadamente)
    if diff_liga >= 0:
        delta_liga_rat = -0.0125 * diff_liga
        delta_liga_score = -0.34 * diff_liga
    else:
        delta_liga_rat = -0.0085 * diff_liga
        delta_liga_score = -0.22 * diff_liga

    # B) Impacto do Ecossistema do Clube Destino (ex.: Real Madrid eleva suporte tático sobre Atlético-MG)
    # Dominância local + qualidade coletiva do clube destino vs origem
    delta_clube_rat = _clamp(
        0.0110 * diff_dom + 0.30 * (rat_col_dest - rat_col_orig),
        -0.18,
        0.21,
    )
    delta_clube_score = _clamp(
        0.32 * diff_dom + 0.14 * max(0.0, diff_clube - max(0.0, diff_liga)),
        -4.5,
        5.8,
    )

    # C) Ajuste Empírico dos Precedentes do Corredor (Empirical Bayes shrinkage)
    # Se há precedentes reais (especialmente no mesmo clube), eles corrigem o modelo estrutural
    delta_estrutural_rat = delta_liga_rat + delta_clube_rat
    if n_prec > 0:
        n_eff = n_prec + 1.5 * n_mesmo_clube
        w_corr = _clamp(n_eff / (n_eff + 7.5), 0.0, 0.58)
        # Se precedentes tiveram mais dificuldade que o estrutural, aceita mais peso (conservadorismo);
        # se tiveram desempenho melhor (ex: Militão/Vini/Rodrygo no Real Madrid), incorpora com moderação
        diff_emp = delta_rat_corredor_raw - delta_estrutural_rat
        fator_conserv = 0.85 if diff_emp < 0 else 0.65
        delta_corredor_rat = _clamp(w_corr * diff_emp * fator_conserv, -0.18, 0.14)
    else:
        w_corr = 0.0
        delta_corredor_rat = 0.0

    delta_corredor_score = round(delta_corredor_rat * 24.0, 1)

    # D) Fator de Adaptação Ano 1 (choque de país/idioma/intensidade + calibragem conservadora)
    friccao_ano1_rat = 0.0
    if eh_internacional:
        friccao_ano1_rat -= 0.055
    if diff_liga >= 6.0:
        friccao_ano1_rat -= min(0.08, (diff_liga - 4.0) * 0.0045)
    # Jovens <= 20 anos saltando para liga muito superior têm adaptação inicial ligeiramente mais lenta
    if idade_atual <= 20 and diff_liga >= 8.0:
        friccao_ano1_rat -= 0.035
    # Amostra pequena (< 900 min) recebe desconto conservador extra
    if atleta["minutos"] < analytics_contexto.MIN_MINUTOS_TREINO:
        friccao_ano1_rat -= 0.04

    friccao_ano1_score = round(friccao_ano1_rat * 24.0, 1)

    # E) Curva Etária nos próximos 2–3 anos (usando o motor empírico ±1 ano!)
    proj_idade = analytics_talentos.analisar_pares_e_projecao_idade(int(id_jogador), limite_pares=3)
    curva = proj_idade.get("curva_empirica") or []
    delta_idade_score_2a = 0.0
    delta_idade_rat_2a = 0.0
    if len(curva) >= 3:
        delta_idade_score_2a = (curva[2]["esperado"] - curva[0]["esperado"]) * 0.85
        if curva[2].get("rating_esperado") and curva[0].get("rating_esperado"):
            delta_idade_rat_2a = (curva[2]["rating_esperado"] - curva[0]["rating_esperado"]) * 0.85
    elif idade_atual <= 23:
        delta_idade_score_2a = 2.2
        delta_idade_rat_2a = 0.06
    elif idade_atual >= 31:
        delta_idade_score_2a = -2.2
        delta_idade_rat_2a = -0.07

    # =========================================================================
    # 3. RESULTADOS PROJETADOS (ANO 1 ADAPTAÇÃO vs ANO 2–3 CONSOLIDADO)
    # =========================================================================
    rat_ano1 = _clamp(rat_atual + delta_liga_rat + delta_clube_rat + delta_corredor_rat + friccao_ano1_rat, 5.85, 8.20)
    score_ano1 = _clamp(score_atual + delta_liga_score + delta_clube_score + delta_corredor_score + friccao_ano1_score, 32.0, 96.5)

    # No Ano 2-3 a fricção de adaptação se dissipa (~75%) e entra a evolução/manutenção etária
    rat_cons = _clamp(
        rat_atual + delta_liga_rat + delta_clube_rat + delta_corredor_rat + (friccao_ano1_rat * 0.25) + delta_idade_rat_2a,
        5.85,
        8.35,
    )
    score_cons = _clamp(
        score_atual + delta_liga_score + delta_clube_score + delta_corredor_score + (friccao_ano1_score * 0.25) + delta_idade_score_2a,
        32.0,
        97.5,
    )

    # Banda de incerteza (Conservador / Esperado / Teto)
    incerteza_score = 3.2 + (0.09 * abs(diff_liga)) + (1.4 if eh_internacional else 0.0) + (1.8 if atleta["minutos"] < 900 else 0.0)
    incerteza_score = min(9.5, incerteza_score)
    incerteza_rat = round(incerteza_score * 0.032, 2)

    # =========================================================================
    # 4. PROJEÇÃO DE MÉTRICAS POR 90 MINUTOS NO NOVO CLUBE
    # =========================================================================
    # Fatores de tradução por tipo de métrica:
    # - Produção ofensiva (gols/xG/assist/xA): sensível à dificuldade da liga E ao ataque do clube destino (xG/jogo)
    # - Criação/Passes: sensível à posse de bola do clube destino
    # - Ações defensivas: clubes muito dominantes (alta posse) têm menos volume bruto de cortes/desarmes, porém maior eficiência
    fator_liga_off = _clamp(1.0 - (diff_liga * 0.0115), 0.68, 1.28)
    fator_clube_off = _clamp(math.pow(max(0.65, xg_dest / max(0.75, xg_orig)), 0.45), 0.80, 1.28)
    fator_clube_posse = _clamp(math.pow(max(0.75, posse_dest / max(35.0, posse_orig)), 0.55), 0.84, 1.22)
    fator_clube_def = _clamp(math.pow(max(0.75, posse_orig / max(35.0, posse_dest)), 0.35), 0.84, 1.18)

    # Leve amortecimento conservador no Ano 1
    conserv_off = 0.94 if (diff_liga > 4 or eh_internacional) else 0.98
    mult_off = _clamp(fator_liga_off * fator_clube_off * conserv_off, 0.62, 1.32)
    mult_cri = _clamp(fator_liga_off * fator_clube_posse * conserv_off, 0.68, 1.28)
    mult_def = _clamp((1.0 - max(0.0, diff_liga) * 0.004) * fator_clube_def, 0.74, 1.20)

    p90 = atleta.get("p90") or {}

    def _proj_m(label: str, atual: float | None, mult: float, digits: int = 2, sufixo: str = "") -> dict[str, Any]:
        val_a = float(atual or 0.0)
        val_p = val_a * mult
        delta = val_p - val_a
        pct = ((val_p - val_a) / val_a * 100.0) if val_a > 0.01 else 0.0
        return {
            "label": label,
            "atual": _r(val_a, digits),
            "projetado": _r(val_p, digits),
            "delta": _r(delta, digits),
            "delta_pct": _r(pct, 1),
            "sufixo": sufixo,
        }

    if pos == "Atacante":
        metricas_proj = [
            _proj_m("Gols / 90", p90.get("gols"), mult_off),
            _proj_m("xG / 90", p90.get("xg"), mult_off),
            _proj_m("Assistências / 90", p90.get("assistencias"), mult_cri),
            _proj_m("xA / 90", p90.get("xa"), mult_cri),
            _proj_m("Finalizações / 90", p90.get("finalizacoes"), mult_off),
            _proj_m("Dribles Certos / 90", p90.get("dribles_certos"), _clamp(fator_liga_off * 0.98, 0.72, 1.18)),
        ]
    elif pos == "Meio-campista":
        metricas_proj = [
            _proj_m("Passes Decisivos / 90", p90.get("passes_decisivos"), mult_cri),
            _proj_m("xA / 90", p90.get("xa"), mult_cri),
            _proj_m("Gols + Assist. / 90", p90.get("ga"), mult_off),
            _proj_m("Passes Certos / 90", p90.get("passes_certos"), fator_clube_posse, 1),
            _proj_m("Ações Progressivas / 90", p90.get("acoes_progressivas"), mult_cri),
            _proj_m("Ações Defensivas / 90", p90.get("acoes_defensivas"), mult_def),
        ]
    elif pos == "Defensor":
        metricas_proj = [
            _proj_m("Ações Defensivas / 90", p90.get("acoes_defensivas"), mult_def),
            _proj_m("Desarmes Ganhos / 90", p90.get("desarmes_ganhos"), mult_def),
            _proj_m("Interceptações / 90", p90.get("interceptacoes"), mult_def),
            _proj_m("Passes Certos / 90", p90.get("passes_certos"), fator_clube_posse, 1),
            _proj_m("Ações Progressivas / 90", p90.get("acoes_progressivas"), mult_cri),
            _proj_m("Duelos Ganhos / 90", p90.get("duelos_ganhos"), _clamp(1.0 - diff_liga * 0.005, 0.80, 1.15)),
        ]
    else:  # Goleiro
        fator_gk = _clamp(max(0.70, (clube_dest["xg_contra_jogo"] if clube_dest else 1.25) / max(0.75, clube_orig["xg_contra_jogo"] if clube_orig else 1.25)), 0.72, 1.30)
        metricas_proj = [
            _proj_m("Defesas / 90", p90.get("defesas"), fator_gk),
            _proj_m("Gols Evitados / 90", p90.get("gols_evitados"), _clamp(1.0 - max(0.0, diff_liga) * 0.008, 0.78, 1.15)),
            _proj_m("Gols Sofridos / 90", p90.get("gols_sofridos"), fator_gk),
            _proj_m("Passes Certos / 90", p90.get("passes_certos"), fator_clube_posse, 1),
        ]

    # =========================================================================
    # 5. ADERÊNCIA AO ELENCO & RISCO DE ADAPTAÇÃO
    # =========================================================================
    gap_titular = rat_ano1 - rat_tit_dest
    if gap_titular >= 0.08:
        papel_esperado = "Titular Imediato / Impacto Direto"
        cor_papel = "#4ad7a0"
        prob_titular = int(_clamp(78 + gap_titular * 45, 75, 95))
    elif gap_titular >= -0.08:
        papel_esperado = "Briga Direta por Titularidade"
        cor_papel = "#75bef5"
        prob_titular = int(_clamp(58 + gap_titular * 120, 45, 76))
    elif gap_titular >= -0.22:
        papel_esperado = "Rotação / Adaptação Gradual"
        cor_papel = "#f2bf63"
        prob_titular = int(_clamp(35 + (gap_titular + 0.15) * 110, 22, 48))
    else:
        papel_esperado = "Aposta de Longo Prazo / Alto Risco Inicial"
        cor_papel = "#ff7385"
        prob_titular = int(_clamp(18 + (gap_titular + 0.30) * 60, 8, 26))

    # Síntese executiva em linguagem de scouting
    partes_sintese = []
    if diff_liga >= 5:
        partes_sintese.append(
            f"Salto relevante de dificuldade competitiva ({liga_orig['campeonato'] if liga_orig else 'Origem'} {forca_liga_orig:.0f} → {liga_dest['campeonato']} {div_dest}ª Div. {forca_liga_dest:.0f})."
        )
    elif diff_liga <= -5:
        partes_sintese.append(
            f"Redução de exigência competitiva da liga ({forca_liga_orig:.0f} → {forca_liga_dest:.0f}), favorecendo protagonismo técnico."
        )
    else:
        partes_sintese.append(
            f"Nível competitivo semelhante entre as ligas ({forca_liga_orig:.0f} → {forca_liga_dest:.0f})."
        )

    if diff_dom >= 3.5:
        partes_sintese.append(
            f"Em contrapartida, {nome_clube_dest} (força {forca_clube_dest:.0f}) possui ecossistema coletivo muito superior (posse {posse_dest:.0f}%, xG {xg_dest:.2f}/j), o que sustenta o piso técnico do atleta."
        )
    elif diff_dom <= -3.5:
        partes_sintese.append(
            f"{nome_clube_dest} oferece contexto coletivo menos dominante ({posse_dest:.0f}% posse), exigindo maior capacidade individual."
        )

    _PLURAL_POS = {
        "Defensor": "Defensores",
        "Atacante": "Atacantes",
        "Meio-campista": "Meio-campistas",
        "Goleiro": "Goleiros",
    }
    pos_plural = _PLURAL_POS.get(pos, f"{pos}s")

    if n_prec > 0:
        msg_corr = (
            f"Foram encontrados {n_prec} precedentes reais de {pos_plural} no corredor {pais_orig} → {pais_dest}"
            if eh_internacional
            else f"Foram encontrados {n_prec} precedentes reais de {pos_plural} contratados pelo mesmo clube"
        )
        if n_mesmo_clube > 0 and eh_internacional:
            msg_corr += f" ({n_mesmo_clube} indo exatamente para {nome_clube_dest})"
        msg_corr += f", com variação média de {delta_rat_corredor_raw:+.2f} no rating."
        partes_sintese.append(msg_corr)

    return {
        "atleta": {
            "id_jogador": atleta["id_jogador"],
            "nome_jogador": atleta["nome_jogador"],
            "posicao": pos,
            "idade": atleta["idade"],
            "faixa_etaria": atleta["faixa_etaria"],
            "minutos": atleta["minutos"],
            "rating_atual": round(rat_atual, 2),
            "score_atual": round(score_atual, 1),
        },
        "origem": {
            "id_clube": atleta.get("id_clube"),
            "clube": atleta.get("clube"),
            "url_escudo": atleta.get("url_escudo"),
            "id_campeonato": id_liga_orig,
            "campeonato": atleta.get("campeonato"),
            "pais": pais_orig,
            "divisao": div_orig,
            "forca_liga": forca_liga_orig,
            "forca_clube": forca_clube_orig,
            "dominancia_local": round(dom_orig, 1),
            "posse_media": round(posse_orig, 1),
            "xg_pro_jogo": round(xg_orig, 2),
        },
        "destino": {
            "id_clube": clube_destino_id,
            "clube": nome_clube_dest,
            "url_escudo": db.img_clube(clube_destino_id) if clube_destino_id else None,
            "id_campeonato": campeonato_destino_id,
            "campeonato": liga_dest["campeonato"],
            "url_liga": db.img_liga(campeonato_destino_id),
            "pais": pais_dest,
            "divisao": div_dest,
            "forca_liga": forca_liga_dest,
            "forca_clube": round(forca_clube_dest, 1),
            "tier_clube": clube_dest["tier_clube"] if clube_dest else liga_dest["tier_liga"],
            "dominancia_local": round(dom_dest, 1),
            "posse_media": round(posse_dest, 1),
            "xg_pro_jogo": round(xg_dest, 2),
            "rating_titulares": round(rat_tit_dest, 2),
        },
        "projecao": {
            "ano1": {
                "rating_esperado": round(rat_ano1, 2),
                "rating_conservador": round(max(5.75, rat_ano1 - incerteza_rat), 2),
                "rating_teto": round(min(8.35, rat_ano1 + incerteza_rat * 0.85), 2),
                "score_esperado": round(score_ano1, 1),
                "score_conservador": round(max(30.0, score_ano1 - incerteza_score), 1),
                "score_teto": round(min(97.5, score_ano1 + incerteza_score * 0.85), 1),
                "delta_rating": round(rat_ano1 - rat_atual, 2),
                "delta_score": round(score_ano1 - score_atual, 1),
            },
            "consolidado": {
                "rating_esperado": round(rat_cons, 2),
                "rating_conservador": round(max(5.75, rat_cons - incerteza_rat * 1.15), 2),
                "rating_teto": round(min(8.45, rat_cons + incerteza_rat), 2),
                "score_esperado": round(score_cons, 1),
                "score_conservador": round(max(30.0, score_cons - incerteza_score * 1.1), 1),
                "score_teto": round(min(98.5, score_cons + incerteza_score), 1),
                "delta_rating": round(rat_cons - rat_atual, 2),
                "delta_score": round(score_cons - score_atual, 1),
            },
            "papel_esperado": papel_esperado,
            "cor_papel": cor_papel,
            "prob_titular_pct": prob_titular,
            "sintese": " ".join(partes_sintese),
        },
        "decomposicao": [
            {
                "fator": "Dificuldade da Liga",
                "detalhe": f"{forca_liga_orig:.0f} → {forca_liga_dest:.0f} ({div_dest}ª Div.)",
                "delta_rating": round(delta_liga_rat, 2),
                "delta_score": round(delta_liga_score, 1),
            },
            {
                "fator": "Ecossistema do Clube Destino",
                "detalhe": f"{forca_clube_orig:.0f} → {forca_clube_dest:.0f} (domínio {dom_dest:+.1f})",
                "delta_rating": round(delta_clube_rat, 2),
                "delta_score": round(delta_clube_score, 1),
            },
            {
                "fator": "Histórico do Corredor",
                "detalhe": (
                    f"{n_prec} {pos_plural.lower()} {pais_orig} → {pais_dest}"
                    + (f" · {n_mesmo_clube} no mesmo clube" if n_mesmo_clube else "")
                ) if n_prec else "Sem precedentes diretos suficientes (peso estrutural)",
                "delta_rating": round(delta_corredor_rat, 2),
                "delta_score": round(delta_corredor_score, 1),
            },
            {
                "fator": "Adaptação Inicial (Ano 1)",
                "detalhe": "Calibração conservadora de transição (país/ritmo/amostra)",
                "delta_rating": round(friccao_ano1_rat, 2),
                "delta_score": round(friccao_ano1_score, 1),
            },
            {
                "fator": "Curva Etária (Ano 2–3)",
                "detalhe": f"Evolução esperada a partir dos {idade_atual} anos (pares ±1 ano)",
                "delta_rating": round(delta_idade_rat_2a, 2),
                "delta_score": round(delta_idade_score_2a, 1),
            },
        ],
        "metricas_projetadas": metricas_proj,
        "corredor": {
            "tipo": "internacional" if eh_internacional else "domestico",
            "rotulo": f"{pais_orig} → {pais_dest}" if eh_internacional else f"Transferências para {nome_clube_dest} ({pais_dest})",
            "total_precedentes": n_prec,
            "total_mesmo_clube": n_mesmo_clube,
            "delta_rating_medio": round(delta_rat_corredor_raw, 2) if n_prec else None,
            "pct_evoluiu": pct_evoluiu,
            "pct_manteve": pct_manteve,
            "pct_dificuldade": pct_dificuldade,
            "precedentes": precedentes[:12],
        },
    }
