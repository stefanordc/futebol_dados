"""Motor de Análise de Desempenho de Clubes (nível analista de desempenho profissional).

Produz estatísticas completas e séries interativas para o Perfil do Clube a partir de:
  - `jogos` (resultados, placares 1T/2T, formações, mandante/visitante, competições)
  - `estatisticas_coletivas` (períodos Completo, 1º Tempo e 2º Tempo — clube e adversário)
  - `finalizacoes` (xG, xGOT, npxG, origem/situação, timing 15 em 15 min, faixas de xG, shotmap)
  - `estatisticas_jogadores` (zonas de velocidade, picos físicos e contribuição ofensiva do elenco)
  - `tecnicos` (treinador por partida)
"""

from __future__ import annotations

import math
from typing import Any

import db

# Todas as colunas numéricas de `estatisticas_coletivas` (período Completo)
_EC_COLS = (
    "rating", "posse_bola_pct",
    "xg", "xgot", "xg_contra", "xgot_contra",
    "total_finalizacoes", "finalizacoes_no_gol", "finalizacoes_fora",
    "finalizacoes_bloqueadas", "bolas_na_trave",
    "finalizacoes_dentro_area", "finalizacoes_fora_area",
    "grandes_chances_criadas", "grandes_chances_convertidas", "grandes_chances_perdidas",
    "escanteios", "entradas_terco_final", "toques_area_adversaria",
    "passes_terco_final_certos", "total_passes_terco_final", "passes_profundidade_certos",
    "total_passes", "passes_certos",
    "bolas_longas_certas", "total_bolas_longas",
    "cruzamentos_certos", "total_cruzamentos",
    "dribles_certos", "total_dribles",
    "faltas_sofridas_terco_final", "impedimentos", "desarmado",
    "arremessos_laterais", "faltas_cometidas", "tiros_livres",
    "cartoes_amarelos", "cartoes_vermelhos",
    "duelos_ganhos_pct", "duelos_terrestres_ganhos", "total_duelos_terrestres",
    "duelos_aereos_ganhos", "total_duelos_aereos",
    "desarmes", "desarmes_ganhos", "desarmes_ganhos_pct",
    "interceptacoes", "recuperacoes_bola", "cortes",
    "erros_finalizacao", "erros_gol",
    "defesas_goleiro", "grandes_defesas", "gols_evitados",
    "penaltis_defendidos", "saidas_alto_seguras", "socos_bola", "tiros_de_meta",
    "distancia_percorrida_km", "sprints",
    "meters_covered_high_speed_running", "meters_covered_sprinting", "top_speed",
    "finalizacoes_contra", "finalizacoes_gol_contra", "grandes_chances_contra",
)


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


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def _norm_score(val: float | None, lo: float, hi: float, invert: bool = False) -> float:
    """Normaliza uma métrica para escala 0-100 de radar tático."""
    if val is None or hi == lo:
        return 50.0
    t = (float(val) - lo) / (hi - lo)
    if invert:
        t = 1.0 - t
    return round(_clamp(t * 100.0, 8.0, 98.0), 1)


def _classificar_eficiencia_xg(pct: float | None, diff: float | None) -> dict[str, str]:
    if pct is None:
        return {"codigo": "sem_dados", "label": "Sem amostra de xG", "cor": "#96a5ba"}
    if pct >= 120.0 or (diff is not None and diff >= 8.0):
        return {"codigo": "letal", "label": "Finalização Letal", "cor": "#4ad7a0"}
    if pct >= 106.0:
        return {"codigo": "acima", "label": "Conversão Acima do Esperado", "cor": "#4ad7a0"}
    if pct >= 94.0:
        return {"codigo": "equilibrada", "label": "Conversão Equilibrada", "cor": "#75bef5"}
    if pct >= 82.0:
        return {"codigo": "abaixo", "label": "Abaixo do Esperado", "cor": "#f2bf63"}
    return {"codigo": "desperdicio", "label": "Desperdício de Chances", "cor": "#ff7385"}


def _classificar_pressao(ppda: float | None) -> str | None:
    if ppda is None:
        return None
    if ppda <= 8.5:
        return "Pressão Ultra-Alta (Gegenpressing)"
    if ppda <= 10.8:
        return "Pressão Alta Agressiva"
    if ppda <= 13.5:
        return "Pressão Moderada / Bloco Médio"
    return "Bloco Compacto / Reativo"


def _obter_partidas_clube_raw(id_clube: int) -> list[dict[str, Any]]:
    """Busca TODAS as partidas do clube (com estatísticas próprias, do rival e técnico) em 1 query cacheada."""
    cid = db.sql_int(id_clube)
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_tec = db.tbl("tecnicos")

    sql = f"""
        WITH tec_cl AS (
          SELECT id_jogo, ANY_VALUE(id_tecnico) AS id_tecnico, ANY_VALUE(nome_tecnico) AS nome_tecnico
          FROM {t_tec}
          WHERE id_clube = {cid}
          GROUP BY id_jogo
        )
        SELECT
          j.id_jogo,
          CAST(j.data_partida AS VARCHAR) AS data_partida,
          j.timestamp_inicio,
          j.id_campeonato,
          j.campeonato,
          j.pais,
          COALESCE(j.divisao, 1) AS divisao,
          j.temporada,
          j.fase_rodada,
          j.id_mandante, j.mandante, j.gols_mandante, j.gols_mandante_1t, j.gols_mandante_2t, j.formacao_mandante,
          j.id_visitante, j.visitante, j.gols_visitante, j.gols_visitante_1t, j.gols_visitante_2t, j.formacao_visitante,
          CASE WHEN j.id_mandante = {cid} THEN 'Casa' ELSE 'Fora' END AS mando,
          tc.id_tecnico,
          tc.nome_tecnico,
          ec.rating,
          ec.posse_bola_pct,
          ec.xg,
          ec.xgot,
          ec_adv.xg AS xg_contra,
          ec_adv.xgot AS xgot_contra,
          ec.total_finalizacoes,
          ec.finalizacoes_no_gol,
          ec.finalizacoes_fora,
          ec.finalizacoes_bloqueadas,
          ec.bolas_na_trave,
          ec.finalizacoes_dentro_area,
          ec.finalizacoes_fora_area,
          ec.grandes_chances_criadas,
          ec.grandes_chances_convertidas,
          ec.grandes_chances_perdidas,
          ec.escanteios,
          ec.entradas_terco_final,
          ec.toques_area_adversaria,
          ec.passes_terco_final_certos,
          ec.total_passes_terco_final,
          ec.passes_profundidade_certos,
          ec.total_passes,
          ec.passes_certos,
          ec.bolas_longas_certas,
          ec.total_bolas_longas,
          ec.cruzamentos_certos,
          ec.total_cruzamentos,
          ec.dribles_certos,
          ec.total_dribles,
          ec.faltas_sofridas_terco_final,
          ec.impedimentos,
          ec.desarmado,
          ec.arremessos_laterais,
          ec.faltas_cometidas,
          ec.tiros_livres,
          ec.cartoes_amarelos,
          ec.cartoes_vermelhos,
          ec.duelos_ganhos_pct,
          ec.duelos_terrestres_ganhos,
          ec.total_duelos_terrestres,
          ec.duelos_aereos_ganhos,
          ec.total_duelos_aereos,
          ec.desarmes,
          ec.desarmes_ganhos,
          ec.desarmes_ganhos_pct,
          ec.interceptacoes,
          ec.recuperacoes_bola,
          ec.cortes,
          ec.erros_finalizacao,
          ec.erros_gol,
          ec.defesas_goleiro,
          ec.grandes_defesas,
          ec.gols_evitados,
          ec.penaltis_defendidos,
          ec.saidas_alto_seguras,
          ec.socos_bola,
          ec.tiros_de_meta,
          ec.distancia_percorrida_km,
          ec.sprints,
          ec.meters_covered_high_speed_running,
          ec.meters_covered_sprinting,
          ec.top_speed,
          ec_adv.total_finalizacoes AS finalizacoes_contra,
          ec_adv.finalizacoes_no_gol AS finalizacoes_gol_contra,
          ec_adv.grandes_chances_criadas AS grandes_chances_contra,
          ec_adv.passes_certos AS passes_adv,
          ec_adv.passes_terco_final_certos AS ptf_adv,
          ec_adv.distancia_percorrida_km AS km_adv,
          ec_adv.sprints AS sprints_adv
        FROM {t_j} j
        LEFT JOIN {t_ec} ec
          ON ec.id_jogo = j.id_jogo AND ec.id_clube = {cid} AND ec.periodo = 'Completo'
        LEFT JOIN {t_ec} ec_adv
          ON ec_adv.id_jogo = j.id_jogo AND ec_adv.id_clube <> {cid} AND ec_adv.periodo = 'Completo'
        LEFT JOIN tec_cl tc ON tc.id_jogo = j.id_jogo
        WHERE j.id_mandante = {cid} OR j.id_visitante = {cid}
        ORDER BY j.data_partida ASC, j.timestamp_inicio ASC, j.id_jogo ASC
    """
    return db.query(sql, cache_key=f"cl_partidas_full_v1_{id_clube}")


