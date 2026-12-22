"""Consultas analíticas no MotherDuck / DuckDB (`futebol`) para todas as páginas do Web App."""

from __future__ import annotations

from typing import Any

import analytics_talentos
import db


def _r(v: Any, digits: int = 2) -> float | None:
    if v is None:
        return None
    try:
        return round(float(v), digits)
    except (TypeError, ValueError):
        return None


def _mapas_nomes() -> dict[str, dict[int, str]]:
    """Mapa leve e cacheado dos nomes oficiais/editados em `clubes` e `jogadores`."""
    def _load():
        t_cl = db.tbl("clubes")
        t_jog = db.tbl("jogadores")
        res = db.run_parallel({
            "clubes": lambda: db.query(f"SELECT id_clube, clube FROM {t_cl}", cache_key="map_nomes_clubes"),
            "jogadores": lambda: db.query(f"SELECT id_jogador, nome_jogador FROM {t_jog}", cache_key="map_nomes_jogadores"),
        })
        return {
            "clubes": {int(r["id_clube"]): r["clube"] for r in res["clubes"] if r.get("id_clube") is not None and r.get("clube")},
            "jogadores": {int(r["id_jogador"]): r["nome_jogador"] for r in res["jogadores"] if r.get("id_jogador") is not None and r.get("nome_jogador")},
        }
    return db.cached_compute("mapas_nomes_oficiais_v1", _load, persist_disk=False)


def _nome_clube(id_clube: Any, fallback: Any, mapas: dict[str, dict[int, str]]) -> Any:
    if id_clube is not None:
        return mapas["clubes"].get(int(id_clube), fallback)
    return fallback


def _nome_jogador(id_jogador: Any, fallback: Any, mapas: dict[str, dict[int, str]]) -> Any:
    if id_jogador is not None:
        return mapas["jogadores"].get(int(id_jogador), fallback)
    return fallback


# =============================================================================
# 1. CENTRAL DE TALENTOS (HOME) & COMPARADOR & PERFIL DO JOGADOR
# =============================================================================

def resumo_painel() -> dict[str, Any]:
    indice = analytics_talentos.obter_indice_talentos()["lista"]
    t_j = db.tbl("jogos")
    t_c = db.tbl("campeonatos")
    t_cl = db.tbl("clubes")

    meta_bq = db.query(f"""
        SELECT
          (SELECT COUNT(*) FROM {t_j}) AS total_jogos,
          (SELECT COUNT(*) FROM {t_c}) AS total_campeonatos,
          (SELECT COUNT(*) FROM {t_cl}) AS total_clubes,
          (SELECT CAST(MAX(data_partida) AS VARCHAR) FROM {t_j}) AS ultima_data
    """, cache_key="resumo_painel_meta_v1")
    row = meta_bq[0] if meta_bq else {}

    sub21 = [a for a in indice if a["idade"] is not None and a["idade"] <= 21]
    entre_22_25 = [a for a in indice if a["idade"] is not None and 22 <= a["idade"] <= 25]
    exp_26 = [a for a in indice if a["idade"] is not None and a["idade"] >= 26]
    em_treino = [a for a in indice if a.get("em_treino")]
    sub23 = [a for a in indice if a["idade"] is not None and a["idade"] <= 23.0]
    jovens_com_valor = [a["valor_mercado"] for a in (sub21 + entre_22_25) if a.get("valor_mercado")]
    media_val_jovens = round(sum(jovens_com_valor) / len(jovens_com_valor)) if jovens_com_valor else None

    return {
        "total_atletas": len(indice),
        "total_sub23": len(sub23),
        "total_sub21": len(sub21),
        "total_22_25": len(entre_22_25),
        "total_26_plus": len(exp_26),
        "total_em_treino": len(em_treino),
        "total_jogos": int(row.get("total_jogos") or 0),
        "total_campeonatos": int(row.get("total_campeonatos") or 0),
        "total_clubes": int(row.get("total_clubes") or 0),
        "ultima_data": row.get("ultima_data"),
        "valor_medio_sub23": media_val_jovens,
    }


def listar_talentos(
    *,
    idade_max: float | None = 25.0,
    faixa_etaria: str | None = None,
    apenas_treino: bool = False,
    posicao: str | None = None,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    nacionalidade: str | None = None,
    min_minutos: int = 180,
    busca: str | None = None,
    ordenar: str = "potencial",
    ordem: str = "desc",
    limite: int = 100,
) -> dict[str, Any]:
    paralelo = db.run_parallel({
        "indice": lambda: analytics_talentos.obter_indice_talentos()["lista"],
        "kpis": resumo_painel,
        "ligas": listar_ligas,
    })
    indice = paralelo["indice"]

    # Opções de filtro disponíveis na base inteira
    posicoes = sorted({a["posicao"] for a in indice if a.get("posicao")})
    nacionalidades = sorted({a["nacionalidade"] for a in indice if a.get("nacionalidade")})
    temporadas = sorted({t for a in indice for t in (a.get("temporadas") or [])}, reverse=True)
    ligas = paralelo["ligas"]

    filtrados = []
    q = (busca or "").strip().lower()
    for a in indice:
        if min_minutos and a["minutos"] < min_minutos:
            continue
        if apenas_treino and not a.get("em_treino"):
            continue
        if faixa_etaria and faixa_etaria != "todas":
            cod = (a.get("faixa_etaria") or {}).get("codigo")
            if faixa_etaria == "jovens":
                if cod not in ("sub21", "22_25"):
                    continue
            elif cod != faixa_etaria:
                continue
        elif idade_max is not None:
            if a["idade"] is None or a["idade"] > idade_max:
                continue
        if posicao and a["posicao"] != posicao:
            continue
        if campeonato_id and campeonato_id not in (a.get("campeonatos_ids") or []) and a.get("id_campeonato") != campeonato_id:
            continue
        if temporada and temporada not in (a.get("temporadas") or []):
            continue
        if nacionalidade and a.get("nacionalidade") != nacionalidade:
            continue
        if q:
            alvo = f"{a['nome_jogador']} {a.get('clube') or ''} {a.get('nacionalidade') or ''} {a.get('arquetipo') or ''}".lower()
            if q not in alvo:
                continue
        filtrados.append(a)

    def _sort_key(a: dict[str, Any]):
        if ordenar == "score_atual":
            return a["score_atual"]
        if ordenar == "rating":
            return a["rating"]
        if ordenar == "idade":
            return a["idade"] if a["idade"] is not None else 99.0
        if ordenar == "minutos":
            return a["minutos"]
        if ordenar == "gols":
            return a["gols"]
        if ordenar == "gols_p90":
            return a["p90"]["gols"]
        if ordenar == "ga_p90":
            return a["p90"]["ga"]
        if ordenar == "xg_p90":
            return a["p90"]["xg"]
        if ordenar == "xg_diff":
            v = (a.get("avancadas") or {}).get("xg_diff")
            return v if v is not None else -999.0
        if ordenar == "assistencias_p90":
            return a["p90"]["assistencias"]
        if ordenar == "valor_mercado":
            return a["valor_mercado"] or 0
        if ordenar == "margem_evolucao":
            return a["margem_evolucao"]
        return a["potencial"]

    reverso = (ordem or "desc").lower() != "asc"
    filtrados.sort(key=lambda a: (_sort_key(a), a["score_atual"], a["minutos"]), reverse=reverso)

    # Top destaques (sempre por potencial entre os filtrados)
    destaques = sorted(filtrados, key=lambda a: (a["potencial"], a["score_atual"]), reverse=True)[:6]

    def _resumo_item(a: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in a.items() if k != "curva_projecao"}

    return {
        "kpis": paralelo["kpis"],
        "destaques": [_resumo_item(a) for a in destaques],
        "itens": [_resumo_item(a) for a in filtrados[:limite]],
        "total_filtrado": len(filtrados),
        "filtros": {
            "posicoes": posicoes,
            "nacionalidades": nacionalidades,
            "temporadas": temporadas,
            "ligas": ligas,
        },
    }


