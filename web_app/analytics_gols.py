"""Motor Analítico da Página 'Gols' — Raio-X Minucioso de Todos os Gols do Banco.

Permite analisar nominalmente e proporcionalmente (% do total de gols):
  - Gols de pênalti
  - Dependência de assistência (vs gols solo)
  - Gols de cabeça (jogo aéreo)
  - Gols de bola parada (escanteio, falta, bola parada, lateral)
  - Gols de contra-ataque (transição)
  - Gols de bola rolando sem pênalti (npG)
  - Gols de fora da área
  - Pé esquerdo / Pé direito
  - Gols nos minutos finais (76–90+')
  - Eficiência de finalização (Gols − xG / Aproveitamento xG)

Critério obrigatório: mínimo de 5 gols marcados no recorte selecionado (`MIN_GOLS = 5`).
"""

from __future__ import annotations

import math
from typing import Any

import db
import queries_bq

MIN_GOLS = 5
POR_PAGINA = 25

CATEGORIAS_GOLS: list[dict[str, Any]] = [
    {
        "chave": "penalti",
        "label": "Gols de Pênalti",
        "col_nom": "gols_penalti",
        "col_pct": "pct_penalti",
        "cor": "#ff762e",
        "desc": "Jogadores com mais gols convertidos da marca da cal (nominal e % do total de gols)",
    },
    {
        "chave": "assistencia",
        "label": "Dependência de Assistência",
        "col_nom": "gols_assistencia",
        "col_pct": "pct_assistencia",
        "cor": "#75bef5",
        "desc": "Gols originados diretamente de assistência de companheiro — identifica finalizadores dependentes de passe",
    },
    {
        "chave": "cabeca",
        "label": "Gols de Cabeça (Jogo Aéreo)",
        "col_nom": "gols_cabeca",
        "col_pct": "pct_cabeca",
        "cor": "#4ad7a0",
        "desc": "Especialistas no jogo aéreo ofensivo (nominal e proporção sobre o total de gols)",
    },
    {
        "chave": "bola_parada",
        "label": "Gols de Bola Parada",
        "col_nom": "gols_bola_parada",
        "col_pct": "pct_bola_parada",
        "cor": "#f2bf63",
        "desc": "Escanteios, cobranças de falta, bolas paradas e cobranças de lateral (exclui pênaltis)",
    },
    {
        "chave": "contra_ataque",
        "label": "Gols de Contra-ataque",
        "col_nom": "gols_contra_ataque",
        "col_pct": "pct_contra_ataque",
        "cor": "#38d9d9",
        "desc": "Ataques rápidos em transição ofensiva — identifica atletas mais letais em velocidade",
    },
    {
        "chave": "fora_area",
        "label": "Gols de Fora da Área",
        "col_nom": "gols_fora_area",
        "col_pct": "pct_fora_area",
        "cor": "#bba0ff",
        "desc": "Finalizações convertidas de longa distância (fora da grande área pelas coordenadas do chute)",
    },
    {
        "chave": "bola_rolando",
        "label": "Gols em Bola Rolando (sem Pênalti)",
        "col_nom": "gols_bola_rolando",
        "col_pct": "pct_bola_rolando",
        "cor": "#4ad7a0",
        "desc": "Gols em jogo aberto (com assistência, jogada normal ou contra-ataque), excluindo pênaltis e bolas paradas",
    },
    {
        "chave": "sem_assistencia",
        "label": "Gols Solo / Sem Assistência",
        "col_nom": "gols_sem_assistencia",
        "col_pct": "pct_sem_assistencia",
        "cor": "#ff7385",
        "desc": "Gols sem passe direto de assistência (jogadas individuais, rebotes, faltas diretas — sem pênalti)",
    },
    {
        "chave": "minutos_finais",
        "label": "Gols nos Minutos Finais (76–90+')",
        "col_nom": "gols_finais",
        "col_pct": "pct_finais",
        "cor": "#ff762e",
        "desc": "Jogadores mais decisivos na reta final das partidas (a partir dos 76 minutos)",
    },
    {
        "chave": "pe_esquerdo",
        "label": "Gols de Pé Esquerdo",
        "col_nom": "gols_pe_esquerdo",
        "col_pct": "pct_pe_esquerdo",
        "cor": "#75bef5",
        "desc": "Volume e proporção de gols marcados com a perna esquerda",
    },
    {
        "chave": "pe_direito",
        "label": "Gols de Pé Direito",
        "col_nom": "gols_pe_direito",
        "col_pct": "pct_pe_direito",
        "cor": "#38d9d9",
        "desc": "Volume e proporção de gols marcados com a perna direita",
    },
    {
        "chave": "total_gols",
        "label": "Artilharia Geral (Total de Gols)",
        "col_nom": "gols_total",
        "col_pct": "pct_bola_rolando",
        "cor": "#4ad7a0",
        "desc": "Maiores goleadores do recorte com raio-X completo de como cada atleta marca",
    },
]