def _obter_periodos_1t_2t(
    id_clube: int,
    temp_ativa: str | None,
    filtro_temp: str,
    lim_sql: str,
    lim_tag: str,
) -> list[dict[str, Any]]:
    """Agrega estatísticas de 1º Tempo vs 2º Tempo (pró e contra)."""
    cid = db.sql_int(id_clube)
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")

    sql = f"""
        WITH jogos_cl AS (
          SELECT
            j.id_jogo,
            CASE WHEN j.id_mandante = {cid} THEN j.gols_mandante_1t ELSE j.gols_visitante_1t END AS gp_1t,
            CASE WHEN j.id_mandante = {cid} THEN j.gols_visitante_1t ELSE j.gols_mandante_1t END AS gc_1t,
            CASE WHEN j.id_mandante = {cid} THEN j.gols_mandante_2t ELSE j.gols_visitante_2t END AS gp_2t,
            CASE WHEN j.id_mandante = {cid} THEN j.gols_visitante_2t ELSE j.gols_mandante_2t END AS gc_2t
          FROM {t_j} j
          WHERE (j.id_mandante = {cid} OR j.id_visitante = {cid}){filtro_temp}{lim_sql}
        )
        SELECT
          ec.periodo,
          COUNT(*) AS jogos,
          SUM(CASE WHEN ec.periodo = '1' THEN COALESCE(jc.gp_1t, 0) ELSE COALESCE(jc.gp_2t, 0) END) AS gols_pro,
          SUM(CASE WHEN ec.periodo = '1' THEN COALESCE(jc.gc_1t, 0) ELSE COALESCE(jc.gc_2t, 0) END) AS gols_contra,
          ROUND(AVG(ec.posse_bola_pct), 1) AS posse_media,
          COUNT(ec.xg) AS jogos_xg,
          ROUND(SUM(COALESCE(ec.xg, 0)), 2) AS xg_pro,
          ROUND(AVG(ec.xg), 2) AS xg_pro_jogo,
          ROUND(SUM(COALESCE(ec_adv.xg, 0)), 2) AS xg_contra,
          ROUND(AVG(ec_adv.xg), 2) AS xg_contra_jogo,
          ROUND(AVG(ec.total_finalizacoes), 2) AS finalizacoes_jogo,
          ROUND(AVG(ec.finalizacoes_no_gol), 2) AS finalizacoes_gol_jogo,
          ROUND(AVG(ec_adv.total_finalizacoes), 2) AS finalizacoes_contra_jogo,
          ROUND(AVG(ec.grandes_chances_criadas), 2) AS grandes_chances_jogo,
          ROUND(AVG(ec.passes_certos), 1) AS passes_certos_jogo,
          ROUND(AVG(ec.desarmes), 2) AS desarmes_jogo,
          ROUND(AVG(ec.escanteios), 2) AS escanteios_jogo
        FROM jogos_cl jc
        JOIN {t_ec} ec ON ec.id_jogo = jc.id_jogo AND ec.id_clube = {cid} AND ec.periodo IN ('1', '2')
        LEFT JOIN {t_ec} ec_adv ON ec_adv.id_jogo = jc.id_jogo AND ec_adv.id_clube <> {cid} AND ec_adv.periodo = ec.periodo
        GROUP BY ec.periodo
        ORDER BY ec.periodo ASC
    """
    return db.query(sql, cache_key=f"cl_periodos_v1_{id_clube}_{temp_ativa}{lim_tag}")