def detalhe_jogador(id_jogador: int, temporada: str | None = None) -> dict[str, Any] | None:
    jid = int(id_jogador)
    indice = analytics_talentos.obter_indice_talentos()
    perfil = indice["por_id"].get(jid)
    if not perfil:
        # Caso o atleta tenha sido inserido no BigQuery após o cache atual, recarrega 1x
        db.clear_cache()
        indice = analytics_talentos.obter_indice_talentos()
        perfil = indice["por_id"].get(jid)
        if not perfil:
            return None

    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")
    t_fin = db.tbl("finalizacoes")

    filtro_temp = f" AND ej.temporada = {db.sql_str(temporada)}" if temporada else ""
    filtro_fin_temp = f" AND temporada = {db.sql_str(temporada)}" if temporada else ""

    sql_por_temp = f"""
        SELECT
          ej.temporada,
          ej.campeonato,
          j.id_campeonato,
          list(ej.id_clube ORDER BY ej.data_partida DESC)[1] AS id_clube,
          list(ej.clube ORDER BY ej.data_partida DESC)[1] AS clube,
          COUNT(*) AS jogos,
          COUNT(*) FILTER (WHERE ej.titular = 'Sim') AS titular,
          SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
          ROUND(AVG(ej.rating), 2) AS rating,
          SUM(COALESCE(ej.gols, 0)) AS gols,
          SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
          ROUND(SUM(COALESCE(ej.xg, 0)), 2) AS xg,
          ROUND(SUM(COALESCE(ej.xa, 0)), 2) AS xa,
          CAST(FLOOR(MAX(ej.idade_na_partida)) AS BIGINT) AS idade_media
        FROM {t_ej} ej
        LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        WHERE ej.id_jogador = {db.sql_int(id_jogador)}
        GROUP BY 1, 2, 3
        ORDER BY ej.temporada DESC, minutos DESC
    """
    sql_partidas = f"""
        SELECT
          ej.id_jogo,
          CAST(ej.data_partida AS VARCHAR) AS data_partida,
          ej.campeonato,
          ej.temporada,
          ej.mando,
          ej.id_clube,
          ej.clube,
          ej.posicao,
          ej.titular,
          ej.minutos_jogados,
          ej.rating,
          COALESCE(ej.gols, 0) AS gols,
          COALESCE(ej.assistencias, 0) AS assistencias,
          ROUND(COALESCE(ej.xg, 0), 2) AS xg,
          ROUND(COALESCE(ej.xa, 0), 2) AS xa,
          COALESCE(ej.passes_decisivos, 0) AS passes_decisivos,
          COALESCE(ej.dribles_certos, 0) AS dribles_certos,
          COALESCE(ej.total_desarmes, 0) AS desarmes,
          COALESCE(ej.interceptacoes, 0) AS interceptacoes,
          ROUND(ej.distancia_percorrida_km, 2) AS distancia_km,
          ej.sprints,
          j.id_mandante, j.mandante, j.gols_mandante,
          j.id_visitante, j.visitante, j.gols_visitante
        FROM {t_ej} ej
        LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        WHERE ej.id_jogador = {db.sql_int(id_jogador)}{filtro_temp}
        ORDER BY ej.data_partida DESC, ej.id_jogo DESC
        LIMIT 60
    """
    sql_fin = f"""
        SELECT
          id_jogo, id_finalizacao,
          CAST(data_partida AS VARCHAR) AS data_partida,
          campeonato, temporada, mando, id_clube, clube,
          minuto, acrescimo, desfecho, tipo_gol, situacao, parte_do_corpo, regiao_no_gol,
          ROUND(COALESCE(xg, 0), 3) AS xg,
          ROUND(COALESCE(xgot, 0), 3) AS xgot,
          coord_jogador_x, coord_jogador_y, coord_gol_y, coord_gol_z
        FROM {t_fin}
        WHERE id_jogador = {db.sql_int(id_jogador)}{filtro_fin_temp}
        ORDER BY data_partida DESC, minuto DESC
        LIMIT 300
    """

    res_par = db.run_parallel({
        "por_temporada": lambda: db.query(sql_por_temp, cache_key=f"jog_temps_{id_jogador}"),
        "partidas": lambda: db.query(sql_partidas, cache_key=f"jog_partidas_{id_jogador}_{temporada or 'all'}"),
        "finalizacoes": lambda: db.query(sql_fin, cache_key=f"jog_shots_{id_jogador}_{temporada or 'all'}"),
        "projecao_idade": lambda: analytics_talentos.analisar_pares_e_projecao_idade(id_jogador, limite_pares=6),
    })

    mapas = _mapas_nomes()
    por_temporada = res_par["por_temporada"]
    for row in por_temporada:
        row["clube"] = _nome_clube(row.get("id_clube"), row.get("clube"), mapas)
        row["url_escudo"] = db.img_clube(row.get("id_clube"))
        row["url_liga"] = db.img_liga(row.get("id_campeonato"))

    partidas = res_par["partidas"]
    for p in partidas:
        p["clube"] = _nome_clube(p.get("id_clube"), p.get("clube"), mapas)
        p["mandante"] = _nome_clube(p.get("id_mandante"), p.get("mandante"), mapas)
        p["visitante"] = _nome_clube(p.get("id_visitante"), p.get("visitante"), mapas)
        eh_casa = (p.get("mando") == "Casa")
        p["id_adversario"] = p.get("id_visitante") if eh_casa else p.get("id_mandante")
        p["adversario"] = p.get("visitante") if eh_casa else p.get("mandante")
        p["escudo_clube"] = db.img_clube(p.get("id_clube"))
        p["escudo_adversario"] = db.img_clube(p["id_adversario"])

    proj_idade = res_par["projecao_idade"]
    perfil_out = dict(perfil)
    if proj_idade.get("curva_empirica"):
        perfil_out["curva_projecao"] = proj_idade["curva_empirica"]

    return {
        "perfil": perfil_out,
        "temporada_ativa": temporada,
        "por_temporada": por_temporada,
        "partidas": partidas,
        "finalizacoes": res_par["finalizacoes"],
        "similares": proj_idade.get("pares") or [],
        "projecao_resumo": proj_idade.get("resumo"),
    }


