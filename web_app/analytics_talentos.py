"""Motor de Scouting, Percentis por Posição e Projeção de Carreira de Jovens Talentos.

Consome diretamente `estatisticas_jogadores`, `jogos`, `jogadores` e `clubes` no BigQuery
e calcula (com cache em memória de 5 min):
  - Métricas normalizadas por 90 minutos
  - Percentis (0-100) dentro da própria posição
  - Score Atual (0-100) e Teto Projetado de Carreira (0-100)
  - Curva de Projeção Etária (idade atual até o pico aos 26-27 anos)
  - Tendência evolutiva (metade recente vs metade inicial das partidas)
  - Arquétipo tático, Pontos Fortes, Pontos a Evoluir e Atletas Similares (cosine similarity)
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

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
        ARRAY_AGG(id_clube ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS id_clube,
        ARRAY_AGG(clube ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS clube,
        ARRAY_AGG(id_campeonato ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS id_campeonato,
        ARRAY_AGG(campeonato ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS campeonato,
        ARRAY_AGG(pais_liga ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS pais_liga,
        ARRAY_AGG(divisao ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS divisao,
        ARRAY_AGG(temporada ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[OFFSET(0)] AS ultima_temporada,
        ARRAY_AGG(posicao IGNORE NULLS ORDER BY data_partida DESC, id_jogo DESC LIMIT 1)[SAFE_OFFSET(0)] AS posicao,
        ARRAY_AGG(nacionalidade IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS nacionalidade,
        ARRAY_AGG(altura_cm IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS altura_cm,
        ARRAY_AGG(valor_mercado_estimado IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS valor_mercado,
        ARRAY_AGG(moeda_mercado IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS moeda_mercado,
        ARRAY_AGG(idade_na_partida IGNORE NULLS ORDER BY data_partida DESC LIMIT 1)[SAFE_OFFSET(0)] AS ultima_idade,
        ARRAY_AGG(DISTINCT temporada) AS temporadas,
        ARRAY_AGG(DISTINCT id_campeonato IGNORE NULLS) AS campeonatos_ids,
        COUNT(*) AS jogos,
        COUNTIF(titular = 'Sim') AS jogos_titular,
        SUM(COALESCE(minutos_jogados, 0)) AS minutos,
        AVG(rating) AS rating_medio,
        MAX(rating) AS rating_max,
        AVG(IF(rn_asc <= GREATEST(1, CAST(FLOOR(total_jogos_atleta / 2) AS INT64)), rating, NULL)) AS rating_primeira_metade,
        AVG(IF(rn_asc > GREATEST(1, CAST(FLOOR(total_jogos_atleta / 2) AS INT64)), rating, NULL)) AS rating_segunda_metade,
        SUM(COALESCE(gols, 0)) AS gols,
        SUM(COALESCE(xg, 0)) AS xg,
        SUM(IF(xg IS NOT NULL, minutos_jogados, 0)) AS min_xg,
        SUM(COALESCE(xgot, 0)) AS xgot,
        SUM(COALESCE(assistencias, 0)) AS assistencias,
        SUM(COALESCE(xa, 0)) AS xa,
        SUM(IF(xa IS NOT NULL, minutos_jogados, 0)) AS min_xa,
        SUM(COALESCE(total_finalizacoes, 0)) AS finalizacoes,
        SUM(COALESCE(finalizacoes_no_gol, 0)) AS finalizacoes_no_gol,
        SUM(COALESCE(grandes_chances_criadas, 0)) AS grandes_chances_criadas,
        SUM(IF(grandes_chances_criadas IS NOT NULL, minutos_jogados, 0)) AS min_gcc,
        SUM(COALESCE(passes_decisivos, 0)) AS passes_decisivos,
        SUM(IF(passes_decisivos IS NOT NULL, minutos_jogados, 0)) AS min_kp,
        SUM(COALESCE(total_passes, 0)) AS total_passes,
        SUM(COALESCE(passes_certos, 0)) AS passes_certos,
        SUM(COALESCE(passes_campo_adversario_certos, 0)) AS passes_campo_adv_certos,
        SUM(IF(passes_campo_adversario_certos IS NOT NULL, minutos_jogados, 0)) AS min_pca,
        SUM(COALESCE(passes_terco_final_certos, 0)) AS passes_terco_final_certos,
        SUM(COALESCE(bolas_longas_certas, 0)) AS bolas_longas_certas,
        SUM(IF(bolas_longas_certas IS NOT NULL, minutos_jogados, 0)) AS min_blong,
        SUM(COALESCE(cruzamentos_certos, 0)) AS cruzamentos_certos,
        SUM(COALESCE(dribles_certos, 0)) AS dribles_certos,
        SUM(COALESCE(dribles_tentados, 0)) AS dribles_tentados,
        SUM(IF(dribles_certos IS NOT NULL, minutos_jogados, 0)) AS min_drib,
        SUM(COALESCE(conducoes_progressivas, 0)) AS conducoes_progressivas,
        SUM(IF(conducoes_progressivas IS NOT NULL, minutos_jogados, 0)) AS min_cprog,
        SUM(COALESCE(progressao_total_m, 0)) AS progressao_total_m,
        SUM(IF(progressao_total_m IS NOT NULL, minutos_jogados, 0)) AS min_progm,
        SUM(COALESCE(acoes_com_bola, 0)) AS acoes_com_bola,
        SUM(IF(acoes_com_bola IS NOT NULL, minutos_jogados, 0)) AS min_acoes,
        SUM(COALESCE(total_desarmes, 0)) AS desarmes,
        SUM(IF(total_desarmes IS NOT NULL, minutos_jogados, 0)) AS min_des,
        SUM(COALESCE(desarmes_ganhos, 0)) AS desarmes_ganhos,
        SUM(IF(desarmes_ganhos IS NOT NULL, minutos_jogados, 0)) AS min_des_g,
        SUM(COALESCE(interceptacoes, 0)) AS interceptacoes,
        SUM(IF(interceptacoes IS NOT NULL, minutos_jogados, 0)) AS min_int,
        SUM(COALESCE(recuperacoes_bola, 0)) AS recuperacoes_bola,
        SUM(IF(recuperacoes_bola IS NOT NULL, minutos_jogados, 0)) AS min_recup,
        SUM(COALESCE(cortes, 0)) AS cortes,
        SUM(IF(cortes IS NOT NULL, minutos_jogados, 0)) AS min_cortes,
        SUM(COALESCE(bloqueios_defensivos, 0)) AS bloqueios,
        SUM(IF(bloqueios_defensivos IS NOT NULL, minutos_jogados, 0)) AS min_bloq,
        SUM(COALESCE(duelos_terrestres_ganhos, 0)) AS duelos_terrestres_ganhos,
        SUM(COALESCE(duelos_terrestres_perdidos, 0)) AS duelos_terrestres_perdidos,
        SUM(COALESCE(duelos_aereos_ganhos, 0)) AS duelos_aereos_ganhos,
        SUM(COALESCE(duelos_aereos_perdidos, 0)) AS duelos_aereos_perdidos,
        SUM(COALESCE(faltas_sofridas, 0)) AS faltas_sofridas,
        SUM(COALESCE(faltas_cometidas, 0)) AS faltas_cometidas,
        -- Físico (média só nos jogos em que há dado físico)
        SUM(IF(distancia_percorrida_km IS NOT NULL, distancia_percorrida_km, 0)) AS sum_dist_km,
        SUM(IF(distancia_percorrida_km IS NOT NULL, minutos_jogados, 0)) AS min_com_dist,
        SUM(IF(sprints IS NOT NULL, sprints, 0)) AS sum_sprints,
        SUM(IF(sprints IS NOT NULL, minutos_jogados, 0)) AS min_com_sprints,
        MAX(velocidade_maxima_kmh) AS vel_max_kmh,
        -- Goleiro
        SUM(COALESCE(defesas_goleiro, 0)) AS defesas_goleiro,
        SUM(COALESCE(defesas_dentro_area, 0)) AS defesas_dentro_area,
        SUM(COALESCE(gols_evitados, 0)) AS gols_evitados,
        SUM(IF(gols_evitados IS NOT NULL, minutos_jogados, 0)) AS min_gev,
        SUM(COALESCE(gols_sofridos, 0)) AS gols_sofridos,
        SUM(COALESCE(saidas_alto_seguras, 0)) AS saidas_alto_seguras,
        SUM(IF(saidas_alto_seguras IS NOT NULL, minutos_jogados, 0)) AS min_salt,
        SUM(COALESCE(socos_bola, 0)) AS socos_bola,
        SUM(COALESCE(acoes_goleiro_libero_certas, 0)) AS libero_certas,
        SUM(COALESCE(saidas_gol_certas, 0)) AS saidas_gol_certas,
        SUM(IF(acoes_goleiro_libero_certas IS NOT NULL OR saidas_gol_certas IS NOT NULL, minutos_jogados, 0)) AS min_lib
      FROM base
      GROUP BY id_jogador
    )
    SELECT
      a.* EXCEPT (nome_jogador, clube),
      COALESCE(jog.nome_jogador, a.nome_jogador) AS nome_jogador,
      COALESCE(cl.clube, a.clube) AS clube,
      CAST(jog.data_nascimento AS STRING) AS data_nascimento,
      jog.url_foto,
      cl.url_escudo
    FROM agg a
    LEFT JOIN {t_jog} jog ON jog.id_jogador = a.id_jogador
    LEFT JOIN {t_cl} cl ON cl.id_clube = a.id_clube
    """
    return db.query(sql, cache_key="talentos_agregado_v2")