def _obter_finalizacoes_analise(
    id_clube: int,
    temp_ativa: str | None,
    filtro_temp: str,
    lim_sql: str,
    lim_tag: str,
    mapas: dict[str, dict[int, str]],
) -> dict[str, Any]:
    """Explora `finalizacoes` (pró e contra) em 1 única query leve para timing 15-min, origens, faixas de xG, corpo, região no gol e shotmap."""
    cid = db.sql_int(id_clube)
    t_j = db.tbl("jogos")
    t_fin = db.tbl("finalizacoes")

    sql_fins = f"""
        WITH jogos_cl AS (
          SELECT j.id_jogo
          FROM {t_j} j
          WHERE (j.id_mandante = {cid} OR j.id_visitante = {cid}){filtro_temp}{lim_sql}
        )
        SELECT
          f.id_jogo, f.id_clube, f.id_jogador, f.nome_jogador,
          CAST(f.data_partida AS VARCHAR) AS data_partida,
          f.minuto, f.desfecho, f.tipo_gol, f.situacao,
          f.parte_do_corpo, f.regiao_no_gol,
          f.xg, f.xgot, f.coord_jogador_x, f.coord_jogador_y
        FROM {t_fin} f
        JOIN jogos_cl jc ON jc.id_jogo = f.id_jogo
        WHERE COALESCE(f.situacao, '') <> 'Disputa de pênaltis'
          AND COALESCE(f.tipo_gol, '') <> 'Gol contra'
        ORDER BY f.data_partida DESC, f.id_jogo DESC, f.minuto DESC
    """
    rows = db.query(sql_fins, cache_key=f"cl_fin_all_v2_{id_clube}_{temp_ativa}{lim_tag}")

    faixas_ordem = ["0–15'", "16–30'", "31–45+'", "46–60'", "61–75'", "76–90+'"]
    fm_map: dict[str, dict[str, Any]] = {
        fx: {
            "faixa": fx,
            "chutes_pro": 0, "gols_pro": 0, "gols_xg_pro": 0, "xg_pro": 0.0,
            "chutes_contra": 0, "gols_contra": 0, "gols_xg_contra": 0, "xg_contra": 0.0,
        }
        for fx in faixas_ordem
    }

    sit_ordem = ["Bola Rolando", "Contra-ataque", "Escanteio", "Falta / Bola Parada", "Lateral", "Pênalti"]
    sit_map: dict[str, dict[str, Any]] = {
        g: {
            "grupo": g,
            "chutes_pro": 0, "gols_pro": 0, "gols_xg_pro": 0, "xg_pro": 0.0, "xgot_pro": 0.0, "conv_xg_pro_pct": None,
            "chutes_contra": 0, "gols_contra": 0, "gols_xg_contra": 0, "xg_contra": 0.0, "xgot_contra": 0.0, "conv_xg_contra_pct": None,
        }
        for g in sit_ordem
    }

    fxg_ordem = ["Baixa (< 0,05)", "Média (0,05–0,15)", "Alta (0,15–0,30)", "Grande Chance (≥ 0,30)"]
    fxg_map: dict[str, dict[str, Any]] = {
        fx: {
            "faixa": fx,
            "chutes_pro": 0, "gols_pro": 0, "xg_pro": 0.0, "conv_pro_pct": None,
            "chutes_contra": 0, "gols_contra": 0, "xg_contra": 0.0, "conv_contra_pct": None,
        }
        for fx in fxg_ordem
    }

    tot_fin_pro = {
        "chutes": 0, "gols": 0, "gols_com_xg": 0, "xg": 0.0,
        "npxg": 0.0, "npg": 0, "npg_com_xg": 0,
        "pen_xg": 0.0, "pen_gols": 0,
        "bp_xg": 0.0, "bp_gols": 0, "br_xg": 0.0, "br_gols": 0, "ca_xg": 0.0, "ca_gols": 0,
    }
    tot_fin_contra = {
        "chutes": 0, "gols": 0, "gols_com_xg": 0, "xg": 0.0,
        "npxg": 0.0, "npg": 0, "npg_com_xg": 0, "bp_xg": 0.0, "bp_gols": 0,
    }

    desfecho_pro_m: dict[str, dict[str, Any]] = {}
    corpo_pro_m: dict[str, dict[str, Any]] = {}
    corpo_contra_m: dict[str, dict[str, Any]] = {}
    regiao_pro_m: dict[str, dict[str, Any]] = {}
    shotmap: list[dict[str, Any]] = []

    def _add_dim(mp: dict[str, dict[str, Any]], lbl: str, eh_gol: bool, xg_val: float) -> None:
        ent = mp.get(lbl)
        if ent is None:
            ent = {"label": lbl, "total": 0, "gols": 0, "xg": 0.0}
            mp[lbl] = ent
        ent["total"] += 1
        if eh_gol:
            ent["gols"] += 1
        ent["xg"] += xg_val

    for r in rows:
        eh_pro = (r.get("id_clube") is not None and int(r["id_clube"]) == int(id_clube))
        suf = "pro" if eh_pro else "contra"
        desf = r.get("desfecho") or "Outro"
        eh_gol = (desf == "Gol")
        tem_xg = (r.get("xg") is not None)
        xg_v = float(r["xg"]) if tem_xg else 0.0
        xgot_v = float(r["xgot"]) if r.get("xgot") is not None else 0.0

        # 1. Faixa de minuto
        minuto = r.get("minuto")
        if minuto is not None:
            m_i = int(minuto)
            fx_m = (
                "0–15'" if m_i <= 15 else
                "16–30'" if m_i <= 30 else
                "31–45+'" if m_i <= 45 else
                "46–60'" if m_i <= 60 else
                "61–75'" if m_i <= 75 else
                "76–90+'"
            )
            fm = fm_map[fx_m]
            fm[f"chutes_{suf}"] += 1
            if eh_gol:
                fm[f"gols_{suf}"] += 1
                if tem_xg:
                    fm[f"gols_xg_{suf}"] += 1
            fm[f"xg_{suf}"] += xg_v

        # 2. Situação / origem
        sit_raw = r.get("situacao") or ""
        if sit_raw in ("Com assistência", "Jogada normal"):
            grupo = "Bola Rolando"
        elif sit_raw == "Contra-ataque":
            grupo = "Contra-ataque"
        elif sit_raw == "Escanteio":
            grupo = "Escanteio"
        elif sit_raw in ("Bola parada", "Cobrança de falta"):
            grupo = "Falta / Bola Parada"
        elif sit_raw == "Cobrança de lateral":
            grupo = "Lateral"
        elif sit_raw == "Pênalti":
            grupo = "Pênalti"
        else:
            grupo = "Outras"

        if grupo in sit_map:
            sm = sit_map[grupo]
            sm[f"chutes_{suf}"] += 1
            if eh_gol:
                sm[f"gols_{suf}"] += 1
                if tem_xg:
                    sm[f"gols_xg_{suf}"] += 1
            sm[f"xg_{suf}"] += xg_v
            sm[f"xgot_{suf}"] += xgot_v

        if eh_pro:
            tot_fin_pro["chutes"] += 1
            if eh_gol:
                tot_fin_pro["gols"] += 1
                if tem_xg:
                    tot_fin_pro["gols_com_xg"] += 1
            tot_fin_pro["xg"] += xg_v
            if grupo == "Pênalti":
                tot_fin_pro["pen_xg"] += xg_v
                if eh_gol:
                    tot_fin_pro["pen_gols"] += 1
            else:
                tot_fin_pro["npxg"] += xg_v
                if eh_gol:
                    tot_fin_pro["npg"] += 1
                    if tem_xg:
                        tot_fin_pro["npg_com_xg"] += 1
            if grupo in ("Escanteio", "Falta / Bola Parada", "Lateral"):
                tot_fin_pro["bp_xg"] += xg_v
                if eh_gol:
                    tot_fin_pro["bp_gols"] += 1
            elif grupo == "Bola Rolando":
                tot_fin_pro["br_xg"] += xg_v
                if eh_gol:
                    tot_fin_pro["br_gols"] += 1
            elif grupo == "Contra-ataque":
                tot_fin_pro["ca_xg"] += xg_v
                if eh_gol:
                    tot_fin_pro["ca_gols"] += 1
        else:
            tot_fin_contra["chutes"] += 1
            if eh_gol:
                tot_fin_contra["gols"] += 1
                if tem_xg:
                    tot_fin_contra["gols_com_xg"] += 1
            tot_fin_contra["xg"] += xg_v
            if grupo != "Pênalti":
                tot_fin_contra["npxg"] += xg_v
                if eh_gol:
                    tot_fin_contra["npg"] += 1
                    if tem_xg:
                        tot_fin_contra["npg_com_xg"] += 1
            if grupo in ("Escanteio", "Falta / Bola Parada", "Lateral"):
                tot_fin_contra["bp_xg"] += xg_v
                if eh_gol:
                    tot_fin_contra["bp_gols"] += 1

        # 3. Faixa de qualidade xG
        if tem_xg:
            fx_x = (
                "Baixa (< 0,05)" if xg_v < 0.05 else
                "Média (0,05–0,15)" if xg_v < 0.15 else
                "Alta (0,15–0,30)" if xg_v < 0.30 else
                "Grande Chance (≥ 0,30)"
            )
            fxm = fxg_map[fx_x]
            fxm[f"chutes_{suf}"] += 1
            if eh_gol:
                fxm[f"gols_{suf}"] += 1
            fxm[f"xg_{suf}"] += xg_v

        # 4. Breakdowns
        if eh_pro:
            _add_dim(desfecho_pro_m, desf, eh_gol, xg_v)
            if r.get("parte_do_corpo"):
                _add_dim(corpo_pro_m, r["parte_do_corpo"], eh_gol, xg_v)
            if r.get("regiao_no_gol"):
                _add_dim(regiao_pro_m, r["regiao_no_gol"], eh_gol, xg_v)
            if len(shotmap) < 450 and r.get("coord_jogador_x") is not None and r.get("coord_jogador_y") is not None:
                jid = r.get("id_jogador")
                nome_j = mapas["jogadores"].get(int(jid), r.get("nome_jogador")) if jid is not None else r.get("nome_jogador")
                shotmap.append({
                    "id_jogo": r.get("id_jogo"),
                    "data_partida": r.get("data_partida"),
                    "nome_jogador": nome_j,
                    "minuto": r.get("minuto"),
                    "desfecho": desf,
                    "situacao": r.get("situacao"),
                    "parte_do_corpo": r.get("parte_do_corpo"),
                    "regiao_no_gol": r.get("regiao_no_gol"),
                    "xg": round(xg_v, 3),
                    "xgot": round(xgot_v, 3),
                    "coord_jogador_x": r.get("coord_jogador_x"),
                    "coord_jogador_y": r.get("coord_jogador_y"),
                })
        else:
            if r.get("parte_do_corpo"):
                _add_dim(corpo_contra_m, r["parte_do_corpo"], eh_gol, xg_v)

    for fx in faixas_ordem:
        fm_map[fx]["xg_pro"] = round(fm_map[fx]["xg_pro"], 2)
        fm_map[fx]["xg_contra"] = round(fm_map[fx]["xg_contra"], 2)

    por_situacao = []
    for g in sit_ordem:
        sm = sit_map[g]
        if sm["chutes_pro"] == 0 and sm["chutes_contra"] == 0:
            continue
        sm["xg_pro"] = round(sm["xg_pro"], 2)
        sm["xgot_pro"] = round(sm["xgot_pro"], 2)
        sm["xg_contra"] = round(sm["xg_contra"], 2)
        sm["xgot_contra"] = round(sm["xgot_contra"], 2)
        sm["conv_xg_pro_pct"] = round(sm["gols_xg_pro"] / sm["xg_pro"] * 100.0, 1) if sm["xg_pro"] >= 0.4 else None
        sm["conv_xg_contra_pct"] = round(sm["gols_xg_contra"] / sm["xg_contra"] * 100.0, 1) if sm["xg_contra"] >= 0.4 else None
        por_situacao.append(sm)

    for fx in fxg_ordem:
        fxm = fxg_map[fx]
        fxm["xg_pro"] = round(fxm["xg_pro"], 2)
        fxm["xg_contra"] = round(fxm["xg_contra"], 2)
        fxm["conv_pro_pct"] = round(fxm["gols_pro"] / fxm["chutes_pro"] * 100.0, 1) if fxm["chutes_pro"] > 0 else None
        fxm["conv_contra_pct"] = round(fxm["gols_contra"] / fxm["chutes_contra"] * 100.0, 1) if fxm["chutes_contra"] > 0 else None

    def _close_dim(mp: dict[str, dict[str, Any]], limit: int | None = None) -> list[dict[str, Any]]:
        out = [{**v, "xg": round(v["xg"], 2)} for v in mp.values()]
        out.sort(key=lambda x: x["total"], reverse=True)
        return out[:limit] if limit else out

    return {
        "totais_pro": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in tot_fin_pro.items()},
        "totais_contra": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in tot_fin_contra.items()},
        "por_faixa_minuto": [fm_map[fx] for fx in faixas_ordem],
        "por_situacao": por_situacao,
        "por_faixa_xg": [fxg_map[fx] for fx in fxg_ordem],
        "por_desfecho": _close_dim(desfecho_pro_m),
        "por_parte_corpo": _close_dim(corpo_pro_m),
        "por_parte_corpo_contra": _close_dim(corpo_contra_m),
        "por_regiao_gol": _close_dim(regiao_pro_m, limit=10),
        "shotmap": shotmap,
    }