def comparar_jogadores(id_a: int, id_b: int) -> dict[str, Any] | None:
    indice = analytics_talentos.obter_indice_talentos()["por_id"]
    a = indice.get(id_a)
    b = indice.get(id_b)
    if not a or not b:
        return None
    return {"atleta_a": a, "atleta_b": b}


def buscar_atletas_rapido(q: str, limite: int = 20) -> list[dict[str, Any]]:
    indice = analytics_talentos.obter_indice_talentos()["lista"]
    termo = (q or "").strip().lower()
    if not termo:
        ordenados = sorted(indice, key=lambda a: (a["potencial"], a["minutos"]), reverse=True)[:limite]
    else:
        ordenados = [
            a for a in indice
            if termo in a["nome_jogador"].lower() or termo in (a.get("clube") or "").lower()
        ]
        ordenados.sort(key=lambda a: (a["potencial"], a["minutos"]), reverse=True)
        ordenados = ordenados[:limite]
    return [
        {
            "id_jogador": a["id_jogador"],
            "nome_jogador": a["nome_jogador"],
            "url_foto": a["url_foto"],
            "clube": a["clube"],
            "url_escudo": a["url_escudo"],
            "posicao": a["posicao"],
            "idade": a["idade"],
            "potencial": a["potencial"],
            "score_atual": a["score_atual"],
        }
        for a in ordenados
    ]


# =============================================================================
# 2. CAMPEONATOS & LIGA
# =============================================================================

def listar_ligas() -> list[dict[str, Any]]:
    t_c = db.tbl("campeonatos")
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")

    rows = db.query(f"""
        WITH j_stats AS (
          SELECT
            id_campeonato,
            COUNT(*) AS total_jogos,
            COUNT(DISTINCT temporada) AS total_temporadas,
            list(DISTINCT temporada ORDER BY temporada DESC) FILTER (WHERE temporada IS NOT NULL) AS temporadas,
            CAST(MAX(data_partida) AS VARCHAR) AS ultimo_jogo
          FROM {t_j}
          GROUP BY id_campeonato
        ),
        u23_stats AS (
          SELECT
            j.id_campeonato,
            COUNT(DISTINCT ej.id_jogador) AS total_atletas,
            COUNT(DISTINCT CASE WHEN ej.idade_na_partida <= 23 THEN ej.id_jogador ELSE NULL END) AS atletas_sub23
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          GROUP BY 1
        )
        SELECT
          c.id_campeonato,
          c.campeonato,
          c.pais,
          COALESCE(c.divisao, 1) AS divisao,
          c.continente,
          c.link_base,
          COALESCE(js.total_jogos, 0) AS total_jogos,
          COALESCE(js.total_temporadas, 0) AS total_temporadas,
          js.temporadas,
          js.ultimo_jogo,
          COALESCE(u.total_atletas, 0) AS total_atletas,
          COALESCE(u.atletas_sub23, 0) AS atletas_sub23
        FROM {t_c} c
        LEFT JOIN j_stats js ON js.id_campeonato = c.id_campeonato
        LEFT JOIN u23_stats u ON u.id_campeonato = c.id_campeonato
        ORDER BY c.pais, c.divisao, c.campeonato
    """, cache_key="listar_ligas_v1")

    for r in rows:
        r["url_logo"] = db.img_liga(r["id_campeonato"])
    return rows