_MAP_CAT = {c["chave"]: c for c in CATEGORIAS_GOLS}


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v: float | None, digits: int = 1) -> float | None:
    if v is None:
        return None
    return round(float(v), digits)


def _opcoes_filtros_gols() -> dict[str, Any]:
    t_j = db.tbl("jogos")
    par = db.run_parallel({
        "ligas": queries_bq.listar_ligas,
        "temps": lambda: db.query(
            f"SELECT DISTINCT temporada FROM {t_j} WHERE temporada IS NOT NULL ORDER BY temporada DESC",
            cache_key="gols_filtros_temps_v1",
        ),
    })
    return {
        "ligas": par["ligas"],
        "temporadas": [r["temporada"] for r in par["temps"] if r.get("temporada")],
        "posicoes": ["Atacante", "Meio-campista", "Defensor", "Goleiro"],
    }


def _carregar_base_gols(
    *,
    campeonato_id: int | None,
    temporada: str | None,
) -> dict[str, Any]:
    t_fin = db.tbl("finalizacoes")
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    wheres = [
        "f.desfecho = 'Gol'",
        "COALESCE(f.situacao, '') <> 'Disputa de pênaltis'",
        "COALESCE(f.tipo_gol, '') <> 'Gol contra'",
        "f.id_jogador IS NOT NULL",
    ]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    cond = " AND ".join(wheres)

    sql_jogadores = f"""
        WITH gols_base AS (
          SELECT
            f.id_jogador,
            f.nome_jogador,
            f.id_clube,
            f.clube,
            f.data_partida,
            f.minuto,
            f.tipo_gol,
            f.situacao,
            f.parte_do_corpo,
            f.regiao_no_gol,
            f.xg,
            f.xgot,
            f.coord_jogador_x,
            f.coord_jogador_y,
            j.id_campeonato,
            j.campeonato
          FROM {t_fin} f
          JOIN {t_j} j ON j.id_jogo = f.id_jogo
          WHERE {cond}
        ),
        pos_jog AS (
          SELECT
            id_jogador,
            arg_max(posicao, data_partida) FILTER (WHERE posicao IS NOT NULL) AS posicao
          FROM {t_ej}
          WHERE id_jogador IS NOT NULL
          GROUP BY id_jogador
        ),
        agg AS (
          SELECT
            g.id_jogador,
            ANY_VALUE(g.nome_jogador) AS nome_jogador_fin,
            arg_max(g.id_clube, g.data_partida) AS id_clube,
            arg_max(g.clube, g.data_partida) AS clube_fin,
            arg_max(g.id_campeonato, g.data_partida) AS id_campeonato,
            arg_max(g.campeonato, g.data_partida) AS campeonato,
            COUNT(*) AS gols_total,
            COUNT(*) FILTER (WHERE g.tipo_gol = 'Pênalti' OR g.situacao = 'Pênalti') AS gols_penalti,
            COUNT(*) FILTER (WHERE g.situacao = 'Com assistência') AS gols_assistencia,
            COUNT(*) FILTER (WHERE g.parte_do_corpo = 'Cabeça') AS gols_cabeca,
            COUNT(*) FILTER (WHERE g.parte_do_corpo = 'Pé direito') AS gols_pe_direito,
            COUNT(*) FILTER (WHERE g.parte_do_corpo = 'Pé esquerdo') AS gols_pe_esquerdo,
            COUNT(*) FILTER (WHERE g.situacao IN ('Escanteio', 'Bola parada', 'Cobrança de falta', 'Cobrança de lateral')) AS gols_bola_parada,
            COUNT(*) FILTER (WHERE g.situacao = 'Escanteio') AS gols_escanteio,
            COUNT(*) FILTER (WHERE g.situacao IN ('Bola parada', 'Cobrança de falta')) AS gols_falta,
            COUNT(*) FILTER (WHERE g.situacao = 'Contra-ataque') AS gols_contra_ataque,
            COUNT(*) FILTER (
              WHERE g.situacao IN ('Com assistência', 'Jogada normal', 'Contra-ataque')
                AND COALESCE(g.tipo_gol, '') <> 'Pênalti'
            ) AS gols_bola_rolando,
            COUNT(*) FILTER (
              WHERE COALESCE(g.situacao, '') NOT IN ('Com assistência', 'Pênalti')
                AND COALESCE(g.tipo_gol, '') <> 'Pênalti'
            ) AS gols_sem_assistencia,
            COUNT(*) FILTER (
              WHERE g.coord_jogador_x IS NOT NULL AND g.coord_jogador_y IS NOT NULL
                AND (g.coord_jogador_x > 16.5 OR ABS(g.coord_jogador_y - 50.0) > 29.6)
                AND COALESCE(g.tipo_gol, '') <> 'Pênalti' AND COALESCE(g.situacao, '') <> 'Pênalti'
            ) AS gols_fora_area,
            COUNT(*) FILTER (WHERE g.minuto IS NOT NULL AND g.minuto >= 76) AS gols_finais,
            COUNT(*) FILTER (WHERE g.minuto IS NOT NULL AND g.minuto <= 15) AS gols_inicio,
            COUNT(*) FILTER (WHERE g.minuto IS NOT NULL AND g.minuto <= 45) AS gols_1t,
            COUNT(*) FILTER (WHERE g.minuto IS NOT NULL AND g.minuto > 45) AS gols_2t,
            COUNT(g.xg) AS gols_com_xg,
            ROUND(SUM(COALESCE(g.xg, 0)), 2) AS xg_gols,
            ROUND(SUM(COALESCE(g.xgot, 0)), 2) AS xgot_gols
          FROM gols_base g
          GROUP BY g.id_jogador
          HAVING COUNT(*) >= {MIN_GOLS}
        )
        SELECT
          a.*,
          COALESCE(jog.nome_jogador, a.nome_jogador_fin) AS nome_jogador,
          jog.nacionalidade,
          COALESCE(cl.clube, a.clube_fin) AS clube,
          pj.posicao
        FROM agg a
        LEFT JOIN {t_jog} jog ON jog.id_jogador = a.id_jogador
        LEFT JOIN {t_cl} cl ON cl.id_clube = a.id_clube
        LEFT JOIN pos_jog pj ON pj.id_jogador = a.id_jogador
        ORDER BY a.gols_total DESC
    """

    sql_global = f"""
        WITH gols_base AS (
          SELECT
            f.id_jogador, f.minuto, f.mando, f.tipo_gol, f.situacao,
            f.parte_do_corpo, f.regiao_no_gol, f.xg, f.xgot,
            f.coord_jogador_x, f.coord_jogador_y
          FROM {t_fin} f
          JOIN {t_j} j ON j.id_jogo = f.id_jogo
          WHERE {cond}
        )
        SELECT
          COUNT(*) AS total_gols,
          COUNT(DISTINCT id_jogador) AS total_marcadores,
          COUNT(*) FILTER (WHERE tipo_gol = 'Pênalti' OR situacao = 'Pênalti') AS gols_penalti,
          COUNT(*) FILTER (WHERE situacao = 'Com assistência') AS gols_assistencia,
          COUNT(*) FILTER (WHERE parte_do_corpo = 'Cabeça') AS gols_cabeca,
          COUNT(*) FILTER (WHERE parte_do_corpo = 'Pé direito') AS gols_pe_direito,
          COUNT(*) FILTER (WHERE parte_do_corpo = 'Pé esquerdo') AS gols_pe_esquerdo,
          COUNT(*) FILTER (WHERE situacao IN ('Escanteio', 'Bola parada', 'Cobrança de falta', 'Cobrança de lateral')) AS gols_bola_parada,
          COUNT(*) FILTER (WHERE situacao = 'Escanteio') AS gols_escanteio,
          COUNT(*) FILTER (WHERE situacao IN ('Bola parada', 'Cobrança de falta')) AS gols_falta,
          COUNT(*) FILTER (WHERE situacao = 'Cobrança de lateral') AS gols_lateral,
          COUNT(*) FILTER (WHERE situacao = 'Contra-ataque') AS gols_contra_ataque,
          COUNT(*) FILTER (WHERE situacao = 'Jogada normal') AS gols_jogada_normal,
          COUNT(*) FILTER (
            WHERE coord_jogador_x IS NOT NULL AND coord_jogador_y IS NOT NULL
              AND (coord_jogador_x > 16.5 OR ABS(coord_jogador_y - 50.0) > 29.6)
              AND COALESCE(tipo_gol, '') <> 'Pênalti' AND COALESCE(situacao, '') <> 'Pênalti'
          ) AS gols_fora_area,
          COUNT(*) FILTER (WHERE mando = 'Casa') AS gols_casa,
          COUNT(*) FILTER (WHERE mando = 'Fora') AS gols_fora,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto <= 15) AS m_0_15,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto BETWEEN 16 AND 30) AS m_16_30,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto BETWEEN 31 AND 45) AS m_31_45,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto BETWEEN 46 AND 60) AS m_46_60,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto BETWEEN 61 AND 75) AS m_61_75,
          COUNT(*) FILTER (WHERE minuto IS NOT NULL AND minuto >= 76) AS m_76_90,
          COUNT(xg) AS gols_com_xg,
          ROUND(SUM(COALESCE(xg, 0)), 2) AS xg_gols_total,
          ROUND(AVG(xg), 3) AS xg_medio_gol
        FROM gols_base
    """

    sql_regioes = f"""
        SELECT
          f.regiao_no_gol AS label,
          COUNT(*) AS total,
          ROUND(AVG(f.xg), 3) AS xg_medio
        FROM {t_fin} f
        JOIN {t_j} j ON j.id_jogo = f.id_jogo
        WHERE {cond} AND f.regiao_no_gol IS NOT NULL
        GROUP BY 1
        ORDER BY 2 DESC
        LIMIT 10
    """

    key_suf = f"{campeonato_id}_{temporada}"
    par = db.run_parallel({
        "jogadores": lambda: db.query(sql_jogadores, cache_key=f"gols_jog_v1_{key_suf}"),
        "global": lambda: db.query(sql_global, cache_key=f"gols_glob_v1_{key_suf}"),
        "regioes": lambda: db.query(sql_regioes, cache_key=f"gols_reg_v1_{key_suf}"),
    })
    return par