def _obter_fisico_zonas_clube(
    id_clube: int,
    temp_ativa: str | None,
    filtro_temp: str,
    lim_sql: str,
    lim_tag: str,
    mapas: dict[str, dict[int, str]],
) -> dict[str, Any]:
    """Zonas de velocidade coletivas e atletas mais rápidos do clube a partir de `estatisticas_jogadores`."""
    cid = db.sql_int(id_clube)
    t_j = db.tbl("jogos")
    t_ej = db.tbl("estatisticas_jogadores")

    cte = f"""
        WITH jogos_cl AS (
          SELECT j.id_jogo
          FROM {t_j} j
          WHERE (j.id_mandante = {cid} OR j.id_visitante = {cid}){filtro_temp}{lim_sql}
        )
    """

    sql_zonas = cte + f"""
        SELECT
          COUNT(DISTINCT ej.id_jogo) FILTER (WHERE ej.distancia_percorrida_km > 0) AS jogos_com_zonas,
          ROUND(SUM(COALESCE(ej.distancia_caminhando_km, 0)), 2) AS walk_km,
          ROUND(SUM(COALESCE(ej.distancia_trotando_km, 0)), 2) AS jog_km,
          ROUND(SUM(COALESCE(ej.distancia_correndo_km, 0)), 2) AS run_km,
          ROUND(SUM(COALESCE(ej.distancia_alta_velocidade_km, 0)), 2) AS hsr_km,
          ROUND(SUM(COALESCE(ej.distancia_sprint_km, 0)), 2) AS sprint_km,
          SUM(COALESCE(ej.corridas_alta_intensidade, 0)) AS hi_runs,
          ROUND(MAX(ej.velocidade_maxima_kmh), 1) AS vel_max_kmh,
          ROUND(AVG(CASE WHEN ej.velocidade_media_kmh > 0 THEN ej.velocidade_media_kmh ELSE NULL END), 1) AS vel_media_kmh
        FROM {t_ej} ej
        JOIN jogos_cl jc ON jc.id_jogo = ej.id_jogo
        WHERE ej.id_clube = {cid} AND COALESCE(ej.minutos_jogados, 0) > 0
    """

    sql_vel = cte + f"""
        SELECT
          ej.id_jogador,
          ANY_VALUE(ej.nome_jogador) AS nome_jogador,
          ROUND(MAX(ej.velocidade_maxima_kmh), 1) AS vel_max_kmh,
          ROUND(SUM(COALESCE(ej.distancia_percorrida_km, 0)) * 90.0 / NULLIF(SUM(CASE WHEN ej.distancia_percorrida_km > 0 THEN ej.minutos_jogados ELSE 0 END), 0), 2) AS km_p90,
          ROUND(SUM(COALESCE(ej.sprints, 0)) * 90.0 / NULLIF(SUM(CASE WHEN ej.sprints IS NOT NULL THEN ej.minutos_jogados ELSE 0 END), 0), 1) AS sprints_p90
        FROM {t_ej} ej
        JOIN jogos_cl jc ON jc.id_jogo = ej.id_jogo
        WHERE ej.id_clube = {cid} AND ej.velocidade_maxima_kmh IS NOT NULL AND ej.velocidade_maxima_kmh > 20
        GROUP BY ej.id_jogador
        ORDER BY vel_max_kmh DESC
        LIMIT 6
    """

    par = db.run_parallel({
        "zonas": lambda: db.query(sql_zonas, cache_key=f"cl_fis_zonas_v1_{id_clube}_{temp_ativa}{lim_tag}"),
        "vel": lambda: db.query(sql_vel, cache_key=f"cl_fis_vel_v1_{id_clube}_{temp_ativa}{lim_tag}"),
    })

    z = par["zonas"][0] if par["zonas"] else {}
    j_z = int(_num(z.get("jogos_com_zonas")))
    walk = _num(z.get("walk_km"))
    jog = _num(z.get("jog_km"))
    run = _num(z.get("run_km"))
    hsr = _num(z.get("hsr_km"))
    spr = _num(z.get("sprint_km"))
    tot_z = walk + jog + run + hsr + spr

    zonas_lista = []
    if tot_z > 0 and j_z > 0:
        for nome, val in (
            ("Caminhando", walk),
            ("Trotando", jog),
            ("Correndo", run),
            ("Alta Velocidade (HSR)", hsr),
            ("Sprint", spr),
        ):
            if val <= 0:
                continue
            zonas_lista.append({
                "zona": nome,
                "km_jogo": round(val / j_z, 2),
                "km_total": round(val, 1),
                "pct": round(val / tot_z * 100.0, 1),
            })

    velocistas = []
    for r in par["vel"]:
        jid = r.get("id_jogador")
        nome_j = mapas["jogadores"].get(int(jid), r.get("nome_jogador")) if jid is not None else r.get("nome_jogador")
        velocistas.append({
            "id_jogador": jid,
            "nome_jogador": nome_j,
            "url_foto": db.img_jogador(jid),
            "vel_max_kmh": r.get("vel_max_kmh"),
            "km_p90": r.get("km_p90"),
            "sprints_p90": r.get("sprints_p90"),
        })

    return {
        "jogos_com_zonas": j_z,
        "zonas": zonas_lista,
        "hi_runs_jogo": round(_num(z.get("hi_runs")) / j_z, 1) if j_z > 0 and _num(z.get("hi_runs")) > 0 else None,
        "vel_max_kmh": z.get("vel_max_kmh"),
        "vel_media_kmh": z.get("vel_media_kmh"),
        "top_velocistas": velocistas,
    }


def _novo_bucket() -> dict[str, Any]:
    return {
        "jogos": 0, "jogos_placar": 0,
        "vitorias": 0, "empates": 0, "derrotas": 0,
        "gols_pro": 0, "gols_contra": 0,
        "clean_sheets": 0, "clean_goals": 0,
        "jogos_xg": 0, "gp_com_xg": 0, "xg_pro": 0.0,
        "jogos_xga": 0, "gc_com_xga": 0, "xg_contra": 0.0,
        "jogos_xpts": 0, "pts_com_xg": 0, "xpts_total": 0.0,
        "rat_sum": 0.0, "rat_n": 0,
        "posse_sum": 0.0, "posse_n": 0,
        "km_sum": 0.0, "km_n": 0,
        "fin_sum": 0.0, "fin_n": 0,
    }


def _add_bucket(b: dict[str, Any], gp: int | None, gc: int | None, r: dict[str, Any]) -> None:
    b["jogos"] += 1
    pts = None
    if gp is not None and gc is not None:
        b["jogos_placar"] += 1
        b["gols_pro"] += gp
        b["gols_contra"] += gc
        if gp > gc:
            b["vitorias"] += 1
            pts = 3
        elif gp == gc:
            b["empates"] += 1
            pts = 1
        else:
            b["derrotas"] += 1
            pts = 0
        if gc == 0:
            b["clean_sheets"] += 1
        if gp == 0:
            b["clean_goals"] += 1

    xg = r.get("xg")
    xga = r.get("xg_contra")
    if xg is not None:
        b["jogos_xg"] += 1
        b["xg_pro"] += float(xg)
        if gp is not None:
            b["gp_com_xg"] += gp
    if xga is not None:
        b["jogos_xga"] += 1
        b["xg_contra"] += float(xga)
        if gc is not None:
            b["gc_com_xga"] += gc
    if xg is not None and xga is not None and pts is not None:
        b["jogos_xpts"] += 1
        b["pts_com_xg"] += pts
        b["xpts_total"] += 3.0 / (1.0 + math.exp(-1.25 * (float(xg) - float(xga))))

    if r.get("rating") is not None:
        b["rat_sum"] += float(r["rating"])
        b["rat_n"] += 1
    if r.get("posse_bola_pct") is not None:
        b["posse_sum"] += float(r["posse_bola_pct"])
        b["posse_n"] += 1
    if r.get("distancia_percorrida_km") is not None and float(r["distancia_percorrida_km"]) > 40:
        b["km_sum"] += float(r["distancia_percorrida_km"])
        b["km_n"] += 1
    if r.get("total_finalizacoes") is not None:
        b["fin_sum"] += float(r["total_finalizacoes"])
        b["fin_n"] += 1