def _rank_percentiles(values_by_id: dict[int, float]) -> dict[int, float]:
    """Percentil (0-100) com tratamento de empates."""
    if not values_by_id:
        return {}
    n = len(values_by_id)
    if n == 1:
        k = next(iter(values_by_id))
        return {k: 50.0}
    sorted_items = sorted(values_by_id.items(), key=lambda x: x[1])
    out: dict[int, float] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and sorted_items[j + 1][1] == sorted_items[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0
        pct = round((avg_rank / (n - 1)) * 100.0, 1)
        for k in range(i, j + 1):
            out[sorted_items[k][0]] = pct
        i = j + 1
    return out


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
        "label": "Promessa em Lapidação" if (idade is not None and idade <= 22) else "Composição de Elenco",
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


def _curva_projecao(idade: float | None, score_atual: float, teto: float, pos: str) -> list[dict[str, Any]]:
    """Curva anual realista da idade atual até os 28 anos."""
    if idade is None:
        return []
    pico = 27.5 if pos == "Goleiro" else 25.8
    idade_ini = max(16, int(math.floor(idade)))
    idade_fim = max(idade_ini + 5, 28)
    ano_atual = date.today().year
    pontos = []

    for ag in range(idade_ini, min(idade_fim, 35) + 1):
        delta_anos = ag - idade
        if ag <= idade:
            val = score_atual
            pontos.append({
                "idade": ag,
                "ano": ano_atual + max(0, int(round(delta_anos))),
                "esperado": _r(val, 1),
                "teto": _r(val, 1),
                "conservador": _r(val, 1),
                "atual": True,
            })
            continue

        if ag <= pico:
            # Crescimento côncavo (ganho mais rápido dos 17 aos 23, estabilizando perto do pico)
            denom = max(1.0, pico - idade)
            prog = min(1.0, (ag - idade) / denom)
            curva = math.pow(prog, 0.72)
            esp = score_atual + (teto - score_atual) * curva
        else:
            # Platô de auge (26-29) e declínio suave após 29
            anos_pos = ag - pico
            declinio = max(0.0, anos_pos - 2.0) * (0.9 if pos != "Goleiro" else 0.45)
            esp = max(45.0, teto - declinio)

        margem = min(7.5, 1.4 * math.sqrt(max(0.0, delta_anos)))
        pontos.append({
            "idade": ag,
            "ano": ano_atual + int(round(delta_anos)),
            "esperado": _r(min(99.0, esp), 1),
            "teto": _r(min(99.0, esp + margem), 1),
            "conservador": _r(max(35.0, esp - margem * 0.85), 1),
            "atual": False,
        })
    return pontos


def _construir_indice_talentos() -> dict[str, Any]:
    brutos = _carregar_agregado_sql()
    atletas: list[dict[str, Any]] = []

    for row in brutos:
        mins = int(_num(row.get("minutos")))
        if mins <= 0:
            continue
        p90 = 90.0 / mins
        pos = row.get("posicao") or "Meio-campista"
        idade = _idade_atual(row.get("data_nascimento"), row.get("ultima_idade"))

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

        min_dist = _num(row.get("min_com_dist"))
        dist_p90 = (_num(row.get("sum_dist_km")) * 90.0 / min_dist) if min_dist >= 45 else None
        min_spr = _num(row.get("min_com_sprints"))
        sprints_p90 = (_num(row.get("sum_sprints")) * 90.0 / min_spr) if min_spr >= 45 else None
        vel_max = row.get("vel_max_kmh")
        vel_max_f = float(vel_max) if vel_max is not None else None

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

        gols = int(_num(row.get("gols")))
        assist = int(_num(row.get("assistencias")))
        xg = _num(row.get("xg"))
        xa = _num(row.get("xa"))

        atleta = {
            "id_jogador": int(row["id_jogador"]),
            "nome_jogador": row.get("nome_jogador") or f"Atleta {row['id_jogador']}",
            "url_foto": db.img_jogador(row["id_jogador"], row.get("url_foto")),
            "id_clube": int(row["id_clube"]) if row.get("id_clube") is not None else None,
            "clube": row.get("clube"),
            "url_escudo": db.img_clube(row.get("id_clube"), row.get("url_escudo")),
            "id_campeonato": int(row["id_campeonato"]) if row.get("id_campeonato") is not None else None,
            "campeonato": row.get("campeonato"),
            "url_liga": db.img_liga(row.get("id_campeonato")),
            "pais_liga": row.get("pais_liga"),
            "divisao": int(_num(row.get("divisao"), 1)),
            "ultima_temporada": row.get("ultima_temporada"),
            "temporadas": sorted([str(t) for t in (row.get("temporadas") or []) if t], reverse=True),
            "campeonatos_ids": [int(c) for c in (row.get("campeonatos_ids") or []) if c is not None],
            "posicao": pos,
            "nacionalidade": row.get("nacionalidade"),
            "data_nascimento": row.get("data_nascimento"),
            "idade": idade,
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
            "assistencias": assist,
            "ga": gols + assist,
            "xg": _r(xg, 2),
            "xgot": _r(_num(row.get("xgot")), 2),
            "xa": _r(xa, 2),
            "finalizacoes": int(_num(row.get("finalizacoes"))),
            "finalizacoes_no_gol": int(_num(row.get("finalizacoes_no_gol"))),
            "passes_decisivos": int(_num(row.get("passes_decisivos"))),
            "grandes_chances_criadas": int(_num(row.get("grandes_chances_criadas"))),
            "dribles_certos": int(_num(row.get("dribles_certos"))),
            "conducoes_progressivas": int(_num(row.get("conducoes_progressivas"))),
            "desarmes": int(_num(row.get("desarmes"))),
            "interceptacoes": int(_num(row.get("interceptacoes"))),
            "recuperacoes_bola": int(_num(row.get("recuperacoes_bola"))),
            "cortes": int(_num(row.get("cortes"))),
            "defesas_goleiro": int(_num(row.get("defesas_goleiro"))),
            "gols_evitados": _r(_num(row.get("gols_evitados")), 2),
            "gols_sofridos": int(_num(row.get("gols_sofridos"))),
            # Por 90 min
            "p90": {
                "gols": _r(gols * p90, 2),
                "xg": _r(xg * p90, 2),
                "assistencias": _r(assist * p90, 2),
                "xa": _r(xa * p90, 2),
                "ga": _r((gols + assist) * p90, 2),
                "xga": _r((xg + xa) * p90, 2),
                "finalizacoes": _r(_num(row.get("finalizacoes")) * p90, 2),
                "finalizacoes_no_gol": _r(_num(row.get("finalizacoes_no_gol")) * p90, 2),
                "passes_decisivos": _r(_num(row.get("passes_decisivos")) * p90, 2),
                "grandes_chances_criadas": _r(_num(row.get("grandes_chances_criadas")) * p90, 2),
                "passes_certos": _r(passes_certos * p90, 1),
                "acerto_passe_pct": _r(acerto_passe, 1),
                "passes_campo_adv": _r(_num(row.get("passes_campo_adv_certos")) * p90, 1),
                "passes_terco_final": _r(_num(row.get("passes_terco_final_certos")) * p90, 1),
                "bolas_longas_certas": _r(_num(row.get("bolas_longas_certas")) * p90, 2),
                "cruzamentos_certos": _r(_num(row.get("cruzamentos_certos")) * p90, 2),
                "dribles_certos": _r(_num(row.get("dribles_certos")) * p90, 2),
                "conducoes_progressivas": _r(_num(row.get("conducoes_progressivas")) * p90, 2),
                "progressao_m": _r(_num(row.get("progressao_total_m")) * p90, 1),
                "acoes_com_bola": _r(_num(row.get("acoes_com_bola")) * p90, 1),
                "desarmes": _r(_num(row.get("desarmes")) * p90, 2),
                "desarmes_ganhos": _r(_num(row.get("desarmes_ganhos")) * p90, 2),
                "interceptacoes": _r(_num(row.get("interceptacoes")) * p90, 2),
                "recuperacoes_bola": _r(_num(row.get("recuperacoes_bola")) * p90, 2),
                "cortes": _r(_num(row.get("cortes")) * p90, 2),
                "bloqueios": _r(_num(row.get("bloqueios")) * p90, 2),
                "duelos_ganhos": _r((duelos_t_g + duelos_a_g) * p90, 2),
                "duelos_aereos_ganhos": _r(duelos_a_g * p90, 2),
                "pct_duelos": _r(pct_duelos, 1),
                "distancia_km": _r(dist_p90, 2) if dist_p90 is not None else None,
                "sprints": _r(sprints_p90, 1) if sprints_p90 is not None else None,
                "vel_max_kmh": _r(vel_max_f, 1) if vel_max_f is not None else None,
                "defesas": _r(_num(row.get("defesas_goleiro")) * p90, 2),
                "defesas_dentro_area": _r(_num(row.get("defesas_dentro_area")) * p90, 2),
                "gols_evitados": _r(_num(row.get("gols_evitados")) * p90, 2),
                "gols_sofridos": _r(_num(row.get("gols_sofridos")) * p90, 2),
                "saidas_alto": _r(_num(row.get("saidas_alto_seguras")) * p90, 2),
                "libero": _r((_num(row.get("libero_certas")) + _num(row.get("saidas_gol_certas"))) * p90, 2),
            },
        }
        def _rate_valid(val_key: str, min_key: str, min_req: int = 90) -> tuple[float | None, int]:
            vm = int(_num(row.get(min_key)))
            if vm < min_req:
                return None, 0
            return _num(row.get(val_key)) * 90.0 / vm, vm

        fins_tot = _num(row.get("finalizacoes"))
        drib_tent = _num(row.get("dribles_tentados"))
        drib_cert = _num(row.get("dribles_certos"))
        defesas_tot = _num(row.get("defesas_goleiro"))
        gols_sof_tot = _num(row.get("gols_sofridos"))
        chutes_enfrentados = defesas_tot + gols_sof_tot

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
            "save_pct": ((defesas_tot / chutes_enfrentados * 100.0) if chutes_enfrentados >= 25 else None, mins),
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
    # - Corrige viés de nulos históricos (compara cada métrica apenas contra quem
    #   tem dados reais naquela coluna, sem penalizar ou inflar temporadas antigas)
    # - Empirical Bayes Shrinkage (K=1500 min ≈ 17 jogos completos): amostras
    #   pequenas convergem para a média da posição (50)
    # - Escala calibrada em desvios-padrão (média 50, +1σ ≈ 62.5, +2σ ≈ 75,
    #   +3σ ≈ 86, +4σ ≈ 94-99): somente outliers geracionais alcançam 90+
    # =========================================================================
    K_PRIOR_MIN = 1500.0
    MIN_POOL_REF = 900
    MIN_AXIS_REF = 1200

    def _z_para_escala_rigorosa(z: float) -> float:
        score = 50.0 + 12.5 * z
        if score > 82.0:
            score = 82.0 + (score - 82.0) * 0.65
        elif score < 18.0:
            score = 18.0 + (score - 18.0) * 0.65
        return round(min(99.0, max(5.0, score)), 1)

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

        # 1. Média e desvio-padrão de referência por sub-métrica (somente atletas com minutos válidos)
        todas_chaves_m = {"rating"}
        for _, _, comps in eixos_def:
            for mk, _ in comps:
                todas_chaves_m.add(mk)

        ref_stats: dict[str, tuple[float, float]] = {}
        for mk in todas_chaves_m:
            pool_vals = [
                a["_m"][mk][0]
                for a in grupo
                if a["_m"][mk][0] is not None and a["_m"][mk][1] >= MIN_POOL_REF
            ]
            if len(pool_vals) < 12:
                pool_vals = [
                    a["_m"][mk][0]
                    for a in grupo
                    if a["_m"][mk][0] is not None and a["_m"][mk][1] >= 270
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

        # Rating rigoroso (com shrinkage bayesiano)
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

        # 2. Compósito por eixo: usa z_raw de regulares (>=1200 min) para calibrar sd_ax sem distorção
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
                if raw_por_id[a["id_jogador"]] is not None and min_eixo_por_id[a["id_jogador"]] >= MIN_AXIS_REF
            ]
            if len(ref_eixo) < 12:
                ref_eixo = [
                    raw_por_id[a["id_jogador"]]
                    for a in grupo
                    if raw_por_id[a["id_jogador"]] is not None and min_eixo_por_id[a["id_jogador"]] >= 360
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

            # Confiabilidade por amostra de minutos (evita distorções com poucos minutos jogados)
            confianca = min(1.0, math.sqrt(a["minutos"] / 900.0))
            bonus_titular = (a["pct_titular"] / 100.0) * 6.0

            # Score Atual (0-100): âncora em 50 para amostras pequenas
            score_bruto = 0.56 * media_pilares + 0.36 * pr + 0.08 * min(100.0, 45.0 + bonus_titular * 8.0)
            score_atual = 50.0 + (score_bruto - 50.0) * (0.45 + 0.55 * confianca)
            score_atual = _r(min(97.0, max(25.0, score_atual)), 1)

            # Projeção de Carreira (Teto Projetado 0-100)
            idade = a["idade"]
            pico = 27.5 if pos == "Goleiro" else 26.0
            if idade is not None and idade < pico:
                anos_runway = pico - idade
                fator_base = min(18.5, anos_runway * 2.35)
                bonus_jovem_titular = (2.8 if (idade <= 21 and a["minutos"] >= 450 and a["divisao"] == 1) else
                                       1.5 if (idade <= 23 and a["minutos"] >= 450 and a["divisao"] == 1) else 0.0)
                bonus_evolucao = max(-2.5, min(4.0, a["delta_rating"] * 10.0))
                pct_fis = next((r["valor"] for r in radar if r["chave"] == "fisico"), 50.0)
                bonus_fisico = 2.5 if pct_fis >= 70 else (1.0 if pct_fis >= 58 else 0.0)
                ganho = (fator_base + bonus_jovem_titular + bonus_evolucao + bonus_fisico) * (0.45 + 0.55 * confianca)
                teto = min(98.0, max(score_atual, score_atual + ganho))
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
            a["curva_projecao"] = _curva_projecao(idade, score_atual, teto, pos)

    mapa_por_id = {a["id_jogador"]: a for a in atletas}
    return {"lista": atletas, "por_id": mapa_por_id}


def obter_indice_talentos() -> dict[str, Any]:
    return db.cached_compute("indice_talentos_v2", _construir_indice_talentos, persist_disk=False)


MIN_MINUTOS_SIMILARES = 18000


def atletas_similares(id_jogador: int, limite: int = 5, min_minutos: int = MIN_MINUTOS_SIMILARES) -> list[dict[str, Any]]:
    indice = obter_indice_talentos()
    alvo = indice["por_id"].get(id_jogador)
    if not alvo:
        return []
    vec_alvo = [r["valor"] for r in alvo["radar"]]
    norm_alvo = math.sqrt(sum(v * v for v in vec_alvo)) or 1.0

    candidatos = []
    for outro in indice["lista"]:
        if outro["id_jogador"] == id_jogador:
            continue
        if outro["posicao"] != alvo["posicao"] or outro["minutos"] < min_minutos:
            continue
        vec = [r["valor"] for r in outro["radar"]]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        cos = sum(x * y for x, y in zip(vec_alvo, vec)) / (norm_alvo * norm)
        # Penalidade leve pela diferença de magnitude total (para não igualar 90/90 com 30/30)
        diff_mag = abs(alvo["score_atual"] - outro["score_atual"]) / 100.0
        sim = max(0.0, min(99.5, (cos * 0.80 + (1.0 - diff_mag) * 0.20) * 100.0))
        candidatos.append((sim, outro))

    candidatos.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "id_jogador": o["id_jogador"],
            "nome_jogador": o["nome_jogador"],
            "url_foto": o["url_foto"],
            "id_clube": o["id_clube"],
            "clube": o["clube"],
            "url_escudo": o["url_escudo"],
            "idade": o["idade"],
            "minutos": o["minutos"],
            "posicao": o["posicao"],
            "campeonato": o["campeonato"],
            "score_atual": o["score_atual"],
            "potencial": o["potencial"],
            "rating": o["rating"],
            "similaridade_pct": round(sim, 1),
        }
        for sim, o in candidatos[:limite]
    ]