def consultar_gols(
    *,
    categoria: str = "penalti",
    modo: str = "proporcional",
    ordem: str = "desc",
    temporada: str | None = None,
    campeonato_id: int | None = None,
    posicao: str | None = None,
    busca: str | None = None,
    pagina: int = 1,
) -> dict[str, Any]:
    cat_key = categoria if categoria in _MAP_CAT else "penalti"
    cat_meta = _MAP_CAT[cat_key]
    modo_norm = "nominal" if (modo or "").lower() == "nominal" else "proporcional"
    if cat_key == "total_gols":
        modo_norm = "nominal"
    reverso = (ordem or "desc").lower() != "asc"

    par_all = db.run_parallel({
        "base": lambda: _carregar_base_gols(campeonato_id=campeonato_id, temporada=temporada),
        "filtros": _opcoes_filtros_gols,
    })
    base = par_all["base"]
    glob_row = base["global"][0] if base["global"] else {}
    tot_g = int(_num(glob_row.get("total_gols")))

    def _gpct(v: Any) -> float | None:
        return _r(_num(v) * 100.0 / tot_g, 1) if tot_g > 0 else None

    resumo_global = {
        "total_gols": tot_g,
        "total_marcadores": int(_num(glob_row.get("total_marcadores"))),
        "jogadores_elegiveis": len(base["jogadores"]),
        "min_gols": MIN_GOLS,
        "gols_penalti": int(_num(glob_row.get("gols_penalti"))),
        "pct_penalti": _gpct(glob_row.get("gols_penalti")),
        "gols_assistencia": int(_num(glob_row.get("gols_assistencia"))),
        "pct_assistencia": _gpct(glob_row.get("gols_assistencia")),
        "gols_cabeca": int(_num(glob_row.get("gols_cabeca"))),
        "pct_cabeca": _gpct(glob_row.get("gols_cabeca")),
        "gols_bola_parada": int(_num(glob_row.get("gols_bola_parada"))),
        "pct_bola_parada": _gpct(glob_row.get("gols_bola_parada")),
        "gols_contra_ataque": int(_num(glob_row.get("gols_contra_ataque"))),
        "pct_contra_ataque": _gpct(glob_row.get("gols_contra_ataque")),
        "gols_fora_area": int(_num(glob_row.get("gols_fora_area"))),
        "pct_fora_area": _gpct(glob_row.get("gols_fora_area")),
        "gols_casa": int(_num(glob_row.get("gols_casa"))),
        "gols_fora": int(_num(glob_row.get("gols_fora"))),
        "xg_medio_gol": glob_row.get("xg_medio_gol"),
        "por_situacao": [
            {"label": "Com assistência", "total": int(_num(glob_row.get("gols_assistencia")))},
            {"label": "Jogada normal", "total": int(_num(glob_row.get("gols_jogada_normal")))},
            {"label": "Escanteio", "total": int(_num(glob_row.get("gols_escanteio")))},
            {"label": "Pênalti", "total": int(_num(glob_row.get("gols_penalti")))},
            {"label": "Falta / Bola Parada", "total": int(_num(glob_row.get("gols_falta")))},
            {"label": "Contra-ataque", "total": int(_num(glob_row.get("gols_contra_ataque")))},
            {"label": "Cobrança de lateral", "total": int(_num(glob_row.get("gols_lateral")))},
        ],
        "por_corpo": [
            {"label": "Pé direito", "total": int(_num(glob_row.get("gols_pe_direito")))},
            {"label": "Pé esquerdo", "total": int(_num(glob_row.get("gols_pe_esquerdo")))},
            {"label": "Cabeça", "total": int(_num(glob_row.get("gols_cabeca")))},
            {
                "label": "Outra parte",
                "total": max(
                    0,
                    tot_g
                    - int(_num(glob_row.get("gols_pe_direito")))
                    - int(_num(glob_row.get("gols_pe_esquerdo")))
                    - int(_num(glob_row.get("gols_cabeca"))),
                ),
            },
        ],
        "por_faixa_minuto": [
            {"faixa": "0–15'", "total": int(_num(glob_row.get("m_0_15")))},
            {"faixa": "16–30'", "total": int(_num(glob_row.get("m_16_30")))},
            {"faixa": "31–45+'", "total": int(_num(glob_row.get("m_31_45")))},
            {"faixa": "46–60'", "total": int(_num(glob_row.get("m_46_60")))},
            {"faixa": "61–75'", "total": int(_num(glob_row.get("m_61_75")))},
            {"faixa": "76–90+'", "total": int(_num(glob_row.get("m_76_90")))},
        ],
        "por_regiao_gol": base["regioes"],
    }

    q = (busca or "").strip().lower()
    jogadores = []
    for r in base["jogadores"]:
        g_tot = int(_num(r.get("gols_total")))
        if g_tot < MIN_GOLS:
            continue
        pos = r.get("posicao") or "Atacante"
        if posicao and pos != posicao:
            continue
        nome = r.get("nome_jogador") or ""
        clube = r.get("clube") or ""
        if q and q not in nome.lower() and q not in clube.lower():
            continue

        def _pct(val: Any) -> float:
            return round(_num(val) * 100.0 / g_tot, 1)

        item = {
            "id_jogador": int(r["id_jogador"]),
            "nome_jogador": nome,
            "url_foto": db.img_jogador(r["id_jogador"]),
            "nacionalidade": r.get("nacionalidade"),
            "id_clube": r.get("id_clube"),
            "clube": clube,
            "url_escudo": db.img_clube(r.get("id_clube")),
            "id_campeonato": r.get("id_campeonato"),
            "campeonato": r.get("campeonato"),
            "posicao": pos,
            "gols_total": g_tot,
            "gols_penalti": int(_num(r.get("gols_penalti"))),
            "pct_penalti": _pct(r.get("gols_penalti")),
            "gols_assistencia": int(_num(r.get("gols_assistencia"))),
            "pct_assistencia": _pct(r.get("gols_assistencia")),
            "gols_cabeca": int(_num(r.get("gols_cabeca"))),
            "pct_cabeca": _pct(r.get("gols_cabeca")),
            "gols_bola_parada": int(_num(r.get("gols_bola_parada"))),
            "pct_bola_parada": _pct(r.get("gols_bola_parada")),
            "gols_escanteio": int(_num(r.get("gols_escanteio"))),
            "gols_falta": int(_num(r.get("gols_falta"))),
            "gols_contra_ataque": int(_num(r.get("gols_contra_ataque"))),
            "pct_contra_ataque": _pct(r.get("gols_contra_ataque")),
            "gols_bola_rolando": int(_num(r.get("gols_bola_rolando"))),
            "pct_bola_rolando": _pct(r.get("gols_bola_rolando")),
            "gols_sem_assistencia": int(_num(r.get("gols_sem_assistencia"))),
            "pct_sem_assistencia": _pct(r.get("gols_sem_assistencia")),
            "gols_fora_area": int(_num(r.get("gols_fora_area"))),
            "pct_fora_area": _pct(r.get("gols_fora_area")),
            "gols_finais": int(_num(r.get("gols_finais"))),
            "pct_finais": _pct(r.get("gols_finais")),
            "gols_pe_esquerdo": int(_num(r.get("gols_pe_esquerdo"))),
            "pct_pe_esquerdo": _pct(r.get("gols_pe_esquerdo")),
            "gols_pe_direito": int(_num(r.get("gols_pe_direito"))),
            "pct_pe_direito": _pct(r.get("gols_pe_direito")),
            "gols_1t": int(_num(r.get("gols_1t"))),
            "gols_2t": int(_num(r.get("gols_2t"))),
            "xg_gols": _r(_num(r.get("xg_gols")), 2) if int(_num(r.get("gols_com_xg"))) > 0 else None,
            "xg_medio_gol": _r(_num(r.get("xg_gols")) / int(_num(r.get("gols_com_xg"))), 3) if int(_num(r.get("gols_com_xg"))) > 0 else None,
        }
        item["valor_nominal"] = item[cat_meta["col_nom"]]
        item["valor_proporcional"] = item[cat_meta["col_pct"]]
        jogadores.append(item)

    if modo_norm == "nominal":
        jogadores.sort(
            key=lambda x: (x["valor_nominal"], x["valor_proporcional"], x["gols_total"]),
            reverse=reverso,
        )
    else:
        jogadores.sort(
            key=lambda x: (x["valor_proporcional"], x["valor_nominal"], x["gols_total"]),
            reverse=reverso,
        )

    # Destaques rápidos (Top 1 de cada arquétipo principal, sobre a amostra filtrada)
    def _top_de(col_p: str, col_n: str) -> dict[str, Any] | None:
        cand = [x for x in jogadores if x[col_n] > 0]
        if not cand:
            return None
        best_nom = max(cand, key=lambda x: (x[col_n], x[col_p]))
        best_pct = max(cand, key=lambda x: (x[col_p], x[col_n]))
        return {
            "nominal": {
                "id_jogador": best_nom["id_jogador"],
                "nome_jogador": best_nom["nome_jogador"],
                "clube": best_nom["clube"],
                "url_foto": best_nom["url_foto"],
                "gols_total": best_nom["gols_total"],
                "valor": best_nom[col_n],
                "pct": best_nom[col_p],
            },
            "proporcional": {
                "id_jogador": best_pct["id_jogador"],
                "nome_jogador": best_pct["nome_jogador"],
                "clube": best_pct["clube"],
                "url_foto": best_pct["url_foto"],
                "gols_total": best_pct["gols_total"],
                "valor": best_pct[col_n],
                "pct": best_pct[col_p],
            },
        }

    destaques = {
        "penalti": _top_de("pct_penalti", "gols_penalti"),
        "assistencia": _top_de("pct_assistencia", "gols_assistencia"),
        "cabeca": _top_de("pct_cabeca", "gols_cabeca"),
        "bola_parada": _top_de("pct_bola_parada", "gols_bola_parada"),
        "contra_ataque": _top_de("pct_contra_ataque", "gols_contra_ataque"),
        "fora_area": _top_de("pct_fora_area", "gols_fora_area"),
    }

    total = len(jogadores)
    total_paginas = max(1, math.ceil(total / POR_PAGINA))
    pag = max(1, min(int(pagina or 1), total_paginas))
    ini = (pag - 1) * POR_PAGINA
    slice_itens = []
    for idx, it in enumerate(jogadores[ini:ini + POR_PAGINA], start=ini + 1):
        slice_itens.append({**it, "rank": idx})

    top_grafico = jogadores[:12]

    return {
        "min_gols": MIN_GOLS,
        "categoria": cat_meta,
        "modo": modo_norm,
        "ordem": "desc" if reverso else "asc",
        "resumo_global": resumo_global,
        "destaques": destaques,
        "top_grafico": top_grafico,
        "itens": slice_itens,
        "total": total,
        "pagina": pag,
        "por_pagina": POR_PAGINA,
        "total_paginas": total_paginas,
        "catalogo_categorias": CATEGORIAS_GOLS,
        "filtros": par_all["filtros"],
    }