def detalhe_liga(id_campeonato: int, temporada: str | None = None) -> dict[str, Any] | None:
    ligas = listar_ligas()
    liga = next((l for l in ligas if l["id_campeonato"] == id_campeonato), None)
    if not liga:
        return None

    temps = liga.get("temporadas") or []
    temp_ativa = temporada if temporada in temps else (temps[0] if temps else None)
    if not temp_ativa:
        return {"liga": liga, "temporada": None, "classificacao": [], "ultimos_jogos": [], "destaques_sub23": [], "artilheiros": []}

    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")

    # Executa as 4 consultas da liga EM PARALELO
    sql_class = f"""
        WITH jogos_clube AS (
          SELECT
            id_mandante AS id_clube, mandante AS clube,
            gols_mandante AS gp, gols_visitante AS gc,
            CASE WHEN gols_mandante > gols_visitante THEN 3 WHEN gols_mandante = gols_visitante THEN 1 ELSE 0 END AS pts,
            CASE WHEN gols_mandante > gols_visitante THEN 1 ELSE 0 END AS v,
            CASE WHEN gols_mandante = gols_visitante THEN 1 ELSE 0 END AS e,
            CASE WHEN gols_mandante < gols_visitante THEN 1 ELSE 0 END AS d
          FROM {t_j}
          WHERE id_campeonato = {db.sql_int(id_campeonato)} AND temporada = {db.sql_str(temp_ativa)}
            AND gols_mandante IS NOT NULL AND gols_visitante IS NOT NULL
          UNION ALL
          SELECT
            id_visitante AS id_clube, visitante AS clube,
            gols_visitante AS gp, gols_mandante AS gc,
            CASE WHEN gols_visitante > gols_mandante THEN 3 WHEN gols_visitante = gols_mandante THEN 1 ELSE 0 END AS pts,
            CASE WHEN gols_visitante > gols_mandante THEN 1 ELSE 0 END AS v,
            CASE WHEN gols_visitante = gols_mandante THEN 1 ELSE 0 END AS e,
            CASE WHEN gols_visitante < gols_mandante THEN 1 ELSE 0 END AS d
          FROM {t_j}
          WHERE id_campeonato = {db.sql_int(id_campeonato)} AND temporada = {db.sql_str(temp_ativa)}
            AND gols_mandante IS NOT NULL AND gols_visitante IS NOT NULL
        ),
        xg_clube AS (
          SELECT
            ec.id_clube,
            ROUND(SUM(COALESCE(ec.xg, 0)), 2) AS xg_pro,
            ROUND(AVG(ec.posse_bola_pct), 1) AS posse_media,
            ROUND(AVG(ec.rating), 2) AS rating_medio
          FROM {t_ec} ec
          JOIN {t_j} j ON j.id_jogo = ec.id_jogo
          WHERE j.id_campeonato = {db.sql_int(id_campeonato)}
            AND j.temporada = {db.sql_str(temp_ativa)}
            AND ec.periodo = 'Completo'
          GROUP BY ec.id_clube
        ),
        idade_clube AS (
          SELECT
            ej.id_clube,
            ROUND(AVG(ej.idade_na_partida), 1) AS idade_media,
            ROUND(
              CASE
                WHEN SUM(ej.minutos_jogados) IS NULL OR SUM(ej.minutos_jogados) = 0 THEN NULL
                ELSE SUM(CASE WHEN ej.idade_na_partida <= 23 THEN ej.minutos_jogados ELSE 0 END) * 100.0 / SUM(ej.minutos_jogados)
              END,
              1
            ) AS pct_min_sub23
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          WHERE j.id_campeonato = {db.sql_int(id_campeonato)}
            AND j.temporada = {db.sql_str(temp_ativa)}
          GROUP BY ej.id_clube
        )
        SELECT
          jc.id_clube,
          ANY_VALUE(jc.clube) AS clube,
          COUNT(*) AS jogos,
          SUM(jc.pts) AS pontos,
          SUM(jc.v) AS vitorias,
          SUM(jc.e) AS empates,
          SUM(jc.d) AS derrotas,
          SUM(jc.gp) AS gols_pro,
          SUM(jc.gc) AS gols_contra,
          SUM(jc.gp) - SUM(jc.gc) AS saldo_gols,
          xg.xg_pro,
          xg.posse_media,
          xg.rating_medio,
          ic.idade_media,
          ic.pct_min_sub23
        FROM jogos_clube jc
        LEFT JOIN xg_clube xg ON xg.id_clube = jc.id_clube
        LEFT JOIN idade_clube ic ON ic.id_clube = jc.id_clube
        GROUP BY jc.id_clube, xg.xg_pro, xg.posse_media, xg.rating_medio, ic.idade_media, ic.pct_min_sub23
        ORDER BY pontos DESC, vitorias DESC, saldo_gols DESC, gols_pro DESC
    """
    sql_ultimos = f"""
        SELECT
          id_jogo,
          CAST(data_partida AS VARCHAR) AS data_partida,
          hora_brasilia,
          fase_rodada,
          id_mandante, mandante, gols_mandante,
          id_visitante, visitante, gols_visitante
        FROM {t_j}
        WHERE id_campeonato = {db.sql_int(id_campeonato)} AND temporada = {db.sql_str(temp_ativa)}
        ORDER BY data_partida DESC, timestamp_inicio DESC
        LIMIT 30
    """
    sql_art = f"""
        SELECT
          ej.id_jogador,
          ANY_VALUE(ej.nome_jogador) AS nome_jogador,
          list(ej.id_clube ORDER BY ej.data_partida DESC)[1] AS id_clube,
          list(ej.clube ORDER BY ej.data_partida DESC)[1] AS clube,
          list(ej.posicao ORDER BY ej.data_partida DESC) FILTER (WHERE ej.posicao IS NOT NULL)[1] AS posicao,
          CAST(FLOOR(MAX(ej.idade_na_partida)) AS BIGINT) AS idade,
          COUNT(*) AS jogos,
          SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
          SUM(COALESCE(ej.gols, 0)) AS gols,
          SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
          ROUND(SUM(COALESCE(ej.xg, 0)), 2) AS xg,
          ROUND(AVG(ej.rating), 2) AS rating
        FROM {t_ej} ej
        JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        WHERE j.id_campeonato = {db.sql_int(id_campeonato)} AND j.temporada = {db.sql_str(temp_ativa)}
        GROUP BY ej.id_jogador
        HAVING SUM(COALESCE(ej.gols, 0)) > 0
        ORDER BY gols DESC, assistencias DESC, rating DESC
        LIMIT 15
    """

    par = db.run_parallel({
        "classificacao": lambda: db.query(sql_class, cache_key=f"liga_tab_{id_campeonato}_{temp_ativa}"),
        "ultimos_jogos": lambda: db.query(sql_ultimos, cache_key=f"liga_jogos_{id_campeonato}_{temp_ativa}"),
        "artilheiros": lambda: db.query(sql_art, cache_key=f"liga_art_{id_campeonato}_{temp_ativa}"),
        "indice": lambda: analytics_talentos.obter_indice_talentos()["lista"],
    })

    mapas = _mapas_nomes()
    classificacao = par["classificacao"]
    for i, c in enumerate(classificacao, start=1):
        c["posicao_tabela"] = i
        c["clube"] = _nome_clube(c["id_clube"], c.get("clube"), mapas)
        c["url_escudo"] = db.img_clube(c["id_clube"])

    ultimos_jogos = par["ultimos_jogos"]
    for j in ultimos_jogos:
        j["mandante"] = _nome_clube(j["id_mandante"], j.get("mandante"), mapas)
        j["visitante"] = _nome_clube(j["id_visitante"], j.get("visitante"), mapas)
        j["escudo_mandante"] = db.img_clube(j["id_mandante"])
        j["escudo_visitante"] = db.img_clube(j["id_visitante"])

    artilheiros = par["artilheiros"]
    for a in artilheiros:
        a["nome_jogador"] = _nome_jogador(a["id_jogador"], a.get("nome_jogador"), mapas)
        a["clube"] = _nome_clube(a["id_clube"], a.get("clube"), mapas)
        a["url_foto"] = db.img_jogador(a["id_jogador"])
        a["url_escudo"] = db.img_clube(a["id_clube"])

    indice = par["indice"]
    sub23_liga = [
        {k: v for k, v in a.items() if k != "curva_projecao"}
        for a in indice
        if (id_campeonato in (a.get("campeonatos_ids") or []) or a.get("id_campeonato") == id_campeonato)
        and (temp_ativa in (a.get("temporadas") or []))
        and a["idade"] is not None and a["idade"] <= 23.0
        and a["minutos"] >= 180
    ]
    sub23_liga.sort(key=lambda a: (a["potencial"], a["score_atual"]), reverse=True)

    return {
        "liga": liga,
        "temporada": temp_ativa,
        "classificacao": classificacao,
        "ultimos_jogos": ultimos_jogos,
        "artilheiros": artilheiros,
        "destaques_sub23": sub23_liga[:12],
    }