def _fechar_bucket(b: dict[str, Any]) -> dict[str, Any]:
    jp = b["jogos_placar"]
    pts = b["vitorias"] * 3 + b["empates"]
    jxg = b["jogos_xg"]
    jxga = b["jogos_xga"]
    jxpts = b["jogos_xpts"]
    xg_p = b["xg_pro"]
    xg_c = b["xg_contra"]
    xg_aprov = (b["gp_com_xg"] / xg_p * 100.0) if (jxg >= 1 and xg_p >= 0.5) else None
    xg_diff = (b["gp_com_xg"] - xg_p) if jxg >= 1 else None
    xg_def_diff = (xg_c - b["gc_com_xga"]) if jxga >= 1 else None
    return {
        "jogos": b["jogos"],
        "vitorias": b["vitorias"],
        "empates": b["empates"],
        "derrotas": b["derrotas"],
        "pontos": pts,
        "ppg": _r(pts / jp, 2) if jp else None,
        "aproveitamento_pct": _r(pts * 100.0 / (jp * 3), 1) if jp else None,
        "gols_pro": b["gols_pro"],
        "gols_contra": b["gols_contra"],
        "saldo_gols": b["gols_pro"] - b["gols_contra"],
        "gols_pro_jogo": _r(b["gols_pro"] / jp, 2) if jp else None,
        "gols_contra_jogo": _r(b["gols_contra"] / jp, 2) if jp else None,
        "clean_sheets": b["clean_sheets"],
        "clean_sheets_pct": _r(b["clean_sheets"] * 100.0 / jp, 1) if jp else None,
        "clean_goals": b["clean_goals"],
        "clean_goals_pct": _r(b["clean_goals"] * 100.0 / jp, 1) if jp else None,
        "jogos_xg": jxg,
        "xg_pro": _r(xg_p, 2) if jxg else None,
        "xg_pro_jogo": _r(xg_p / jxg, 2) if jxg else None,
        "xg_contra": _r(xg_c, 2) if jxga else None,
        "xg_contra_jogo": _r(xg_c / jxga, 2) if jxga else None,
        "xg_saldo_jogo": _r((xg_p / jxg) - (xg_c / jxga), 2) if (jxg and jxga) else None,
        "xg_diff": _r(xg_diff, 2),
        "xg_aproveitamento_pct": _r(xg_aprov, 1),
        "xg_def_diff": _r(xg_def_diff, 2),
        "xpts_jogo": _r(b["xpts_total"] / jxpts, 2) if jxpts else None,
        "xpts_diff": _r(b["pts_com_xg"] - b["xpts_total"], 1) if jxpts else None,
        "rating": _r(b["rat_sum"] / b["rat_n"], 2) if b["rat_n"] else None,
        "posse_media": _r(b["posse_sum"] / b["posse_n"], 1) if b["posse_n"] else None,
        "km_jogo": _r(b["km_sum"] / b["km_n"], 1) if b["km_n"] else None,
        "finalizacoes_jogo": _r(b["fin_sum"] / b["fin_n"], 1) if b["fin_n"] else None,
    }