# =============================================================================
# 3. JOGOS & DETALHE DA PARTIDA
# =============================================================================

def listar_jogos(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    busca: str | None = None,
    limite: int = 80,
) -> dict[str, Any]:
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")

    wheres = ["1=1"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    if busca and busca.strip():
        q = db.sql_str(f"%{busca.strip().lower()}%")
        wheres.append(f"(LOWER(j.mandante) LIKE {q} OR LOWER(j.visitante) LIKE {q} OR LOWER(j.campeonato) LIKE {q})")

    rows = db.query(f"""
        SELECT
          j.id_jogo,
          CAST(j.data_partida AS VARCHAR) AS data_partida,
          j.hora_brasilia,
          j.id_campeonato,
          j.campeonato,
          j.pais,
          COALESCE(j.divisao, 1) AS divisao,
          j.temporada,
          j.fase_rodada,
          j.id_mandante, j.mandante, j.formacao_mandante, j.gols_mandante,
          j.id_visitante, j.visitante, j.formacao_visitante, j.gols_visitante,
          j.estadio, j.arbitro,
          cm.url_escudo AS escudo_mandante,
          cv.url_escudo AS escudo_visitante
        FROM {t_j} j
        LEFT JOIN {t_cl} cm ON cm.id_clube = j.id_mandante
        LEFT JOIN {t_cl} cv ON cv.id_clube = j.id_visitante
        WHERE {' AND '.join(wheres)}
        ORDER BY j.data_partida DESC, j.timestamp_inicio DESC
        LIMIT {int(limite)}
    """, cache_key=f"jogos_{campeonato_id}_{temporada}_{busca}_{limite}")

    mapas = _mapas_nomes()
    for r in rows:
        r["mandante"] = _nome_clube(r["id_mandante"], r.get("mandante"), mapas)
        r["visitante"] = _nome_clube(r["id_visitante"], r.get("visitante"), mapas)
        r["escudo_mandante"] = db.img_clube(r["id_mandante"], r.get("escudo_mandante"))
        r["escudo_visitante"] = db.img_clube(r["id_visitante"], r.get("escudo_visitante"))
        r["logo_liga"] = db.img_liga(r["id_campeonato"])

    return {"jogos": rows, "total": len(rows), "ligas": listar_ligas()}


def detalhe_jogo(id_jogo: int) -> dict[str, Any] | None:
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")
    t_tec = db.tbl("tecnicos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")
    t_fin = db.tbl("finalizacoes")

    par = db.run_parallel({
        "jogo": lambda: db.query(
            f"SELECT *, CAST(data_partida AS VARCHAR) AS data_str FROM {t_j} WHERE id_jogo = {db.sql_int(id_jogo)} LIMIT 1",
            cache_key=f"jogo_meta_{id_jogo}",
        ),
        "tecnicos": lambda: db.query(
            f"SELECT mando, id_clube, clube, id_tecnico, nome_tecnico FROM {t_tec} WHERE id_jogo = {db.sql_int(id_jogo)}",
            cache_key=f"jogo_tec_{id_jogo}",
        ),
        "coletivas": lambda: db.query(
            f"SELECT * FROM {t_ec} WHERE id_jogo = {db.sql_int(id_jogo)}",
            cache_key=f"jogo_col_{id_jogo}",
        ),
        "jogadores": lambda: db.query(f"""
            SELECT
              id_jogador, nome_jogador, id_clube, clube, mando, camisa, posicao,
              titular, capitao, CAST(FLOOR(idade_na_partida) AS BIGINT) AS idade_na_partida, nacionalidade, minutos_jogados, rating,
              COALESCE(gols, 0) AS gols,
              COALESCE(assistencias, 0) AS assistencias,
              ROUND(COALESCE(xg, 0), 2) AS xg,
              ROUND(COALESCE(xa, 0), 2) AS xa,
              COALESCE(total_finalizacoes, 0) AS finalizacoes,
              COALESCE(total_passes, 0) AS total_passes,
              COALESCE(passes_certos, 0) AS passes_certos,
              COALESCE(passes_decisivos, 0) AS passes_decisivos,
              COALESCE(dribles_certos, 0) AS dribles_certos,
              COALESCE(conducoes_progressivas, 0) AS conducoes_progressivas,
              COALESCE(total_desarmes, 0) AS desarmes,
              COALESCE(interceptacoes, 0) AS interceptacoes,
              COALESCE(recuperacoes_bola, 0) AS recuperacoes_bola,
              COALESCE(defesas_goleiro, 0) AS defesas_goleiro,
              ROUND(distancia_percorrida_km, 2) AS distancia_km,
              sprints,
              ROUND(velocidade_maxima_kmh, 1) AS vel_max_kmh
            FROM {t_ej}
            WHERE id_jogo = {db.sql_int(id_jogo)}
            ORDER BY CASE WHEN titular = 'Sim' THEN 0 ELSE 1 END, rating DESC NULLS LAST, minutos_jogados DESC
        """, cache_key=f"jogo_jog_{id_jogo}"),
        "finalizacoes": lambda: db.query(f"""
            SELECT
              id_finalizacao, mando, id_clube, clube, id_jogador, nome_jogador,
              minuto, acrescimo, desfecho, tipo_gol, situacao, parte_do_corpo, regiao_no_gol,
              ROUND(COALESCE(xg, 0), 3) AS xg,
              ROUND(COALESCE(xgot, 0), 3) AS xgot,
              coord_jogador_x, coord_jogador_y, coord_gol_y, coord_gol_z
            FROM {t_fin}
            WHERE id_jogo = {db.sql_int(id_jogo)}
            ORDER BY minuto ASC, acrescimo ASC
        """, cache_key=f"jogo_fin_{id_jogo}"),
        "indice_id": lambda: analytics_talentos.obter_indice_talentos()["por_id"],
    })

    mapas = _mapas_nomes()
    rows = par["jogo"]
    if not rows:
        return None
    jogo = dict(rows[0])
    jogo["data_partida"] = jogo.pop("data_str", jogo.get("data_partida"))
    jogo["mandante"] = _nome_clube(jogo["id_mandante"], jogo.get("mandante"), mapas)
    jogo["visitante"] = _nome_clube(jogo["id_visitante"], jogo.get("visitante"), mapas)
    jogo["escudo_mandante"] = db.img_clube(jogo["id_mandante"])
    jogo["escudo_visitante"] = db.img_clube(jogo["id_visitante"])
    jogo["logo_liga"] = db.img_liga(jogo["id_campeonato"])

    tecnicos = par["tecnicos"]
    for t in tecnicos:
        t["clube"] = _nome_clube(t.get("id_clube"), t.get("clube"), mapas)
        t["url_foto"] = db.img_tecnico(t.get("id_tecnico"))

    jogadores = par["jogadores"]
    indice_id = par["indice_id"]
    for jg in jogadores:
        jg["nome_jogador"] = _nome_jogador(jg["id_jogador"], jg.get("nome_jogador"), mapas)
        jg["clube"] = _nome_clube(jg["id_clube"], jg.get("clube"), mapas)
        jg["url_foto"] = db.img_jogador(jg["id_jogador"])
        jg["url_escudo"] = db.img_clube(jg["id_clube"])
        info_t = indice_id.get(jg["id_jogador"])
        jg["potencial"] = info_t["potencial"] if info_t else None

    for f in par["finalizacoes"]:
        f["clube"] = _nome_clube(f.get("id_clube"), f.get("clube"), mapas)
        f["nome_jogador"] = _nome_jogador(f.get("id_jogador"), f.get("nome_jogador"), mapas)

    return {
        "jogo": jogo,
        "tecnicos": tecnicos,
        "coletivas": par["coletivas"],
        "jogadores": jogadores,
        "finalizacoes": par["finalizacoes"],
    }


# =============================================================================
# 4. CLUBES & PERFIL DO CLUBE (COM ÍNDICE DE APROVEITAMENTO DE JOVENS SUB-23)
# =============================================================================

def listar_clubes(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    pais: str | None = None,
    busca: str | None = None,
) -> dict[str, Any]:
    t_cl = db.tbl("clubes")
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")

    wheres = ["1=1"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    if pais:
        wheres.append(f"j.pais = {db.sql_str(pais)}")
    cond = " AND ".join(wheres)

    rows = db.query(f"""
        WITH ec_agg AS (
          SELECT
            ec.id_clube,
            list(j.id_campeonato ORDER BY j.data_partida DESC)[1] AS id_campeonato,
            list(j.campeonato ORDER BY j.data_partida DESC)[1] AS campeonato,
            list(j.pais ORDER BY j.data_partida DESC)[1] AS pais_liga,
            list(COALESCE(j.divisao, 1) ORDER BY j.data_partida DESC)[1] AS divisao,
            COUNT(*) AS jogos,
            ROUND(AVG(ec.rating), 2) AS rating_medio,
            ROUND(AVG(ec.posse_bola_pct), 1) AS posse_media,
            ROUND(AVG(ec.xg), 2) AS xg_jogo,
            ROUND(AVG(ec.distancia_percorrida_km), 1) AS km_jogo,
            ROUND(AVG(ec.sprints), 0) AS sprints_jogo
          FROM {t_ec} ec
          JOIN {t_j} j ON j.id_jogo = ec.id_jogo
          WHERE ec.periodo = 'Completo' AND {cond}
          GROUP BY ec.id_clube
        ),
        ej_agg AS (
          SELECT
            ej.id_clube,
            COUNT(DISTINCT ej.id_jogador) AS elenco_usado,
            COUNT(DISTINCT CASE WHEN ej.idade_na_partida <= 23 THEN ej.id_jogador ELSE NULL END) AS sub23_usados,
            ROUND(AVG(ej.idade_na_partida), 1) AS idade_media,
            ROUND(
              CASE
                WHEN SUM(ej.minutos_jogados) IS NULL OR SUM(ej.minutos_jogados) = 0 THEN NULL
                ELSE SUM(CASE WHEN ej.idade_na_partida <= 23 THEN ej.minutos_jogados ELSE 0 END) * 100.0 / SUM(ej.minutos_jogados)
              END,
              1
            ) AS pct_min_sub23
          FROM {t_ej} ej
          JOIN {t_j} j ON j.id_jogo = ej.id_jogo
          WHERE {cond}
          GROUP BY ej.id_clube
        )
        SELECT
          cl.id_clube,
          cl.clube,
          cl.pais,
          cl.url_escudo,
          ea.id_campeonato,
          ea.campeonato,
          ea.pais_liga,
          ea.divisao,
          ea.jogos,
          ea.rating_medio,
          ea.posse_media,
          ea.xg_jogo,
          ea.km_jogo,
          ea.sprints_jogo,
          ej.elenco_usado,
          ej.sub23_usados,
          ej.idade_media,
          ej.pct_min_sub23
        FROM {t_cl} cl
        JOIN ec_agg ea ON ea.id_clube = cl.id_clube
        LEFT JOIN ej_agg ej ON ej.id_clube = cl.id_clube
        ORDER BY ea.rating_medio DESC NULLS LAST, cl.clube ASC
    """, cache_key=f"clubes_list_{campeonato_id}_{temporada}_{pais}")

    q = (busca or "").strip().lower()
    saida = []
    for r in rows:
        if q and q not in (r.get("clube") or "").lower() and q not in (r.get("campeonato") or "").lower():
            continue
        r["url_escudo"] = db.img_clube(r["id_clube"], r.get("url_escudo"))
        r["url_liga"] = db.img_liga(r.get("id_campeonato"))
        saida.append(r)

    return {"clubes": saida, "total": len(saida), "ligas": listar_ligas()}


def detalhe_clube(id_clube: int, temporada: str | None = None) -> dict[str, Any] | None:
    t_cl = db.tbl("clubes")
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")

    par_meta = db.run_parallel({
        "clube": lambda: db.query(f"SELECT * FROM {t_cl} WHERE id_clube = {db.sql_int(id_clube)} LIMIT 1", cache_key=f"cl_meta_{id_clube}"),
        "temps": lambda: db.query(f"""
            SELECT DISTINCT temporada
            FROM {t_j}
            WHERE id_mandante = {db.sql_int(id_clube)} OR id_visitante = {db.sql_int(id_clube)}
            ORDER BY temporada DESC
        """, cache_key=f"cl_temps_{id_clube}"),
    })
    cl_rows = par_meta["clube"]
    if not cl_rows:
        return None
    clube = dict(cl_rows[0])
    clube["url_escudo"] = db.img_clube(clube["id_clube"])

    temporadas = [r["temporada"] for r in par_meta["temps"] if r.get("temporada")]
    temp_ativa = temporada if temporada in temporadas else (temporadas[0] if temporadas else None)
    filtro_temp = f" AND j.temporada = {db.sql_str(temp_ativa)}" if temp_ativa else ""

    par_dados = db.run_parallel({
        "resumo": lambda: db.query(f"""
            WITH jogos_cl AS (
              SELECT
                j.id_jogo,
                CASE WHEN j.id_mandante = {db.sql_int(id_clube)} THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
                CASE WHEN j.id_mandante = {db.sql_int(id_clube)} THEN j.gols_visitante ELSE j.gols_mandante END AS gc,
                j.id_campeonato, j.campeonato, j.pais, COALESCE(j.divisao, 1) AS divisao
              FROM {t_j} j
              WHERE (j.id_mandante = {db.sql_int(id_clube)} OR j.id_visitante = {db.sql_int(id_clube)}){filtro_temp}
            )
            SELECT
              ANY_VALUE(jc.id_campeonato) AS id_campeonato,
              ANY_VALUE(jc.campeonato) AS campeonato,
              ANY_VALUE(jc.divisao) AS divisao,
              COUNT(*) AS jogos,
              COUNT(*) FILTER (WHERE jc.gp > jc.gc) AS vitorias,
              COUNT(*) FILTER (WHERE jc.gp = jc.gc) AS empates,
              COUNT(*) FILTER (WHERE jc.gp < jc.gc) AS derrotas,
              SUM(COALESCE(jc.gp, 0)) AS gols_pro,
              SUM(COALESCE(jc.gc, 0)) AS gols_contra,
              ROUND(AVG(ec.rating), 2) AS rating_medio,
              ROUND(AVG(ec.posse_bola_pct), 1) AS posse_media,
              ROUND(AVG(ec.xg), 2) AS xg_jogo,
              ROUND(AVG(ec.total_finalizacoes), 1) AS finalizacoes_jogo,
              ROUND(AVG(ec.passes_certos), 0) AS passes_certos_jogo,
              ROUND(AVG(ec.desarmes), 1) AS desarmes_jogo,
              ROUND(AVG(ec.distancia_percorrida_km), 1) AS km_jogo,
              ROUND(AVG(ec.sprints), 0) AS sprints_jogo
            FROM jogos_cl jc
            LEFT JOIN {t_ec} ec ON ec.id_jogo = jc.id_jogo AND ec.id_clube = {db.sql_int(id_clube)} AND ec.periodo = 'Completo'
        """, cache_key=f"cl_resumo_{id_clube}_{temp_ativa}"),
        "elenco": lambda: db.query(f"""
            SELECT
              ej.id_jogador,
              ANY_VALUE(ej.nome_jogador) AS nome_jogador,
              list(ej.posicao ORDER BY ej.data_partida DESC) FILTER (WHERE ej.posicao IS NOT NULL)[1] AS posicao,
              list(ej.camisa ORDER BY ej.data_partida DESC) FILTER (WHERE ej.camisa IS NOT NULL)[1] AS camisa,
              list(ej.nacionalidade ORDER BY ej.data_partida DESC) FILTER (WHERE ej.nacionalidade IS NOT NULL)[1] AS nacionalidade,
              CAST(FLOOR(MAX(ej.idade_na_partida)) AS BIGINT) AS idade_media_temp,
              COUNT(*) AS jogos,
              COUNT(*) FILTER (WHERE ej.titular = 'Sim') AS titular,
              SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
              ROUND(AVG(ej.rating), 2) AS rating,
              SUM(COALESCE(ej.gols, 0)) AS gols,
              SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
              ROUND(SUM(COALESCE(ej.xg, 0)), 2) AS xg,
              ROUND(SUM(COALESCE(ej.xa, 0)), 2) AS xa
            FROM {t_ej} ej
            JOIN {t_j} j ON j.id_jogo = ej.id_jogo
            WHERE ej.id_clube = {db.sql_int(id_clube)}{filtro_temp}
            GROUP BY ej.id_jogador
            ORDER BY minutos DESC
        """, cache_key=f"cl_elenco_{id_clube}_{temp_ativa}"),
        "jogos": lambda: db.query(f"""
            SELECT
              j.id_jogo,
              CAST(j.data_partida AS VARCHAR) AS data_partida,
              j.campeonato, j.temporada, j.fase_rodada,
              j.id_mandante, j.mandante, j.gols_mandante,
              j.id_visitante, j.visitante, j.gols_visitante
            FROM {t_j} j
            WHERE (j.id_mandante = {db.sql_int(id_clube)} OR j.id_visitante = {db.sql_int(id_clube)}){filtro_temp}
            ORDER BY j.data_partida DESC, j.timestamp_inicio DESC
            LIMIT 30
        """, cache_key=f"cl_jogos_{id_clube}_{temp_ativa}"),
        "indice_id": lambda: analytics_talentos.obter_indice_talentos()["por_id"],
    })

    mapas = _mapas_nomes()
    resumo = dict(par_dados["resumo"][0]) if par_dados["resumo"] else {}
    try:
        import analytics_rankings_fisico
        av_list = analytics_rankings_fisico.obter_metricas_coletivas_avancadas(
            temporada=temp_ativa,
            clube_id=id_clube,
        )
        if av_list:
            av = av_list[0]
            for k in (
                "xg_pro", "xg_contra", "xg_pro_jogo", "xg_contra_jogo", "xg_saldo_jogo",
                "xg_diff", "xg_eficiencia", "xg_def_diff", "xgot_diff", "xpts_jogo",
                "xpts_diff", "ppda", "field_tilt_pct", "pct_vit_correu_mais",
                "jogos_correu_mais", "pct_min_sub21", "pct_min_sub25",
            ):
                resumo[k] = av.get(k)
    except Exception:
        pass
    elenco_rows = par_dados["elenco"]
    indice_id = par_dados["indice_id"]
    total_min_clube = sum(int(e.get("minutos") or 0) for e in elenco_rows) or 1
    min_sub23 = 0
    for e in elenco_rows:
        e["nome_jogador"] = _nome_jogador(e["id_jogador"], e.get("nome_jogador"), mapas)
        e["url_foto"] = db.img_jogador(e["id_jogador"])
        info_t = indice_id.get(e["id_jogador"])
        e["idade"] = info_t["idade"] if info_t else e.get("idade_media_temp")
        e["score_atual"] = info_t["score_atual"] if info_t else None
        e["potencial"] = info_t["potencial"] if info_t else None
        e["tier"] = info_t["tier"] if info_t else None
        e["arquetipo"] = info_t["arquetipo"] if info_t else None
        e["valor_mercado"] = info_t["valor_mercado"] if info_t else None
        if e["idade"] is not None and e["idade"] <= 23.0:
            min_sub23 += int(e.get("minutos") or 0)

    resumo["pct_min_sub23"] = round((min_sub23 / total_min_clube) * 100.0, 1)
    idades_validas = [e["idade"] for e in elenco_rows if e.get("idade") is not None]
    resumo["idade_media_elenco"] = round(sum(idades_validas) / len(idades_validas), 1) if idades_validas else None

    jogos_clube = par_dados["jogos"]
    for jg in jogos_clube:
        jg["mandante"] = _nome_clube(jg["id_mandante"], jg.get("mandante"), mapas)
        jg["visitante"] = _nome_clube(jg["id_visitante"], jg.get("visitante"), mapas)
        jg["escudo_mandante"] = db.img_clube(jg["id_mandante"])
        jg["escudo_visitante"] = db.img_clube(jg["id_visitante"])

    return {
        "clube": clube,
        "temporadas": temporadas,
        "temporada": temp_ativa,
        "resumo": resumo,
        "elenco": elenco_rows,
        "jogos": jogos_clube,
    }


# =============================================================================
# 5. LABORATÓRIO DE ESTATÍSTICAS (ATLETAS, CLUBES E TÉCNICOS)
# =============================================================================

def stats_tecnicos(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
) -> list[dict[str, Any]]:
    t_tec = db.tbl("tecnicos")
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")

    wheres = ["t.id_tecnico IS NOT NULL"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    cond = " AND ".join(wheres)

    rows = db.query(f"""
        WITH base AS (
          SELECT
            t.id_tecnico,
            t.nome_tecnico,
            t.id_clube,
            t.clube,
            j.id_jogo,
            j.data_partida,
            j.campeonato,
            CASE WHEN t.mando = 'Casa' THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
            CASE WHEN t.mando = 'Casa' THEN j.gols_visitante ELSE j.gols_mandante END AS gc
          FROM {t_tec} t
          JOIN {t_j} j ON j.id_jogo = t.id_jogo
          WHERE {cond}
        ),
        idade_por_jogo AS (
          SELECT
            id_jogo, id_clube,
            AVG(idade_na_partida) AS idade_media_jogo,
            CASE
              WHEN SUM(minutos_jogados) IS NULL OR SUM(minutos_jogados) = 0 THEN NULL
              ELSE SUM(CASE WHEN idade_na_partida <= 23 THEN minutos_jogados ELSE 0 END) * 100.0 / SUM(minutos_jogados)
            END AS pct_u23_jogo
          FROM {t_ej}
          GROUP BY 1, 2
        )
        SELECT
          b.id_tecnico,
          ANY_VALUE(b.nome_tecnico) AS nome_tecnico,
          list(b.id_clube ORDER BY b.data_partida DESC)[1] AS id_clube,
          list(b.clube ORDER BY b.data_partida DESC)[1] AS clube,
          list(b.campeonato ORDER BY b.data_partida DESC)[1] AS campeonato,
          COUNT(*) AS jogos,
          COUNT(*) FILTER (WHERE b.gp > b.gc) AS vitorias,
          COUNT(*) FILTER (WHERE b.gp = b.gc) AS empates,
          COUNT(*) FILTER (WHERE b.gp < b.gc) AS derrotas,
          SUM(COALESCE(b.gp, 0)) AS gols_pro,
          SUM(COALESCE(b.gc, 0)) AS gols_contra,
          ROUND(
            CASE
              WHEN COUNT(*) = 0 THEN NULL
              ELSE (COUNT(*) FILTER (WHERE b.gp > b.gc) * 3 + COUNT(*) FILTER (WHERE b.gp = b.gc)) * 100.0 / (COUNT(*) * 3)
            END,
            1
          ) AS aproveitamento_pct,
          ROUND(AVG(ij.idade_media_jogo), 1) AS idade_media_escalada,
          ROUND(AVG(ij.pct_u23_jogo), 1) AS pct_min_sub23
        FROM base b
        LEFT JOIN idade_por_jogo ij ON ij.id_jogo = b.id_jogo AND ij.id_clube = b.id_clube
        GROUP BY b.id_tecnico
        HAVING COUNT(*) >= 3
        ORDER BY aproveitamento_pct DESC, jogos DESC
        LIMIT 80
    """, cache_key=f"stats_tec_{campeonato_id}_{temporada}")

    mapas = _mapas_nomes()
    for r in rows:
        r["clube"] = _nome_clube(r["id_clube"], r.get("clube"), mapas)
        r["url_foto"] = db.img_tecnico(r["id_tecnico"])
        r["url_escudo"] = db.img_clube(r["id_clube"])
    return rows