def construir_analise_clube(
    *,
    id_clube: int,
    temp_ativa: str | None,
    todas_temps: bool,
    filtro_temp: str,
    limite_jogos: int | None,
    lim_sql: str,
    lim_tag: str,
    mapas: dict[str, dict[int, str]],
    elenco_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Constrói o pacote analítico completo de desempenho do clube."""
    par = db.run_parallel({
        "partidas_all": lambda: _obter_partidas_clube_raw(id_clube),
        "periodos": lambda: _obter_periodos_1t_2t(id_clube, temp_ativa, filtro_temp, lim_sql, lim_tag),
        "finalizacoes": lambda: _obter_finalizacoes_analise(id_clube, temp_ativa, filtro_temp, lim_sql, lim_tag, mapas),
        "fisico_zonas": lambda: _obter_fisico_zonas_clube(id_clube, temp_ativa, filtro_temp, lim_sql, lim_tag, mapas),
    })

    partidas_all = par["partidas_all"] or []
    periodos_rows = par["periodos"] or []
    fin_analise = par["finalizacoes"]
    fis_zonas = par["fisico_zonas"]

    # 1. Série multi-temporada (sempre sobre TODAS as temporadas para mostrar evolução histórica do clube)
    por_temp_map: dict[str, dict[str, Any]] = {}
    for r in partidas_all:
        tp = r.get("temporada")
        if not tp:
            continue
        eh_casa = (r.get("mando") == "Casa")
        gm, gv = r.get("gols_mandante"), r.get("gols_visitante")
        gp = int(gm) if (eh_casa and gm is not None) else (int(gv) if (not eh_casa and gv is not None) else None)
        gc = int(gv) if (eh_casa and gv is not None) else (int(gm) if (not eh_casa and gm is not None) else None)
        tb = por_temp_map.setdefault(tp, _novo_bucket())
        _add_bucket(tb, gp, gc, r)

    por_temporada = []
    for tp in sorted(por_temp_map.keys()):
        item = _fechar_bucket(por_temp_map[tp])
        item["temporada"] = tp
        por_temporada.append(item)

    # 2. Filtra partidas para o recorte ativo (temporada + limite_jogos)
    if todas_temps or not temp_ativa:
        rows_f = list(partidas_all)
    else:
        rows_f = [r for r in partidas_all if r.get("temporada") == temp_ativa]
    if limite_jogos and limite_jogos > 0:
        rows_f = rows_f[:limite_jogos]

    # 3. Agregações detalhadas sobre o recorte ativo
    total_b = _novo_bucket()
    mando_map: dict[str, dict[str, Any]] = {"Casa": _novo_bucket(), "Fora": _novo_bucket()}
    form_map: dict[str, dict[str, Any]] = {}
    comp_map: dict[tuple[Any, str], dict[str, Any]] = {}

    ec_sums: dict[str, float] = {c: 0.0 for c in _EC_COLS}
    ec_cnts: dict[str, int] = {c: 0 for c in _EC_COLS}
    max_top_speed: float | None = None

    # Acumuladores especiais de analista
    sum_xgot_diff = 0.0
    n_xgot_diff = 0
    sum_fin_xg = 0.0
    sum_ptf_pro = 0.0
    sum_ptf_tot = 0.0
    sum_passes_adv = 0.0
    sum_def_ppda = 0.0
    jogos_2_mais_pro = 0
    jogos_2_mais_contra = 0
    jogos_abriu_1t_venceu = 0
    jogos_abriu_1t = 0
    viradas_2t = 0
    jogos_atras_1t = 0
    ratings_list: list[float] = []

    # Físico vs Resultado
    fis_comp = {
        "correu_mais": {"n": 0, "v": 0, "e": 0, "d": 0, "pts": 0},
        "correu_menos": {"n": 0, "v": 0, "e": 0, "d": 0, "pts": 0},
        "mais_sprints": {"n": 0, "v": 0, "e": 0, "d": 0, "pts": 0},
        "menos_sprints": {"n": 0, "v": 0, "e": 0, "d": 0, "pts": 0},
    }

    # Série jogo a jogo (cronológica) com acumulados e média móvel de 5 jogos
    curva_jogos: list[dict[str, Any]] = []
    acum_g = 0
    acum_xg = 0.0
    acum_gc = 0
    acum_xga = 0.0
    acum_pts = 0
    acum_xpts = 0.0
    xg_window: list[float] = []
    xga_window: list[float] = []

    for r in rows_f:
        eh_casa = (r.get("mando") == "Casa")
        gm, gv = r.get("gols_mandante"), r.get("gols_visitante")
        gp = int(gm) if (eh_casa and gm is not None) else (int(gv) if (not eh_casa and gv is not None) else None)
        gc = int(gv) if (eh_casa and gv is not None) else (int(gm) if (not eh_casa and gm is not None) else None)
        gp1 = r.get("gols_mandante_1t") if eh_casa else r.get("gols_visitante_1t")
        gc1 = r.get("gols_visitante_1t") if eh_casa else r.get("gols_mandante_1t")

        _add_bucket(total_b, gp, gc, r)
        _add_bucket(mando_map["Casa" if eh_casa else "Fora"], gp, gc, r)

        form = ((r.get("formacao_mandante") if eh_casa else r.get("formacao_visitante")) or "").strip()
        if form:
            fb = form_map.setdefault(form, _novo_bucket())
            _add_bucket(fb, gp, gc, r)

        ckey = (r.get("id_campeonato"), r.get("campeonato") or "Outras")
        cb = comp_map.get(ckey)
        if cb is None:
            cb = _novo_bucket()
            cb["id_campeonato"] = r.get("id_campeonato")
            cb["campeonato"] = r.get("campeonato") or "Outras"
            cb["url_liga"] = db.img_liga(r.get("id_campeonato"))
            comp_map[ckey] = cb
        _add_bucket(cb, gp, gc, r)

        if gp is not None and gc is not None:
            if gp >= 2:
                jogos_2_mais_pro += 1
            if gc >= 2:
                jogos_2_mais_contra += 1
            if gp1 is not None and gc1 is not None:
                if int(gp1) > int(gc1):
                    jogos_abriu_1t += 1
                    if gp > gc:
                        jogos_abriu_1t_venceu += 1
                elif int(gp1) < int(gc1):
                    jogos_atras_1t += 1
                    if gp >= gc:
                        viradas_2t += 1

        if r.get("rating") is not None:
            ratings_list.append(float(r["rating"]))

        for col in _EC_COLS:
            val = r.get(col)
            if val is not None:
                fv = float(val)
                if col == "distancia_percorrida_km" and fv <= 40:
                    continue
                ec_sums[col] += fv
                ec_cnts[col] += 1
                if col == "top_speed" and (max_top_speed is None or fv > max_top_speed):
                    max_top_speed = fv

        xg_v = r.get("xg")
        xga_v = r.get("xg_contra")
        xgot_v = r.get("xgot")
        if xg_v is not None and xgot_v is not None:
            sum_xgot_diff += float(xgot_v) - float(xg_v)
            n_xgot_diff += 1
        if xg_v is not None and r.get("total_finalizacoes") is not None:
            sum_fin_xg += float(r["total_finalizacoes"])

        if r.get("passes_terco_final_certos") is not None and r.get("ptf_adv") is not None:
            sum_ptf_pro += float(r["passes_terco_final_certos"])
            sum_ptf_tot += float(r["passes_terco_final_certos"]) + float(r["ptf_adv"])

        if r.get("passes_adv") is not None:
            sum_passes_adv += float(r["passes_adv"])
            sum_def_ppda += _num(r.get("desarmes")) + _num(r.get("interceptacoes")) + _num(r.get("faltas_cometidas"))

        # Físico vs Resultado
        km_p = _num(r.get("distancia_percorrida_km"))
        km_a = _num(r.get("km_adv"))
        sp_p = _num(r.get("sprints"))
        sp_a = _num(r.get("sprints_adv"))
        if gp is not None and gc is not None:
            pts_j = 3 if gp > gc else (1 if gp == gc else 0)
            res_k = "v" if gp > gc else ("e" if gp == gc else "d")
            if km_p > 50 and km_a > 50 and km_p != km_a:
                bk = fis_comp["correu_mais" if km_p > km_a else "correu_menos"]
                bk["n"] += 1
                bk[res_k] += 1
                bk["pts"] += pts_j
            if sp_p > 10 and sp_a > 10 and sp_p != sp_a:
                bk = fis_comp["mais_sprints" if sp_p > sp_a else "menos_sprints"]
                bk["n"] += 1
                bk[res_k] += 1
                bk["pts"] += pts_j

        # Curva acumulada jogo a jogo
        mand_nome = mapas["clubes"].get(int(r["id_mandante"]), r.get("mandante")) if r.get("id_mandante") is not None else r.get("mandante")
        vis_nome = mapas["clubes"].get(int(r["id_visitante"]), r.get("visitante")) if r.get("id_visitante") is not None else r.get("visitante")
        adv_nome = vis_nome if eh_casa else mand_nome
        res_letra = "V" if (gp is not None and gc is not None and gp > gc) else ("E" if (gp is not None and gc is not None and gp == gc) else ("D" if (gp is not None and gc is not None) else "—"))
        pts_m = 3 if res_letra == "V" else (1 if res_letra == "E" else (0 if res_letra == "D" else None))
        xpts_m = None
        if xg_v is not None and xga_v is not None:
            xpts_m = 3.0 / (1.0 + math.exp(-1.25 * (float(xg_v) - float(xga_v))))

        tem_xg_m = xg_v is not None and gp is not None
        if tem_xg_m:
            acum_g += gp
            acum_xg += float(xg_v)
            xg_window.append(float(xg_v))
            if len(xg_window) > 5:
                xg_window.pop(0)
        if xga_v is not None and gc is not None:
            acum_gc += gc
            acum_xga += float(xga_v)
            xga_window.append(float(xga_v))
            if len(xga_window) > 5:
                xga_window.pop(0)
        if xpts_m is not None and pts_m is not None:
            acum_pts += pts_m
            acum_xpts += xpts_m

        curva_jogos.append({
            "id_jogo": r.get("id_jogo"),
            "data_partida": r.get("data_partida"),
            "campeonato": r.get("campeonato"),
            "temporada": r.get("temporada"),
            "mando": "Casa" if eh_casa else "Fora",
            "adversario": adv_nome,
            "placar": f"{gm}×{gv}" if (gm is not None and gv is not None) else "—",
            "resultado": res_letra,
            "gols_pro": gp,
            "gols_contra": gc,
            "xg_pro": _r(xg_v, 2) if xg_v is not None else None,
            "xg_contra": _r(xga_v, 2) if xga_v is not None else None,
            "xg_diff_jogo": _r(gp - float(xg_v), 2) if tem_xg_m else None,
            "gols_acum": acum_g if tem_xg_m else None,
            "xg_acum": round(acum_xg, 2) if tem_xg_m else None,
            "xg_diff_acum": round(acum_g - acum_xg, 2) if tem_xg_m else None,
            "gc_acum": acum_gc if (xga_v is not None and gc is not None) else None,
            "xga_acum": round(acum_xga, 2) if (xga_v is not None and gc is not None) else None,
            "pts_acum": acum_pts if (xpts_m is not None and pts_m is not None) else None,
            "xpts_acum": round(acum_xpts, 2) if (xpts_m is not None and pts_m is not None) else None,
            "xg_mm5": round(sum(xg_window) / len(xg_window), 2) if xg_window else None,
            "xga_mm5": round(sum(xga_window) / len(xga_window), 2) if xga_window else None,
            "rating": _r(r.get("rating"), 2) if r.get("rating") is not None else None,
            "posse": _r(r.get("posse_bola_pct"), 1) if r.get("posse_bola_pct") is not None else None,
            "km": _r(r.get("distancia_percorrida_km"), 1) if (r.get("distancia_percorrida_km") is not None and float(r["distancia_percorrida_km"]) > 40) else None,
            "formacao": form or None,
        })

    # 4. Fechar métricas consolidadas (médias & totais)
    res_base = _fechar_bucket(total_b)
    ec_medias = {c: (_r(ec_sums[c] / ec_cnts[c], 2) if ec_cnts[c] else None) for c in _EC_COLS}
    ec_totais = {c: (round(ec_sums[c], 2) if ec_cnts[c] else 0) for c in _EC_COLS}

    jp = total_b["jogos_placar"]
    jxg = total_b["jogos_xg"]
    jxga = total_b["jogos_xga"]
    xg_pro_tot = total_b["xg_pro"]
    xg_contra_tot = total_b["xg_contra"]

    xg_aprov_pct = res_base["xg_aproveitamento_pct"]
    xg_efic_ratio = _r(total_b["gp_com_xg"] / xg_pro_tot, 2) if (jxg >= 1 and xg_pro_tot >= 0.5) else None
    xg_class = _classificar_eficiencia_xg(xg_aprov_pct, res_base["xg_diff"])

    # Eficiência defensiva de xG: quanto o rival converteu do xGA cedido (< 100% é bom!)
    xg_def_conv_pct = _r(total_b["gc_com_xga"] / xg_contra_tot * 100.0, 1) if (jxga >= 1 and xg_contra_tot >= 0.5) else None
    xg_dominio_pct = _r(xg_pro_tot / (xg_pro_tot + xg_contra_tot) * 100.0, 1) if (jxg >= 1 and jxga >= 1 and (xg_pro_tot + xg_contra_tot) > 0) else None

    # Qualidade de finalização & conversão
    xg_por_chute = _r(xg_pro_tot / sum_fin_xg, 3) if (jxg >= 1 and sum_fin_xg >= 10) else None
    tot_chutes_ec = ec_totais["total_finalizacoes"]
    taxa_conv_chutes = _r(total_b["gols_pro"] / tot_chutes_ec * 100.0, 1) if tot_chutes_ec >= 10 else None
    chutes_por_gol = _r(tot_chutes_ec / total_b["gols_pro"], 1) if total_b["gols_pro"] > 0 and tot_chutes_ec > 0 else None
    precisao_chute_alvo = _r(ec_totais["finalizacoes_no_gol"] / tot_chutes_ec * 100.0, 1) if tot_chutes_ec >= 10 else None
    pct_chutes_area = _r(ec_totais["finalizacoes_dentro_area"] / tot_chutes_ec * 100.0, 1) if tot_chutes_ec >= 10 and ec_totais["finalizacoes_dentro_area"] > 0 else None

    gc_cri = ec_totais["grandes_chances_criadas"]
    gc_conv = ec_totais["grandes_chances_convertidas"]
    conv_gc_pct = _r(gc_conv / gc_cri * 100.0, 1) if gc_cri >= 3 else None

    # Taxas de passe, drible, duelo, pressão e controle territorial
    field_tilt = _r(sum_ptf_pro / sum_ptf_tot * 100.0, 1) if sum_ptf_tot >= 30 else None
    ppda = _r(sum_passes_adv / sum_def_ppda, 1) if sum_def_ppda >= 15 else None
    acerto_passe = _r(ec_totais["passes_certos"] / ec_totais["total_passes"] * 100.0, 1) if ec_totais["total_passes"] >= 50 else None
    acerto_ptf = _r(ec_totais["passes_terco_final_certos"] / ec_totais["total_passes_terco_final"] * 100.0, 1) if ec_totais["total_passes_terco_final"] >= 20 else None
    acerto_longas = _r(ec_totais["bolas_longas_certas"] / ec_totais["total_bolas_longas"] * 100.0, 1) if ec_totais["total_bolas_longas"] >= 10 else None
    acerto_cruz = _r(ec_totais["cruzamentos_certos"] / ec_totais["total_cruzamentos"] * 100.0, 1) if ec_totais["total_cruzamentos"] >= 10 else None
    acerto_dribles = _r(ec_totais["dribles_certos"] / ec_totais["total_dribles"] * 100.0, 1) if ec_totais["total_dribles"] >= 10 else None
    acerto_duelos_t = _r(ec_totais["duelos_terrestres_ganhos"] / ec_totais["total_duelos_terrestres"] * 100.0, 1) if ec_totais["total_duelos_terrestres"] >= 20 else None
    acerto_duelos_a = _r(ec_totais["duelos_aereos_ganhos"] / ec_totais["total_duelos_aereos"] * 100.0, 1) if ec_totais["total_duelos_aereos"] >= 20 else None
    pct_desarmes_g = _r(ec_totais["desarmes_ganhos"] / ec_totais["desarmes"] * 100.0, 1) if ec_totais["desarmes"] >= 10 else None
    # Índice de verticalidade: (bolas longas + passes profundidade) por 100 passes totais
    verticalidade_pct = _r(
        (ec_totais["total_bolas_longas"] + ec_totais["passes_profundidade_certos"]) / ec_totais["total_passes"] * 100.0,
        1,
    ) if ec_totais["total_passes"] >= 100 else None

    # npxG e quebra bola rolando vs bola parada a partir de finalizacoes (usando somente jogos com xG para conversão rigorosa)
    fin_pro = fin_analise["totais_pro"]
    npxg_pro = fin_pro["npxg"] if fin_pro["xg"] > 0 else None
    npg_pro = fin_pro["npg_com_xg"] if fin_pro["xg"] > 0 else (fin_pro["npg"] if fin_pro["chutes"] > 0 else None)
    npxg_aprov_pct = _r(fin_pro["npg_com_xg"] / npxg_pro * 100.0, 1) if (npxg_pro and npxg_pro >= 0.5) else None
    npxg_diff = _r(fin_pro["npg_com_xg"] - npxg_pro, 2) if (npxg_pro is not None and fin_pro["xg"] > 0) else None
    pct_xg_bola_parada = _r(fin_pro["bp_xg"] / fin_pro["xg"] * 100.0, 1) if fin_pro["xg"] > 0 else None

    # 5. Radar DNA Tático (8 dimensões 0-100)
    dna_radar = [
        {
            "eixo": "Criação (xG/j)",
            "score": _norm_score(res_base["xg_pro_jogo"], 0.65, 2.35),
            "raw": f"{res_base['xg_pro_jogo']:.2f} xG/j" if res_base["xg_pro_jogo"] is not None else "—",
        },
        {
            "eixo": "Conversão xG",
            "score": _norm_score(xg_aprov_pct, 65.0, 135.0),
            "raw": f"{xg_aprov_pct:.1f}%" if xg_aprov_pct is not None else "—",
        },
        {
            "eixo": "Posse & Controle",
            "score": _norm_score(res_base["posse_media"], 36.0, 66.0),
            "raw": f"{res_base['posse_media']:.1f}%" if res_base["posse_media"] is not None else "—",
        },
        {
            "eixo": "Domínio 3º Final",
            "score": _norm_score(field_tilt if field_tilt is not None else ec_medias["entradas_terco_final"], 30.0 if field_tilt is not None else 25.0, 70.0 if field_tilt is not None else 65.0),
            "raw": f"{field_tilt:.1f}% Field Tilt" if field_tilt is not None else (f"{ec_medias['entradas_terco_final']:.1f} entr./j" if ec_medias["entradas_terco_final"] is not None else "—"),
        },
        {
            "eixo": "Solidez (xGA/j)",
            "score": _norm_score(res_base["xg_contra_jogo"], 0.65, 2.10, invert=True),
            "raw": f"{res_base['xg_contra_jogo']:.2f} xGA/j" if res_base["xg_contra_jogo"] is not None else "—",
        },
        {
            "eixo": "Pressão (PPDA)",
            "score": _norm_score(ppda, 7.0, 18.0, invert=True),
            "raw": f"{ppda:.1f} PPDA" if ppda is not None else "—",
        },
        {
            "eixo": "Duelos Ganhos",
            "score": _norm_score(ec_medias["duelos_ganhos_pct"], 43.0, 57.0),
            "raw": f"{ec_medias['duelos_ganhos_pct']:.1f}%" if ec_medias["duelos_ganhos_pct"] is not None else "—",
        },
        {
            "eixo": "Intensidade Física",
            "score": _norm_score(res_base["km_jogo"], 88.0, 114.0),
            "raw": f"{res_base['km_jogo']:.1f} km/j" if res_base["km_jogo"] is not None else "—",
        },
    ]

    # 6. Mando (Casa vs Fora)
    mando_split = []
    for lado in ("Casa", "Fora"):
        it = _fechar_bucket(mando_map[lado])
        it["mando"] = lado
        mando_split.append(it)

    # 7. Formações & Competições
    por_formacao = []
    for form, fb in form_map.items():
        it = _fechar_bucket(fb)
        it["formacao"] = form
        por_formacao.append(it)
    por_formacao.sort(key=lambda x: (x["jogos"], x["aproveitamento_pct"] or 0.0), reverse=True)

    por_competicao = []
    for cb in comp_map.values():
        it = _fechar_bucket(cb)
        it["id_campeonato"] = cb["id_campeonato"]
        it["campeonato"] = cb["campeonato"]
        it["url_liga"] = cb["url_liga"]
        por_competicao.append(it)
    por_competicao.sort(key=lambda x: (x["jogos"], x["pontos"]), reverse=True)

    # 8. 1º Tempo vs 2º Tempo
    tempos_split = []
    for pr in periodos_rows:
        per = str(pr.get("periodo"))
        gp_t = int(_num(pr.get("gols_pro")))
        xg_t = _num(pr.get("xg_pro"))
        jxg_t = int(_num(pr.get("jogos_xg")))
        tempos_split.append({
            "periodo": per,
            "label": "1º Tempo" if per == "1" else "2º Tempo",
            "jogos": int(_num(pr.get("jogos"))),
            "gols_pro": gp_t,
            "gols_contra": int(_num(pr.get("gols_contra"))),
            "posse_media": pr.get("posse_media"),
            "xg_pro": pr.get("xg_pro") if jxg_t else None,
            "xg_pro_jogo": pr.get("xg_pro_jogo") if jxg_t else None,
            "xg_contra": pr.get("xg_contra") if jxg_t else None,
            "xg_contra_jogo": pr.get("xg_contra_jogo") if jxg_t else None,
            "xg_aproveitamento_pct": _r(gp_t / xg_t * 100.0, 1) if (jxg_t and xg_t >= 0.5) else None,
            "finalizacoes_jogo": pr.get("finalizacoes_jogo"),
            "finalizacoes_gol_jogo": pr.get("finalizacoes_gol_jogo"),
            "finalizacoes_contra_jogo": pr.get("finalizacoes_contra_jogo"),
            "grandes_chances_jogo": pr.get("grandes_chances_jogo"),
            "passes_certos_jogo": pr.get("passes_certos_jogo"),
            "desarmes_jogo": pr.get("desarmes_jogo"),
            "escanteios_jogo": pr.get("escanteios_jogo"),
        })

    # 9. Físico consolidado (correlação corrida × resultado + zonas)
    def _fmt_fis_bucket(bk: dict[str, int]) -> dict[str, Any]:
        n = bk["n"]
        return {
            "jogos": n,
            "vitorias": bk["v"],
            "empates": bk["e"],
            "derrotas": bk["d"],
            "pct_vitoria": _r(bk["v"] * 100.0 / n, 1) if n else None,
            "pct_empate": _r(bk["e"] * 100.0 / n, 1) if n else None,
            "pct_derrota": _r(bk["d"] * 100.0 / n, 1) if n else None,
            "ppg": _r(bk["pts"] / n, 2) if n else None,
        }

    fisico_analise = {
        "jogos_com_fisico": ec_cnts.get("distancia_percorrida_km", 0),
        "km_jogo": res_base["km_jogo"],
        "sprints_jogo": ec_medias.get("sprints"),
        "hsr_m_jogo": ec_medias.get("meters_covered_high_speed_running"),
        "sprint_m_jogo": ec_medias.get("meters_covered_sprinting"),
        "top_speed_coletivo": _r(max_top_speed, 1) if max_top_speed is not None else fis_zonas.get("vel_max_kmh"),
        "vel_media_kmh": fis_zonas.get("vel_media_kmh"),
        "hi_runs_jogo": fis_zonas.get("hi_runs_jogo"),
        "correu_mais": _fmt_fis_bucket(fis_comp["correu_mais"]),
        "correu_menos": _fmt_fis_bucket(fis_comp["correu_menos"]),
        "mais_sprints": _fmt_fis_bucket(fis_comp["mais_sprints"]),
        "menos_sprints": _fmt_fis_bucket(fis_comp["menos_sprints"]),
        "zonas": fis_zonas.get("zonas") or [],
        "top_velocistas": fis_zonas.get("top_velocistas") or [],
    }

    # 10. Top finalizadores / eficiência de xG individual dentro do elenco
    top_fin_elenco = []
    for e in elenco_rows:
        g = int(_num(e.get("gols")))
        xg_e = _num(e.get("xg"))
        a_e = int(_num(e.get("assistencias")))
        xa_e = _num(e.get("xa"))
        if g == 0 and xg_e < 0.4 and a_e == 0:
            continue
        top_fin_elenco.append({
            "id_jogador": e.get("id_jogador"),
            "nome_jogador": e.get("nome_jogador"),
            "posicao": e.get("posicao"),
            "gols": g,
            "xg": round(xg_e, 2),
            "xg_diff": round(g - xg_e, 2),
            "xg_aproveitamento_pct": _r(g / xg_e * 100.0, 1) if xg_e >= 0.4 else None,
            "assistencias": a_e,
            "xa": round(xa_e, 2),
            "minutos": int(_num(e.get("minutos"))),
        })
    top_fin_elenco.sort(key=lambda x: (x["gols"] + x["xg"], x["gols"]), reverse=True)

    # 11. Resumo analítico completo
    resumo_analitico = {
        **res_base,
        "rating_max": _r(max(ratings_list), 2) if ratings_list else None,
        "rating_min": _r(min(ratings_list), 2) if ratings_list else None,
        "xg_eficiencia": xg_efic_ratio,
        "xg_classificacao": xg_class,
        "xgot_pro": _r(ec_totais["xgot"], 2) if ec_cnts["xgot"] else None,
        "xgot_jogo": ec_medias["xgot"],
        "xgot_diff": _r(sum_xgot_diff, 2) if n_xgot_diff >= 1 else None,
        "xg_por_chute": xg_por_chute,
        "taxa_conversao_chutes_pct": taxa_conv_chutes,
        "chutes_por_gol": chutes_por_gol,
        "precisao_chute_alvo_pct": precisao_chute_alvo,
        "pct_chutes_area": pct_chutes_area,
        "conversao_gc_pct": conv_gc_pct,
        "npxg_pro": _r(npxg_pro, 2) if npxg_pro is not None else None,
        "npg_pro": npg_pro,
        "npxg_aproveitamento_pct": npxg_aprov_pct,
        "npxg_diff": npxg_diff,
        "pct_xg_bola_parada": pct_xg_bola_parada,
        "xg_def_conv_pct": xg_def_conv_pct,
        "xg_dominio_pct": xg_dominio_pct,
        "gols_evitados_total": _r(ec_totais["gols_evitados"], 2) if ec_cnts["gols_evitados"] else None,
        "gols_evitados_jogo": ec_medias["gols_evitados"],
        "field_tilt_pct": field_tilt,
        "ppda": ppda,
        "pressao_label": _classificar_pressao(ppda),
        "acerto_passe_pct": acerto_passe,
        "acerto_ptf_pct": acerto_ptf,
        "acerto_longas_pct": acerto_longas,
        "acerto_cruzamentos_pct": acerto_cruz,
        "acerto_dribles_pct": acerto_dribles,
        "acerto_duelos_terrestres_pct": acerto_duelos_t,
        "acerto_duelos_aereos_pct": acerto_duelos_a,
        "desarmes_ganhos_pct": pct_desarmes_g,
        "verticalidade_pct": verticalidade_pct,
        "jogos_marcando_2_mais": jogos_2_mais_pro,
        "pct_marcando_2_mais": _r(jogos_2_mais_pro * 100.0 / jp, 1) if jp else None,
        "jogos_sofrendo_2_mais": jogos_2_mais_contra,
        "pct_sofrendo_2_mais": _r(jogos_2_mais_contra * 100.0 / jp, 1) if jp else None,
        "jogos_abriu_1t": jogos_abriu_1t,
        "pct_vitoria_abriu_1t": _r(jogos_abriu_1t_venceu * 100.0 / jogos_abriu_1t, 1) if jogos_abriu_1t else None,
        "jogos_atras_1t": jogos_atras_1t,
        "pct_reacao_atras_1t": _r(viradas_2t * 100.0 / jogos_atras_1t, 1) if jogos_atras_1t else None,
        "jogos_com_coletivas": max(ec_cnts.get("posse_bola_pct", 0), ec_cnts.get("total_finalizacoes", 0)),
        "jogos_com_fisico": ec_cnts.get("distancia_percorrida_km", 0),
    }

    return {
        "resumo_analitico": resumo_analitico,
        "dna_radar": dna_radar,
        "curva_jogos": curva_jogos,
        "por_temporada": por_temporada,
        "mando_split": mando_split,
        "tempos_split": tempos_split,
        "por_formacao": por_formacao,
        "por_competicao": por_competicao,
        "estatisticas_medias": ec_medias,
        "estatisticas_totais": ec_totais,
        "finalizacoes_analise": fin_analise,
        "fisico_analise": fisico_analise,
        "top_finalizadores_elenco": top_fin_elenco[:10],
    }
