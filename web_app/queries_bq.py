"""Consultas analíticas no MotherDuck / DuckDB (`futebol`) para todas as páginas do Web App."""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

import analytics_clube
import analytics_talentos
import db

SELECAO_COMP_IDS = (1, 11, 14, 16, 133, 140, 295, 851, 10618, 10783, 14100, 17034, 32832)
SELECAO_COMP_SQL = ",".join(str(x) for x in SELECAO_COMP_IDS)
TECNICOS_NAC_PATH = Path(__file__).resolve().parent / "data" / "tecnicos_nacionalidades.json"

_SELECAO_EN_PT = {
    "afghanistan": "Afeganistão", "albania": "Albânia", "algeria": "Argélia",
    "andorra": "Andorra", "angola": "Angola", "antigua and barbuda": "Antígua e Barbuda",
    "argentina": "Argentina", "armenia": "Armênia", "australia": "Austrália",
    "austria": "Áustria", "azerbaijan": "Azerbaijão", "bahrain": "Bahrein",
    "bangladesh": "Bangladesh", "belarus": "Bielorrússia", "belgium": "Bélgica",
    "benin": "Benin", "bermuda": "Bermudas", "bhutan": "Butão", "bolivia": "Bolívia",
    "bosnia & herzegovina": "Bósnia e Herzegovina", "bosnia and herzegovina": "Bósnia e Herzegovina",
    "botswana": "Botsuana", "brazil": "Brasil", "bulgaria": "Bulgária",
    "burkina faso": "Burkina Faso", "burundi": "Burundi", "cambodia": "Camboja",
    "cameroon": "Camarões", "canada": "Canadá", "cape verde": "Cabo Verde",
    "cabo verde": "Cabo Verde", "central african republic": "República Centro-Africana",
    "chad": "Chade", "chile": "Chile", "china": "China", "colombia": "Colômbia",
    "comoros": "Comores", "congo": "Congo", "congo republic": "Congo",
    "dr congo": "RD Congo", "democratic republic of the congo": "RD Congo",
    "costa rica": "Costa Rica", "croatia": "Croácia", "cuba": "Cuba",
    "curacao": "Curaçao", "curaçao": "Curaçao", "cyprus": "Chipre",
    "czechia": "República Tcheca", "czech republic": "República Tcheca",
    "denmark": "Dinamarca", "djibouti": "Djibuti", "dominican republic": "República Dominicana",
    "ecuador": "Equador", "egypt": "Egito", "el salvador": "El Salvador",
    "england": "Inglaterra", "equatorial guinea": "Guiné Equatorial", "eritrea": "Eritreia",
    "estonia": "Estônia", "eswatini": "Essuatíni", "ethiopia": "Etiópia",
    "faroe islands": "Ilhas Faroé", "fiji": "Fiji", "finland": "Finlândia",
    "france": "França", "gabon": "Gabão", "gambia": "Gâmbia", "georgia": "Geórgia",
    "germany": "Alemanha", "ghana": "Gana", "gibraltar": "Gibraltar", "greece": "Grécia",
    "grenada": "Granada", "guadeloupe": "Guadalupe", "guatemala": "Guatemala",
    "guinea": "Guiné", "guinea-bissau": "Guiné-Bissau", "guyana": "Guiana",
    "haiti": "Haiti", "honduras": "Honduras", "hong kong": "Hong Kong",
    "hungary": "Hungria", "iceland": "Islândia", "india": "Índia",
    "indonesia": "Indonésia", "iran": "Irã", "iraq": "Iraque",
    "ireland": "Irlanda", "republic of ireland": "Irlanda", "israel": "Israel",
    "italy": "Itália", "ivory coast": "Costa do Marfim", "côte d'ivoire": "Costa do Marfim",
    "cote d'ivoire": "Costa do Marfim", "jamaica": "Jamaica", "japan": "Japão",
    "jordan": "Jordânia", "kazakhstan": "Cazaquistão", "kenya": "Quênia",
    "kosovo": "Kosovo", "kuwait": "Kuwait", "kyrgyzstan": "Quirguistão",
    "laos": "Laos", "latvia": "Letônia", "lebanon": "Líbano", "lesotho": "Lesoto",
    "liberia": "Libéria", "libya": "Líbia", "liechtenstein": "Liechtenstein",
    "lithuania": "Lituânia", "luxembourg": "Luxemburgo", "macau": "Macau",
    "madagascar": "Madagascar", "malawi": "Malaui", "malaysia": "Malásia",
    "maldives": "Maldivas", "mali": "Mali", "malta": "Malta", "martinique": "Martinica",
    "mauritania": "Mauritânia", "mauritius": "Maurício", "mexico": "México",
    "moldova": "Moldávia", "mongolia": "Mongólia", "montenegro": "Montenegro",
    "morocco": "Marrocos", "mozambique": "Moçambique", "myanmar": "Mianmar",
    "namibia": "Namíbia", "nepal": "Nepal", "netherlands": "Holanda",
    "new caledonia": "Nova Caledônia", "new zealand": "Nova Zelândia",
    "nicaragua": "Nicarágua", "niger": "Níger", "nigeria": "Nigéria",
    "north korea": "Coreia do Norte", "north macedonia": "Macedônia do Norte",
    "northern ireland": "Irlanda do Norte", "norway": "Noruega", "oman": "Omã",
    "pakistan": "Paquistão", "palestine": "Palestina", "panama": "Panamá",
    "papua new guinea": "Papua Nova Guiné", "paraguay": "Paraguai", "peru": "Peru",
    "philippines": "Filipinas", "poland": "Polônia", "portugal": "Portugal",
    "puerto rico": "Porto Rico", "qatar": "Catar", "romania": "Romênia",
    "russia": "Rússia", "rwanda": "Ruanda", "san marino": "San Marino",
    "saudi arabia": "Arábia Saudita", "scotland": "Escócia", "senegal": "Senegal",
    "serbia": "Sérvia", "sierra leone": "Serra Leoa", "singapore": "Singapura",
    "slovakia": "Eslováquia", "slovenia": "Eslovênia", "somalia": "Somália",
    "south africa": "África do Sul", "south korea": "Coreia do Sul",
    "south sudan": "Sudão do Sul", "spain": "Espanha", "sri lanka": "Sri Lanka",
    "sudan": "Sudão", "suriname": "Suriname", "sweden": "Suécia",
    "switzerland": "Suíça", "syria": "Síria", "taiwan": "Taiwan",
    "tajikistan": "Tajiquistão", "tanzania": "Tanzânia", "thailand": "Tailândia",
    "togo": "Togo", "trinidad and tobago": "Trinidad e Tobago",
    "trinidad & tobago": "Trinidad e Tobago", "tunisia": "Tunísia",
    "turkey": "Turquia", "türkiye": "Turquia", "turkiye": "Turquia",
    "turkmenistan": "Turcomenistão", "uganda": "Uganda", "ukraine": "Ucrânia",
    "united arab emirates": "Emirados Árabes Unidos", "uae": "Emirados Árabes Unidos",
    "united states": "Estados Unidos", "usa": "Estados Unidos", "uruguay": "Uruguai",
    "uzbekistan": "Uzbequistão", "vanuatu": "Vanuatu", "venezuela": "Venezuela",
    "vietnam": "Vietnã", "wales": "País de Gales", "yemen": "Iêmen",
    "zambia": "Zâmbia", "zimbabwe": "Zimbábue",
}
_SELECAO_SUFIXO_RE = re.compile(r"^(.+?)\s+(U(\d{2})|Olympic|Women|B|C)$", re.IGNORECASE)


def _traduzir_nome_selecao(nome: Any) -> Any:
    if not nome or not isinstance(nome, str):
        return nome
    s = nome.strip()
    low = s.lower()
    if low in _SELECAO_EN_PT:
        return _SELECAO_EN_PT[low]
    m = _SELECAO_SUFIXO_RE.match(s)
    if m:
        base_low = m.group(1).strip().lower()
        if base_low in _SELECAO_EN_PT:
            pt_base = _SELECAO_EN_PT[base_low]
            suf = m.group(2)
            if m.group(3):
                return f"{pt_base} Sub-{m.group(3)}"
            if suf.lower() == "olympic":
                return f"{pt_base} Olímpico"
            if suf.lower() == "women":
                return f"{pt_base} Feminino"
            return f"{pt_base} {suf.upper()}"
    return s


def _carregar_mapa_nacionalidades_tecnicos() -> dict[int, str]:
    if not TECNICOS_NAC_PATH.is_file():
        return {}
    try:
        raw = json.loads(TECNICOS_NAC_PATH.read_text(encoding="utf-8"))
        return {int(k): str(v) for k, v in raw.items() if v}
    except Exception:
        return {}


def _calc_idade(data_nasc: Any, fallback: Any = None) -> int | None:
    if data_nasc:
        try:
            d = date.fromisoformat(str(data_nasc)[:10])
            hoje = date.today()
            return hoje.year - d.year - ((hoje.month, hoje.day) < (d.month, d.day))
        except ValueError:
            pass
    if fallback is not None:
        try:
            return int(float(fallback))
        except (TypeError, ValueError):
            pass
    return None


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
            "clubes": {int(r["id_clube"]): _traduzir_nome_selecao(r["clube"]) for r in res["clubes"] if r.get("id_clube") is not None and r.get("clube")},
            "jogadores": {int(r["id_jogador"]): r["nome_jogador"] for r in res["jogadores"] if r.get("id_jogador") is not None and r.get("nome_jogador")},
        }
    return db.cached_compute("mapas_nomes_oficiais_v2", _load, persist_disk=True)


def _nome_clube(id_clube: Any, fallback: Any, mapas: dict[str, dict[int, str]]) -> Any:
    if id_clube is not None:
        return mapas["clubes"].get(int(id_clube), _traduzir_nome_selecao(fallback))
    return _traduzir_nome_selecao(fallback)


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
    busca_jogador: str | None = None,
    busca_clube: str | None = None,
    ordenar: str = "potencial",
    ordem: str = "desc",
    limite: int = 100,
) -> dict[str, Any]:
    eh_home_padrao = (
        faixa_etaria == "jovens"
        and idade_max is None
        and not apenas_treino
        and not posicao
        and not campeonato_id
        and not temporada
        and not nacionalidade
        and int(min_minutos or 0) == 180
        and not busca
        and not busca_jogador
        and not busca_clube
        and ordenar == "potencial"
        and ordem == "desc"
        and int(limite or 100) == 120
    )
    if eh_home_padrao:
        return db.cached_compute(
            "home_talentos_default_v1",
            lambda: _listar_talentos_impl(
                idade_max=idade_max,
                faixa_etaria=faixa_etaria,
                apenas_treino=apenas_treino,
                posicao=posicao,
                campeonato_id=campeonato_id,
                temporada=temporada,
                nacionalidade=nacionalidade,
                min_minutos=min_minutos,
                busca=busca,
                busca_jogador=busca_jogador,
                busca_clube=busca_clube,
                ordenar=ordenar,
                ordem=ordem,
                limite=limite,
            ),
            persist_disk=True,
            cloud_cache=True,
        )
    return _listar_talentos_impl(
        idade_max=idade_max,
        faixa_etaria=faixa_etaria,
        apenas_treino=apenas_treino,
        posicao=posicao,
        campeonato_id=campeonato_id,
        temporada=temporada,
        nacionalidade=nacionalidade,
        min_minutos=min_minutos,
        busca=busca,
        busca_jogador=busca_jogador,
        busca_clube=busca_clube,
        ordenar=ordenar,
        ordem=ordem,
        limite=limite,
    )


def _listar_talentos_impl(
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
    busca_jogador: str | None = None,
    busca_clube: str | None = None,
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
    mapas = _mapas_nomes()

    # Opções de filtro disponíveis na base inteira
    posicoes = sorted({a["posicao"] for a in indice if a.get("posicao")})
    nacionalidades = sorted({a["nacionalidade"] for a in indice if a.get("nacionalidade")})
    temporadas = sorted({t for a in indice for t in (a.get("temporadas") or [])}, reverse=True)
    ligas = paralelo["ligas"]

    filtrados = []
    q = (busca or "").strip().lower()
    q_jog = (busca_jogador or "").strip().lower()
    q_cl = (busca_clube or "").strip().lower()
    clubes_match_ids: set[int] | None = None
    if q_cl:
        clubes_match_ids = {cid for cid, cname in mapas["clubes"].items() if q_cl in (cname or "").lower()}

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
        if q_jog and q_jog not in (a.get("nome_jogador") or "").lower():
            continue
        if q_cl:
            cl_nome = (a.get("clube") or "").lower()
            cids = a.get("clubes_ids") or []
            if q_cl not in cl_nome and not (clubes_match_ids and any(int(c) in clubes_match_ids for c in cids)):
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


_SUM_COLS_EJ = (
    "acoes_com_bola", "perdas_posse", "faltas_sofridas", "faltas_cometidas",
    "impedimentos", "desarmado", "dominios_mal_sucedidos", "penaltis_sofridos",
    "penaltis_cometidos", "gols_contra", "gols", "assistencias",
    "total_finalizacoes", "finalizacoes_no_gol", "finalizacoes_fora",
    "finalizacoes_bloqueadas", "bolas_na_trave", "grandes_chances_criadas",
    "grandes_chances_perdidas", "penaltis_perdidos", "gols_penalti",
    "penaltis_disputa_convertidos", "penaltis_disputa_perdidos",
    "total_passes", "passes_certos", "passes_decisivos", "total_cruzamentos",
    "cruzamentos_certos", "total_bolas_longas", "bolas_longas_certas",
    "total_passes_proprio_campo", "passes_proprio_campo_certos",
    "total_passes_campo_adversario", "passes_campo_adversario_certos",
    "total_passes_terco_final", "passes_terco_final_certos",
    "total_lancamentos", "lancamentos_certos", "passes_profundidade_certos",
    "dribles_tentados", "dribles_certos", "conducoes_bola",
    "conducoes_progressivas", "duelos_terrestres_ganhos",
    "duelos_terrestres_perdidos", "duelos_aereos_ganhos",
    "duelos_aereos_perdidos", "dribles_sofridos", "total_desarmes",
    "desarmes_ganhos", "interceptacoes", "cortes", "bloqueios_defensivos",
    "recuperacoes_bola", "desarme_ultimo_homem", "cortes_em_cima_linha",
    "erros_finalizacao", "erros_gol", "defesas_goleiro",
    "defesas_dentro_area", "socos_bola", "total_saidas_gol",
    "saidas_gol_certas", "saidas_alto_seguras", "cruzamentos_nao_interceptados",
    "total_acoes_goleiro_libero", "acoes_goleiro_libero_certas",
    "gols_sofridos", "penaltis_enfrentados", "penaltis_defendidos",
    "penaltis_disputa_defendidos", "sprints", "corridas_alta_intensidade",
)

_FLOAT_SUM_COLS_EJ = (
    "xg", "xgot", "xa", "valor_finalizacao", "valor_passe", "valor_drible",
    "distancia_conducoes_m", "distancia_conducoes_progressivas_m",
    "progressao_total_m", "valor_defensivo", "gols_evitados",
    "valor_defesas_goleiro", "valor_goleiro", "distancia_percorrida_km",
    "distancia_correndo_km", "distancia_alta_velocidade_km", "distancia_sprint_km",
)


def _obter_linhas_jogador(jid: int) -> dict[str, Any]:
    """Busca TODAS as partidas e finalizações de um único jogador em apenas 2 queries leves e cacheadas."""
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_fin = db.tbl("finalizacoes")

    sql_ej = f"""
        SELECT
          ej.* EXCLUDE (data_partida, data_nascimento, cadastrado_em),
          CAST(ej.data_partida AS VARCHAR) AS data_partida,
          CAST(ej.data_nascimento AS VARCHAR) AS data_nascimento,
          j.id_campeonato,
          j.id_mandante, j.mandante, j.gols_mandante,
          j.id_visitante, j.visitante, j.gols_visitante
        FROM {t_ej} ej
        LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        WHERE ej.id_jogador = {db.sql_int(jid)}
        ORDER BY ej.data_partida DESC, ej.id_jogo DESC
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
        WHERE id_jogador = {db.sql_int(jid)}
        ORDER BY data_partida DESC, minuto DESC
        LIMIT 2000
    """
    sql_meta = f"""
        SELECT
          id_jogador, nome_jogador, nacionalidade,
          CAST(data_nascimento AS VARCHAR) AS data_nascimento, url_foto
        FROM {t_jog}
        WHERE id_jogador = {db.sql_int(jid)}
        LIMIT 1
    """
    return db.run_parallel({
        "rows": lambda: db.query(sql_ej, cache_key=f"jog_raw_ej_v1_{jid}"),
        "fins": lambda: db.query(sql_fin, cache_key=f"jog_raw_fin_v2_{jid}"),
        "meta": lambda: db.query(sql_meta, cache_key=f"jog_raw_meta_v1_{jid}"),
    })


def _wilson_ic95(sucessos: int, tentativas: int) -> tuple[float, float, float] | None:
    """Retorna (prob_pct, ic_inf_pct, ic_sup_pct) pelo intervalo de confiança de Wilson (95%, z=1.96)."""
    if tentativas <= 0:
        return None
    k = max(0, min(int(sucessos), int(tentativas)))
    n = int(tentativas)
    z = 1.959963984540054
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = (z / denom) * math.sqrt((p * (1.0 - p) / n) + (z2 / (4.0 * n * n)))
    lo = max(0.0, center - margin)
    hi = min(1.0, center + margin)
    return round(p * 100.0, 1), round(lo * 100.0, 1), round(hi * 100.0, 1)


def _calcular_probabilidades_jogador(
    rows_f: list[dict[str, Any]],
    stats_comp: dict[str, Any],
    posicao: str | None,
) -> dict[str, Any]:
    """Calcula probabilidades por jogo/evento com intervalo de confiança de 95% (Wilson), adaptado à posição."""
    pos_l = (posicao or "").strip().lower()
    if pos_l == "goleiro":
        perfil_tipo = "goleiro"
        titulo = "Probabilidades de Goleiro (IC 95%)"
        subtitulo = "Chance estimada por partida ou por evento enfrentado (Intervalo de Confiança Wilson 95%)"
    elif pos_l == "defensor":
        perfil_tipo = "defensor"
        titulo = "Probabilidades Defensivas por Jogo (IC 95%)"
        subtitulo = "Chance estimada de ações defensivas e duelos por partida ou disputa (IC Wilson 95%)"
    else:
        perfil_tipo = "ofensivo"
        titulo = "Probabilidades Ofensivas por Jogo (IC 95%)"
        subtitulo = "Chance estimada de participação ofensiva em uma partida (Intervalo de Confiança Wilson 95%)"

    jogos_ativos = [r for r in rows_f if int(r.get("minutos_jogados") or 0) > 0]
    jogos_45 = [r for r in jogos_ativos if int(r.get("minutos_jogados") or 0) >= 45]
    n_j = len(jogos_ativos)
    n_45 = len(jogos_45) if len(jogos_45) >= 3 else n_j
    base_45 = jogos_45 if len(jogos_45) >= 3 else jogos_ativos

    itens: list[dict[str, Any]] = []

    def _add(chave: str, label: str, k: int, n: int, unidade: str, desc: str, cor: str) -> None:
        if n <= 0:
            return
        res = _wilson_ic95(k, n)
        if not res:
            return
        prob, lo, hi = res
        itens.append({
            "chave": chave,
            "label": label,
            "prob_pct": prob,
            "ic_inf_pct": lo,
            "ic_sup_pct": hi,
            "sucessos": int(k),
            "tentativas": int(n),
            "unidade": unidade,
            "desc": desc,
            "cor": cor,
        })

    def _count_match(rows_src: list[dict[str, Any]], col: str, cond) -> tuple[int, int]:
        validos = [r for r in rows_src if r.get(col) is not None]
        if not validos:
            return 0, 0
        k = sum(1 for r in validos if cond(r))
        return k, len(validos)

    if perfil_tipo == "goleiro":
        # 1. Defender pênalti (por pênalti enfrentado)
        pen_enf = int(stats_comp.get("penaltis_enfrentados") or 0)
        pen_def = int(stats_comp.get("penaltis_defendidos") or 0)
        if pen_enf > 0:
            _add("penalti_def", "Defender um pênalti", pen_def, pen_enf, "por pênalti", "Probabilidade de defesa em cada cobrança enfrentada", "#4ad7a0")

        # 2. Defesa difícil (dentro da área) no jogo
        k, n = _count_match(base_45, "defesas_dentro_area", lambda r: int(r.get("defesas_dentro_area") or 0) >= 1)
        _add("def_area", "Fazer 1+ defesa difícil (área)", k, n, "por jogo", "Pelo menos 1 defesa de chute dentro da área na partida", "#38d9d9")

        # 3. Fazer 3+ defesas no jogo
        k, n = _count_match(base_45, "defesas_goleiro", lambda r: int(r.get("defesas_goleiro") or 0) >= 3)
        _add("def_3", "Fazer 3+ defesas no jogo", k, n, "por jogo", "Partida com 3 ou mais defesas realizadas", "#75bef5")

        # 4. Defender um chute no alvo (Save %)
        defs_tot = int(stats_comp.get("defesas_goleiro") or 0)
        gs_tot = int(stats_comp.get("gols_sofridos") or 0)
        if (defs_tot + gs_tot) > 0:
            _add("save_pct", "Defender chute no alvo", defs_tot, defs_tot + gs_tot, "por chute no gol", "Probabilidade de defender cada finalização que vai no gol", "#4ad7a0")

        # 5. Clean Sheet (não sofrer gol)
        k, n = _count_match(base_45, "gols_sofridos", lambda r: int(r.get("gols_sofridos") or 0) == 0)
        _add("clean_sheet", "Sair sem sofrer gol (Clean Sheet)", k, n, "por jogo", "Terminar a partida com 0 gols sofridos", "#f2bf63")

        # 6. Acertar um lançamento (bola longa)
        bl_tot = int(stats_comp.get("total_bolas_longas") or 0)
        bl_ok = int(stats_comp.get("bolas_longas_certas") or 0)
        if bl_tot > 0:
            _add("lancamento", "Acertar um lançamento", bl_ok, bl_tot, "por bola longa", "Precisão em lançamentos / bolas longas", "#ff762e")

        # 7. Acertar um passe
        p_tot = int(stats_comp.get("total_passes") or 0)
        p_ok = int(stats_comp.get("passes_certos") or 0)
        if p_tot > 0:
            _add("passe_gk", "Acertar um passe", p_ok, p_tot, "por passe", "Segurança na saída de bola com os pés", "#75bef5")

        # 8. Acertar ação de goleiro líbero
        lib_tot = int(stats_comp.get("total_acoes_goleiro_libero") or 0)
        lib_ok = int(stats_comp.get("acoes_goleiro_libero_certas") or 0)
        if lib_tot > 0:
            _add("libero", "Acertar saída como líbero", lib_ok, lib_tot, "por saída", "Sucesso em ações de cobertura fora da pequena área", "#bba0ff")

        # 9. Saldo positivo de Gols Evitados no jogo
        k, n = _count_match(base_45, "gols_evitados", lambda r: float(r.get("gols_evitados") or 0.0) > 0.0)
        _add("gols_evit_pos", "Evitar gols acima do esperado", k, n, "por jogo", "Partidas com saldo positivo de Gols Evitados (PSxG − GS > 0)", "#4ad7a0")

    elif perfil_tipo == "defensor":
        # 1. Fazer 2+ desarmes no jogo
        k, n = _count_match(jogos_ativos, "total_desarmes", lambda r: int(r.get("total_desarmes") or 0) >= 2)
        _add("desarmes_2", "Fazer 2+ desarmes no jogo", k, n, "por jogo", "Partidas com pelo menos 2 tentativas de desarme", "#ff762e")

        # 2. Vencer um desarme (taxa por desarme)
        dt = int(stats_comp.get("total_desarmes") or 0)
        dg = int(stats_comp.get("desarmes_ganhos") or 0)
        if dt > 0:
            _add("desarme_ok", "Vencer um desarme", dg, dt, "por desarme", "Eficiência ao tentar o bote defensivo", "#4ad7a0")

        # 3. Fazer 1+ interceptação no jogo
        k, n = _count_match(jogos_ativos, "interceptacoes", lambda r: int(r.get("interceptacoes") or 0) >= 1)
        _add("intercep_1", "Fazer 1+ interceptação no jogo", k, n, "por jogo", "Antecipar e cortar pelo menos 1 passe rival na partida", "#75bef5")

        # 4. Fazer 3+ cortes defensivos no jogo
        k, n = _count_match(jogos_ativos, "cortes", lambda r: int(r.get("cortes") or 0) >= 3)
        _add("cortes_3", "Fazer 3+ cortes defensivos", k, n, "por jogo", "Aliviar 3 ou mais jogadas perigosas na partida", "#bba0ff")

        # 5. Fazer 1+ bloqueio defensivo
        k, n = _count_match(jogos_ativos, "bloqueios_defensivos", lambda r: int(r.get("bloqueios_defensivos") or 0) >= 1)
        _add("bloq_1", "Fazer 1+ bloqueio defensivo", k, n, "por jogo", "Bloquear ao menos 1 chute ou cruzamento adversário", "#f2bf63")

        # 6. Recuperar 4+ bolas no jogo
        k, n = _count_match(jogos_ativos, "recuperacoes_bola", lambda r: int(r.get("recuperacoes_bola") or 0) >= 4)
        _add("recup_4", "Recuperar 4+ bolas no jogo", k, n, "por jogo", "Retomar a posse 4 ou mais vezes na partida", "#38d9d9")

        # 7. Vencer duelo aéreo (por duelo)
        da_g = int(stats_comp.get("duelos_aereos_ganhos") or 0)
        da_p = int(stats_comp.get("duelos_aereos_perdidos") or 0)
        if (da_g + da_p) > 0:
            _add("duelo_aereo", "Vencer um duelo aéreo", da_g, da_g + da_p, "por duelo", "Domínio nas disputas pelo alto", "#4ad7a0")

        # 8. Vencer duelo terrestre (por duelo)
        dt_g = int(stats_comp.get("duelos_terrestres_ganhos") or 0)
        dt_p = int(stats_comp.get("duelos_terrestres_perdidos") or 0)
        if (dt_g + dt_p) > 0:
            _add("duelo_terr", "Vencer um duelo terrestre", dt_g, dt_g + dt_p, "por duelo", "Aproveitamento em disputas 1×1 no chão", "#75bef5")

        # 9. Passar o jogo sem sofrer drible
        k, n = _count_match(base_45, "dribles_sofridos", lambda r: int(r.get("dribles_sofridos") or 0) == 0)
        _add("sem_drible", "Jogo sem sofrer drible", k, n, "por jogo", "Partidas (≥45') sem ser driblado nenhuma vez", "#38d9d9")

        # 10. Acertar bola longa / lançamento
        bl_tot = int(stats_comp.get("total_bolas_longas") or 0)
        bl_ok = int(stats_comp.get("bolas_longas_certas") or 0)
        if bl_tot > 0:
            _add("bola_longa", "Acertar bola longa / inversão", bl_ok, bl_tot, "por bola longa", "Qualidade na construção longa desde a defesa", "#ff762e")

    else:
        # Jogadores ofensivos (Atacantes e Meio-campistas)
        # 1. Marcar 1+ gol no jogo
        _add("gol_1", "Marcar 1+ gol no jogo", sum(1 for r in jogos_ativos if int(r.get("gols") or 0) >= 1), n_j, "por jogo", "Probabilidade de balançar as redes em uma partida", "#4ad7a0")

        # 2. Dar 1+ assistência no jogo
        _add("assist_1", "Dar 1+ assistência no jogo", sum(1 for r in jogos_ativos if int(r.get("assistencias") or 0) >= 1), n_j, "por jogo", "Probabilidade de dar passe direto para gol", "#75bef5")

        # 3. Participar de gol (Gol ou Assistência)
        _add("ga_1", "Participar de gol (G ou A)", sum(1 for r in jogos_ativos if (int(r.get("gols") or 0) + int(r.get("assistencias") or 0)) >= 1), n_j, "por jogo", "Probabilidade de contribuir com gol ou assistência no jogo", "#ff762e")

        # 4. Dar 1+ passe decisivo no jogo
        k, n = _count_match(jogos_ativos, "passes_decisivos", lambda r: int(r.get("passes_decisivos") or 0) >= 1)
        _add("passe_dec_1", "Dar 1+ passe decisivo", k, n, "por jogo", "Probabilidade de criar ao menos 1 finalização para companheiro", "#f2bf63")

        # 5. Criar 1+ grande chance no jogo
        k, n = _count_match(jogos_ativos, "grandes_chances_criadas", lambda r: int(r.get("grandes_chances_criadas") or 0) >= 1)
        _add("gc_1", "Criar 1+ grande chance", k, n, "por jogo", "Probabilidade de gerar uma oportunidade clara de gol", "#38d9d9")

        # 6. Acertar 1+ chute no gol
        k, n = _count_match(jogos_ativos, "finalizacoes_no_gol", lambda r: int(r.get("finalizacoes_no_gol") or 0) >= 1)
        _add("chute_gol_1", "Acertar 1+ chute no gol", k, n, "por jogo", "Probabilidade de exigir defesa ou marcar na partida", "#4ad7a0")

        # 7. Completar 1+ drible certo
        k, n = _count_match(jogos_ativos, "dribles_certos", lambda r: int(r.get("dribles_certos") or 0) >= 1)
        _add("drible_1", "Completar 1+ drible certo", k, n, "por jogo", "Probabilidade de vencer ao menos um 1×1 ofensivo", "#bba0ff")

        # 8. Fazer 1+ condução progressiva
        k, n = _count_match(jogos_ativos, "conducoes_progressivas", lambda r: int(r.get("conducoes_progressivas") or 0) >= 1)
        _add("cond_prog_1", "Fazer 1+ condução progressiva", k, n, "por jogo", "Probabilidade de avançar com a bola em direção ao gol rival", "#75bef5")

        # 9. Sofrer 1+ falta no jogo
        k, n = _count_match(jogos_ativos, "faltas_sofridas", lambda r: int(r.get("faltas_sofridas") or 0) >= 1)
        _add("falta_sof_1", "Sofrer 1+ falta no jogo", k, n, "por jogo", "Probabilidade de atrair marcação e sofrer falta", "#ff762e")

    return {
        "perfil_tipo": perfil_tipo,
        "titulo": titulo,
        "subtitulo": subtitulo,
        "nivel_confianca": 95,
        "metodo": "Wilson Score (95%)",
        "amostra_jogos": n_j,
        "itens": itens,
    }


def detalhe_jogador(
    id_jogador: int,
    temporada: str | None = None,
    clube_id: int | None = None,
    limite_jogos: int | None = None,
) -> dict[str, Any] | None:
    jid = int(id_jogador)
    raw = _obter_linhas_jogador(jid)
    all_rows = raw["rows"] or []
    all_fins = raw["fins"] or []
    meta_rows = raw["meta"] or []

    if not all_rows and not meta_rows:
        return None

    # Obtém perfil do índice de talentos instantaneamente (RAM -> disco -> tabela indexada na nuvem)
    perfil = None
    if db.is_cached_in_memory("indice_talentos_v3"):
        perfil = analytics_talentos.obter_indice_talentos()["por_id"].get(jid)
    else:
        pkl_p, _ = db._disk_paths("indice_talentos_v3")
        if pkl_p.is_file():
            perfil = analytics_talentos.obter_indice_talentos()["por_id"].get(jid)
        else:
            perfil = db.read_player_profile_cloud(jid)
            if perfil is None:
                perfil = analytics_talentos.obter_indice_talentos()["por_id"].get(jid)

    tem_modelo_talento = perfil is not None
    mapas = _mapas_nomes()
    selecao_set = set(SELECAO_COMP_IDS)

    # 1. Metadados de carreira (sem filtro) a partir de all_rows (já ordenado data DESC)
    id_cl_atual = None
    cl_atual_raw = None
    id_ult_time = None
    ult_time_raw = None
    altura_cm = None
    nacionalidade = (meta_rows[0].get("nacionalidade") if meta_rows else None) or None
    data_nasc = (meta_rows[0].get("data_nascimento") if meta_rows else None) or None
    ultima_idade = None
    posicao_det = None

    jogos_sel_ids: set[int] = set()
    gols_sel = 0
    assist_sel = 0
    rats_sel: list[float] = []
    nome_sel = None
    temps_set: set[str] = set()

    # Agrupamento por clube (sem filtro -> opcoes_clubes) e por (temporada, campeonato) -> tabela por_temporada
    clubes_all: dict[int, dict[str, Any]] = {}
    temp_comp_map: dict[tuple[str, str, Any], dict[str, Any]] = {}

    for r in all_rows:
        cid = r.get("id_clube")
        cname = _nome_clube(cid, r.get("clube"), mapas) or ""
        camp_id = r.get("id_campeonato")
        eh_sel = (camp_id in selecao_set) if camp_id is not None else False
        mins = int(r.get("minutos_jogados") or 0)
        dp = r.get("data_partida") or ""
        tp = r.get("temporada")

        if id_ult_time is None and cid is not None:
            id_ult_time = int(cid)
            ult_time_raw = cname
        if not eh_sel and id_cl_atual is None and cid is not None:
            id_cl_atual = int(cid)
            cl_atual_raw = cname
        if altura_cm is None and r.get("altura_cm") is not None:
            altura_cm = int(r["altura_cm"])
        if nacionalidade is None and r.get("nacionalidade"):
            nacionalidade = r["nacionalidade"]
        if data_nasc is None and r.get("data_nascimento"):
            data_nasc = r["data_nascimento"]
        if ultima_idade is None and r.get("idade_na_partida") is not None:
            ultima_idade = float(r["idade_na_partida"])
        if posicao_det is None and r.get("posicao"):
            posicao_det = r["posicao"]
        if tp:
            temps_set.add(tp)

        if eh_sel:
            if nome_sel is None and cname:
                nome_sel = cname
            if mins > 0 and r.get("id_jogo") is not None:
                jogos_sel_ids.add(int(r["id_jogo"]))
            gols_sel += int(r.get("gols") or 0)
            assist_sel += int(r.get("assistencias") or 0)
            if r.get("rating") is not None:
                rats_sel.append(float(r["rating"]))

        if cid is not None:
            cid_i = int(cid)
            citem = clubes_all.get(cid_i)
            if citem is None:
                citem = {
                    "id_clube": cid_i, "clube": cname, "url_escudo": db.img_clube(cid_i),
                    "eh_selecao": eh_sel, "primeira_data": dp, "ultima_data": dp,
                    "jogos": 0, "minutos": 0, "gols": 0, "gols_sofridos": 0,
                    "assistencias": 0, "_rat_sum": 0.0, "_rat_n": 0,
                }
                clubes_all[cid_i] = citem
            if eh_sel:
                citem["eh_selecao"] = True
            if dp and (not citem["primeira_data"] or dp < citem["primeira_data"]):
                citem["primeira_data"] = dp
            if dp and dp > citem["ultima_data"]:
                citem["ultima_data"] = dp
            citem["jogos"] += 1
            citem["minutos"] += mins
            citem["gols"] += int(r.get("gols") or 0)
            citem["gols_sofridos"] += int(r.get("gols_sofridos") or 0)
            citem["assistencias"] += int(r.get("assistencias") or 0)
            if r.get("rating") is not None:
                citem["_rat_sum"] += float(r["rating"])
                citem["_rat_n"] += 1

        if tp:
            tkey = (tp, r.get("campeonato") or "", camp_id)
            tc = temp_comp_map.get(tkey)
            if tc is None:
                tc = {
                    "temporada": tp, "campeonato": r.get("campeonato") or "",
                    "id_campeonato": camp_id, "id_clube": cid, "clube": cname,
                    "url_escudo": db.img_clube(cid), "url_liga": db.img_liga(camp_id),
                    "jogos": 0, "titular": 0, "minutos": 0, "gols": 0, "gols_sofridos": 0,
                    "assistencias": 0, "xg": 0.0, "xa": 0.0,
                    "idade_media": int(float(r["idade_na_partida"])) if r.get("idade_na_partida") is not None else None,
                    "_rat_sum": 0.0, "_rat_n": 0,
                }
                temp_comp_map[tkey] = tc
            tc["jogos"] += 1
            if r.get("titular") == "Sim":
                tc["titular"] += 1
            tc["minutos"] += mins
            tc["gols"] += int(r.get("gols") or 0)
            tc["gols_sofridos"] += int(r.get("gols_sofridos") or 0)
            tc["assistencias"] += int(r.get("assistencias") or 0)
            tc["xg"] += float(r.get("xg") or 0.0)
            tc["xa"] += float(r.get("xa") or 0.0)
            if r.get("rating") is not None:
                tc["_rat_sum"] += float(r["rating"])
                tc["_rat_n"] += 1

    opcoes_temporadas = sorted(temps_set, reverse=True)
    opcoes_clubes = []
    for citem in sorted(clubes_all.values(), key=lambda x: (x["primeira_data"] or "9999", -x["jogos"])):
        opcoes_clubes.append({
            "id_clube": citem["id_clube"], "clube": citem["clube"],
            "url_escudo": citem["url_escudo"], "eh_selecao": citem["eh_selecao"],
            "primeira_data": citem["primeira_data"], "ultima_data": citem["ultima_data"],
            "jogos": citem["jogos"], "minutos": citem["minutos"], "gols": citem["gols"],
            "gols_sofridos": citem["gols_sofridos"], "assistencias": citem["assistencias"],
            "rating": round(citem["_rat_sum"] / citem["_rat_n"], 2) if citem["_rat_n"] else None,
        })

    por_temporada = []
    for tc in sorted(temp_comp_map.values(), key=lambda x: (x["temporada"], x["minutos"]), reverse=True):
        por_temporada.append({
            "temporada": tc["temporada"], "campeonato": tc["campeonato"],
            "id_campeonato": tc["id_campeonato"], "id_clube": tc["id_clube"],
            "clube": tc["clube"], "url_escudo": tc["url_escudo"], "url_liga": tc["url_liga"],
            "jogos": tc["jogos"], "titular": tc["titular"], "minutos": tc["minutos"],
            "rating": round(tc["_rat_sum"] / tc["_rat_n"], 2) if tc["_rat_n"] else None,
            "gols": tc["gols"], "gols_sofridos": tc["gols_sofridos"],
            "assistencias": tc["assistencias"], "xg": round(tc["xg"], 2),
            "xa": round(tc["xa"], 2), "idade_media": tc["idade_media"],
        })

    # 2. Aplica filtros (temporada / clube_id / limite de primeiros N jogos) em memória (< 2ms!)
    rows_f = [
        r for r in all_rows
        if (not temporada or r.get("temporada") == temporada)
        and (not clube_id or (r.get("id_clube") is not None and int(r["id_clube"]) == int(clube_id)))
    ]
    lim_n = int(limite_jogos) if limite_jogos and int(limite_jogos) > 0 else None
    if lim_n is not None and len(rows_f) > lim_n:
        rows_f = sorted(
            rows_f,
            key=lambda r: (str(r.get("data_partida") or ""), int(r.get("id_jogo") or 0)),
        )[:lim_n]
        ids_lim = {int(r["id_jogo"]) for r in rows_f if r.get("id_jogo") is not None}
        fins_f = [
            f for f in all_fins
            if f.get("id_jogo") is not None and int(f["id_jogo"]) in ids_lim
        ]
    else:
        fins_f = [
            f for f in all_fins
            if (not temporada or f.get("temporada") == temporada)
            and (not clube_id or (f.get("id_clube") is not None and int(f["id_clube"]) == int(clube_id)))
        ]

    # 3. Agrega todas as 105 estatísticas + séries por temporada e por clube sobre rows_f
    stats_comp: dict[str, Any] = {c: 0 for c in _SUM_COLS_EJ}
    for c in _FLOAT_SUM_COLS_EJ:
        stats_comp[c] = 0.0
    stats_comp.update({
        "jogos": len(rows_f), "jogos_titular": 0, "jogos_capitao": 0,
        "minutos_jogados": 0, "rating_medio": None, "rating_max": None, "rating_min": None,
        "maior_progressao_conducao_m": None,
        "jogos_com_fisico": 0, "distancia_media_km": None, "sprints_medio": None,
        "velocidade_maxima_kmh": None, "velocidade_media_kmh": None,
        "distancia_caminhando_km": 0.0, "distancia_trotando_km": 0.0,
    })

    rats_f: list[float] = []
    dists_pos: list[float] = []
    sprints_vals: list[float] = []
    vels_med: list[float] = []
    vmax_vals: list[float] = []
    mprog_vals: list[float] = []

    serie_temp_map: dict[str, dict[str, Any]] = {}
    clube_f_map: dict[int, dict[str, Any]] = {}

    for r in rows_f:
        mins = int(r.get("minutos_jogados") or 0)
        stats_comp["minutos_jogados"] += mins
        if r.get("titular") == "Sim":
            stats_comp["jogos_titular"] += 1
        if r.get("capitao") == "Sim":
            stats_comp["jogos_capitao"] += 1
        if r.get("rating") is not None:
            rats_f.append(float(r["rating"]))

        for c in _SUM_COLS_EJ:
            v = r.get(c)
            if v is not None:
                stats_comp[c] += int(v)
        for c in _FLOAT_SUM_COLS_EJ:
            v = r.get(c)
            if v is not None:
                stats_comp[c] += float(v)

        walk = r.get("distancia_caminhando_km") if r.get("distancia_caminhando_km") is not None else r.get("meters_covered_walking_km")
        if walk is not None:
            stats_comp["distancia_caminhando_km"] += float(walk)
        jog = r.get("distancia_trotando_km") if r.get("distancia_trotando_km") is not None else r.get("meters_covered_jogging_km")
        if jog is not None:
            stats_comp["distancia_trotando_km"] += float(jog)

        dkm = r.get("distancia_percorrida_km")
        if dkm is not None and float(dkm) > 0:
            stats_comp["jogos_com_fisico"] += 1
            dists_pos.append(float(dkm))
        if r.get("sprints") is not None:
            sprints_vals.append(float(r["sprints"]))
        if r.get("velocidade_maxima_kmh") is not None:
            vmax_vals.append(float(r["velocidade_maxima_kmh"]))
        if r.get("velocidade_media_kmh") is not None and float(r["velocidade_media_kmh"]) > 0:
            vels_med.append(float(r["velocidade_media_kmh"]))
        if r.get("maior_progressao_conducao_m") is not None:
            mprog_vals.append(float(r["maior_progressao_conducao_m"]))

        # Série por temporada (filtrada)
        tp = r.get("temporada")
        if tp:
            st_row = serie_temp_map.get(tp)
            if st_row is None:
                st_row = {
                    "temporada": tp, "jogos": 0, "titular": 0, "minutos": 0,
                    "gols": 0, "gols_sofridos": 0, "assistencias": 0,
                    "xg": 0.0, "xgot": 0.0, "xa": 0.0, "finalizacoes": 0,
                    "passes_certos": 0, "total_passes": 0, "passes_decisivos": 0,
                    "dribles_certos": 0, "conducoes_progressivas": 0,
                    "desarmes": 0, "interceptacoes": 0, "recuperacoes_bola": 0,
                    "defesas_goleiro": 0, "gols_evitados": 0.0,
                    "distancia_km": 0.0, "sprints": 0, "_rat_sum": 0.0, "_rat_n": 0,
                }
                serie_temp_map[tp] = st_row
            st_row["jogos"] += 1
            if r.get("titular") == "Sim":
                st_row["titular"] += 1
            st_row["minutos"] += mins
            st_row["gols"] += int(r.get("gols") or 0)
            st_row["gols_sofridos"] += int(r.get("gols_sofridos") or 0)
            st_row["assistencias"] += int(r.get("assistencias") or 0)
            st_row["xg"] += float(r.get("xg") or 0.0)
            st_row["xgot"] += float(r.get("xgot") or 0.0)
            st_row["xa"] += float(r.get("xa") or 0.0)
            st_row["finalizacoes"] += int(r.get("total_finalizacoes") or 0)
            st_row["passes_certos"] += int(r.get("passes_certos") or 0)
            st_row["total_passes"] += int(r.get("total_passes") or 0)
            st_row["passes_decisivos"] += int(r.get("passes_decisivos") or 0)
            st_row["dribles_certos"] += int(r.get("dribles_certos") or 0)
            st_row["conducoes_progressivas"] += int(r.get("conducoes_progressivas") or 0)
            st_row["desarmes"] += int(r.get("total_desarmes") or 0)
            st_row["interceptacoes"] += int(r.get("interceptacoes") or 0)
            st_row["recuperacoes_bola"] += int(r.get("recuperacoes_bola") or 0)
            st_row["defesas_goleiro"] += int(r.get("defesas_goleiro") or 0)
            st_row["gols_evitados"] += float(r.get("gols_evitados") or 0.0)
            st_row["distancia_km"] += float(r.get("distancia_percorrida_km") or 0.0)
            st_row["sprints"] += int(r.get("sprints") or 0)
            if r.get("rating") is not None:
                st_row["_rat_sum"] += float(r["rating"])
                st_row["_rat_n"] += 1

        # Série por clube (filtrada)
        cid = r.get("id_clube")
        if cid is not None:
            cid_i = int(cid)
            cname = _nome_clube(cid_i, r.get("clube"), mapas) or ""
            eh_sel = (r.get("id_campeonato") in selecao_set) if r.get("id_campeonato") is not None else False
            dp = r.get("data_partida") or ""
            cf = clube_f_map.get(cid_i)
            if cf is None:
                cf = {
                    "id_clube": cid_i, "clube": cname, "url_escudo": db.img_clube(cid_i),
                    "eh_selecao": eh_sel, "primeira_data": dp, "ultima_data": dp,
                    "jogos": 0, "minutos": 0, "gols": 0, "gols_sofridos": 0,
                    "assistencias": 0, "_rat_sum": 0.0, "_rat_n": 0,
                }
                clube_f_map[cid_i] = cf
            if eh_sel:
                cf["eh_selecao"] = True
            if dp and (not cf["primeira_data"] or dp < cf["primeira_data"]):
                cf["primeira_data"] = dp
            if dp and dp > cf["ultima_data"]:
                cf["ultima_data"] = dp
            cf["jogos"] += 1
            cf["minutos"] += mins
            cf["gols"] += int(r.get("gols") or 0)
            cf["gols_sofridos"] += int(r.get("gols_sofridos") or 0)
            cf["assistencias"] += int(r.get("assistencias") or 0)
            if r.get("rating") is not None:
                cf["_rat_sum"] += float(r["rating"])
                cf["_rat_n"] += 1

    # Arredondamento final das métricas float
    for c in _FLOAT_SUM_COLS_EJ:
        stats_comp[c] = round(stats_comp[c], 2)
    stats_comp["distancia_caminhando_km"] = round(stats_comp["distancia_caminhando_km"], 2)
    stats_comp["distancia_trotando_km"] = round(stats_comp["distancia_trotando_km"], 2)
    if rats_f:
        stats_comp["rating_medio"] = round(sum(rats_f) / len(rats_f), 2)
        stats_comp["rating_max"] = round(max(rats_f), 2)
        stats_comp["rating_min"] = round(min(rats_f), 2)
    if dists_pos:
        stats_comp["distancia_media_km"] = round(sum(dists_pos) / len(dists_pos), 2)
    if sprints_vals:
        stats_comp["sprints_medio"] = round(sum(sprints_vals) / len(sprints_vals), 1)
    if vmax_vals:
        stats_comp["velocidade_maxima_kmh"] = round(max(vmax_vals), 1)
    if vels_med:
        stats_comp["velocidade_media_kmh"] = round(sum(vels_med) / len(vels_med), 1)
    if mprog_vals:
        stats_comp["maior_progressao_conducao_m"] = round(max(mprog_vals), 1)

    serie_temporada = []
    for st_row in sorted(serie_temp_map.values(), key=lambda x: x["temporada"]):
        out = {k: v for k, v in st_row.items() if not k.startswith("_")}
        out["rating"] = round(st_row["_rat_sum"] / st_row["_rat_n"], 2) if st_row["_rat_n"] else None
        out["xg"] = round(out["xg"], 2)
        out["xgot"] = round(out["xgot"], 2)
        out["xa"] = round(out["xa"], 2)
        out["gols_evitados"] = round(out["gols_evitados"], 2)
        out["distancia_km"] = round(out["distancia_km"], 2)
        serie_temporada.append(out)

    por_clube_chart = []
    for cf in sorted(clube_f_map.values(), key=lambda x: (x["primeira_data"] or "9999", -x["jogos"])):
        out = {k: v for k, v in cf.items() if not k.startswith("_")}
        out["rating"] = round(cf["_rat_sum"] / cf["_rat_n"], 2) if cf["_rat_n"] else None
        por_clube_chart.append(out)

    # 4. Totais agregados por competição (respeitando filtro ativo) + linha de Total + Todas as partidas filtradas
    comp_map: dict[tuple[Any, str], dict[str, Any]] = {}
    tot_comp = {
        "jogos": 0, "titular": 0, "minutos": 0, "gols": 0, "gols_sofridos": 0,
        "assistencias": 0, "xg_total": 0.0, "xa_total": 0.0,
        "_rat_sum": 0.0, "_rat_n": 0, "_xg_n": 0, "_xa_n": 0,
    }
    partidas = []
    for p in rows_f:
        mand = _nome_clube(p.get("id_mandante"), p.get("mandante"), mapas)
        vis = _nome_clube(p.get("id_visitante"), p.get("visitante"), mapas)
        cl_nome_p = _nome_clube(p.get("id_clube"), p.get("clube"), mapas)
        eh_casa = (p.get("mando") == "Casa")
        id_adv = p.get("id_visitante") if eh_casa else p.get("id_mandante")
        adv = vis if eh_casa else mand
        mins_p = int(p.get("minutos_jogados") or 0)
        gols_p = int(p.get("gols") or 0)
        gs_p = int(p.get("gols_sofridos") or 0)
        ass_p = int(p.get("assistencias") or 0)
        xg_raw = p.get("xg")
        xa_raw = p.get("xa")
        xg_p = float(xg_raw) if xg_raw is not None else 0.0
        xa_p = float(xa_raw) if xa_raw is not None else 0.0

        # Acumula por competição
        ckey = (p.get("id_campeonato"), p.get("campeonato") or "Outras Competições")
        crow = comp_map.get(ckey)
        if crow is None:
            crow = {
                "id_campeonato": p.get("id_campeonato"),
                "campeonato": p.get("campeonato") or "Outras Competições",
                "url_liga": db.img_liga(p.get("id_campeonato")),
                "id_clube": p.get("id_clube"),
                "clube": cl_nome_p or "",
                "url_escudo": db.img_clube(p.get("id_clube")),
                "_clubes": {},
                "jogos": 0, "titular": 0, "minutos": 0,
                "gols": 0, "gols_sofridos": 0, "assistencias": 0,
                "xg_total": 0.0, "xa_total": 0.0,
                "_rat_sum": 0.0, "_rat_n": 0, "_xg_n": 0, "_xa_n": 0,
            }
            comp_map[ckey] = crow
        if cl_nome_p:
            cid_p = p.get("id_clube")
            c_entry = crow["_clubes"].get(cl_nome_p)
            if c_entry is None:
                c_entry = {
                    "id_clube": cid_p,
                    "clube": cl_nome_p,
                    "url_escudo": db.img_clube(cid_p),
                    "jogos": 0,
                }
                crow["_clubes"][cl_nome_p] = c_entry
            c_entry["jogos"] += 1
        crow["jogos"] += 1
        tot_comp["jogos"] += 1
        if p.get("titular") == "Sim":
            crow["titular"] += 1
            tot_comp["titular"] += 1
        crow["minutos"] += mins_p
        tot_comp["minutos"] += mins_p
        crow["gols"] += gols_p
        tot_comp["gols"] += gols_p
        crow["gols_sofridos"] += gs_p
        tot_comp["gols_sofridos"] += gs_p
        crow["assistencias"] += ass_p
        tot_comp["assistencias"] += ass_p
        if p.get("rating") is not None:
            rf = float(p["rating"])
            crow["_rat_sum"] += rf
            crow["_rat_n"] += 1
            tot_comp["_rat_sum"] += rf
            tot_comp["_rat_n"] += 1
        if xg_raw is not None:
            crow["xg_total"] += xg_p
            crow["_xg_n"] += 1
            tot_comp["xg_total"] += xg_p
            tot_comp["_xg_n"] += 1
        if xa_raw is not None:
            crow["xa_total"] += xa_p
            crow["_xa_n"] += 1
            tot_comp["xa_total"] += xa_p
            tot_comp["_xa_n"] += 1

        partidas.append({
            "id_jogo": p.get("id_jogo"),
            "data_partida": p.get("data_partida"),
            "campeonato": p.get("campeonato"),
            "temporada": p.get("temporada"),
            "mando": p.get("mando"),
            "id_clube": p.get("id_clube"),
            "clube": cl_nome_p,
            "posicao": p.get("posicao"),
            "titular": p.get("titular"),
            "minutos_jogados": mins_p,
            "rating": p.get("rating"),
            "gols": gols_p,
            "gols_sofridos": gs_p,
            "assistencias": ass_p,
            "xg": round(xg_p, 2) if xg_raw is not None else None,
            "xa": round(xa_p, 2) if xa_raw is not None else None,
            "passes_decisivos": int(p.get("passes_decisivos") or 0),
            "dribles_certos": int(p.get("dribles_certos") or 0),
            "desarmes": int(p.get("total_desarmes") or 0),
            "interceptacoes": int(p.get("interceptacoes") or 0),
            "defesas_goleiro": int(p.get("defesas_goleiro") or 0),
            "distancia_km": round(float(p["distancia_percorrida_km"]), 2) if p.get("distancia_percorrida_km") is not None else None,
            "sprints": p.get("sprints"),
            "id_mandante": p.get("id_mandante"), "mandante": mand, "gols_mandante": p.get("gols_mandante"),
            "id_visitante": p.get("id_visitante"), "visitante": vis, "gols_visitante": p.get("gols_visitante"),
            "id_adversario": id_adv, "adversario": adv,
            "escudo_clube": db.img_clube(p.get("id_clube")),
            "escudo_adversario": db.img_clube(id_adv),
        })

    por_competicao = []
    for cr in sorted(comp_map.values(), key=lambda x: (x["jogos"], x["minutos"]), reverse=True):
        clubes_det = sorted(cr["_clubes"].values(), key=lambda x: (-x["jogos"], x["clube"]))
        por_competicao.append({
            "id_campeonato": cr["id_campeonato"],
            "campeonato": cr["campeonato"],
            "url_liga": cr["url_liga"],
            "id_clube": clubes_det[0]["id_clube"] if clubes_det else cr["id_clube"],
            "clube": clubes_det[0]["clube"] if clubes_det else cr["clube"],
            "qtd_clubes": len(clubes_det),
            "clubes_lista": clubes_det,
            "url_escudo": clubes_det[0]["url_escudo"] if clubes_det else cr["url_escudo"],
            "jogos": cr["jogos"],
            "titular": cr["titular"],
            "minutos": cr["minutos"],
            "rating": round(cr["_rat_sum"] / cr["_rat_n"], 2) if cr["_rat_n"] else None,
            "gols": cr["gols"],
            "gols_sofridos": cr["gols_sofridos"],
            "assistencias": cr["assistencias"],
            "xg_total": round(cr["xg_total"], 2) if cr["_xg_n"] else None,
            "xg_medio": round(cr["xg_total"] / cr["_xg_n"], 2) if cr["_xg_n"] else None,
            "xa_total": round(cr["xa_total"], 2) if cr["_xa_n"] else None,
            "xa_medio": round(cr["xa_total"] / cr["_xa_n"], 2) if cr["_xa_n"] else None,
        })

    por_competicao_total = {
        "jogos": tot_comp["jogos"],
        "titular": tot_comp["titular"],
        "minutos": tot_comp["minutos"],
        "rating": round(tot_comp["_rat_sum"] / tot_comp["_rat_n"], 2) if tot_comp["_rat_n"] else None,
        "gols": tot_comp["gols"],
        "gols_sofridos": tot_comp["gols_sofridos"],
        "assistencias": tot_comp["assistencias"],
        "xg_total": round(tot_comp["xg_total"], 2) if tot_comp["_xg_n"] else None,
        "xg_medio": round(tot_comp["xg_total"] / tot_comp["_xg_n"], 2) if tot_comp["_xg_n"] else None,
        "xa_total": round(tot_comp["xa_total"], 2) if tot_comp["_xa_n"] else None,
        "xa_medio": round(tot_comp["xa_total"] / tot_comp["_xa_n"], 2) if tot_comp["_xa_n"] else None,
    }

    # 5. Breakdown de finalizações
    def _contar_fin(campo: str) -> list[dict[str, Any]]:
        mapa_f: dict[str, dict[str, Any]] = {}
        for f in fins_f:
            k = (f.get(campo) or "").strip()
            if not k:
                continue
            item = mapa_f.setdefault(k, {"label": k, "total": 0, "gols": 0, "xg": 0.0})
            item["total"] += 1
            if f.get("desfecho") == "Gol":
                item["gols"] += 1
            item["xg"] = round(item["xg"] + float(f.get("xg") or 0.0), 3)
        return sorted(mapa_f.values(), key=lambda x: x["total"], reverse=True)

    finalizacoes_resumo = {
        "total": len(fins_f),
        "por_desfecho": _contar_fin("desfecho"),
        "por_parte_corpo": _contar_fin("parte_do_corpo"),
        "por_situacao": _contar_fin("situacao"),
        "por_regiao_gol": _contar_fin("regiao_no_gol"),
        "por_tipo_gol": _contar_fin("tipo_gol"),
    }

    # 6. Monta perfil final (usando modelo de talentos quando disponível, sem jamais travar 60s!)
    if not perfil:
        b0 = meta_rows[0] if meta_rows else {}
        pos_fb = posicao_det or "Meio-campista"
        nome_fb = _nome_jogador(jid, b0.get("nome_jogador") or (all_rows[0].get("nome_jogador") if all_rows else None), mapas) or f"Jogador #{jid}"
        perfil = {
            "id_jogador": jid, "nome_jogador": nome_fb,
            "url_foto": db.img_jogador(jid, b0.get("url_foto")),
            "id_clube": id_cl_atual or id_ult_time,
            "clube": cl_atual_raw or ult_time_raw,
            "url_escudo": db.img_clube(id_cl_atual or id_ult_time),
            "id_campeonato": all_rows[0].get("id_campeonato") if all_rows else None,
            "campeonato": all_rows[0].get("campeonato") if all_rows else None,
            "url_liga": db.img_liga(all_rows[0].get("id_campeonato")) if all_rows else None,
            "divisao": 1, "forca_liga": 50.0, "posicao": pos_fb,
            "nacionalidade": nacionalidade, "altura_cm": altura_cm,
            "data_nascimento": data_nasc, "idade": _calc_idade(data_nasc, ultima_idade),
            "valor_mercado": all_rows[0].get("valor_mercado_estimado") if all_rows else None,
            "moeda_mercado": (all_rows[0].get("moeda_mercado") if all_rows else None) or "EUR",
            "jogos": len(all_rows), "jogos_titular": stats_comp["jogos_titular"],
            "pct_titular": round(stats_comp["jogos_titular"] * 100.0 / len(all_rows), 1) if all_rows else 0.0,
            "minutos": stats_comp["minutos_jogados"], "rating": stats_comp["rating_medio"] or 0.0,
            "gols": stats_comp["gols"], "npg": max(0, stats_comp["gols"] - stats_comp["gols_penalti"]),
            "assistencias": stats_comp["assistencias"], "gols_sofridos": stats_comp["gols_sofridos"],
            "xg": stats_comp["xg"], "xa": stats_comp["xa"],
            "score_atual": 0.0, "potencial": 0.0, "confianca_amostra": 0,
            "tier": {"codigo": "base", "label": "Registro em Base", "cor": "#98a7ba"},
            "arquetipo": pos_fb, "radar": [], "curva_projecao": [],
            "pontos_fortes": [], "pontos_evoluir": [], "p90": {}, "avancadas": {},
        }

    # Projeção empírica por idade: executa instantaneamente se já em RAM ou .pkl; senão aquece em bg sem travar!
    proj_idade: dict[str, Any] = {}
    if tem_modelo_talento:
        pkl_pi, _ = db._disk_paths("painel_idades_engine_v1")
        if db.is_cached_in_memory("painel_idades_engine_v1") or pkl_pi.is_file():
            proj_idade = analytics_talentos.analisar_pares_e_projecao_idade(jid, limite_pares=6)
        else:
            db._SWR_EXECUTOR.submit(analytics_talentos.obter_painel_idades)

    perfil_out = dict(perfil)
    perfil_out["tem_modelo_talento"] = tem_modelo_talento
    final_cl_id = id_cl_atual or id_ult_time or perfil_out.get("id_clube")
    final_cl_nome = _nome_clube(final_cl_id, cl_atual_raw or ult_time_raw or perfil_out.get("clube"), mapas)
    perfil_out["id_clube_atual"] = final_cl_id
    perfil_out["clube_atual"] = final_cl_nome
    perfil_out["url_escudo_atual"] = db.img_clube(final_cl_id)
    if not perfil_out.get("altura_cm") and altura_cm:
        perfil_out["altura_cm"] = altura_cm
    if not perfil_out.get("nacionalidade") and nacionalidade:
        perfil_out["nacionalidade"] = nacionalidade
    perfil_out["jogos_selecao"] = len(jogos_sel_ids)
    perfil_out["gols_selecao"] = gols_sel
    perfil_out["assistencias_selecao"] = assist_sel
    perfil_out["rating_selecao"] = round(sum(rats_sel) / len(rats_sel), 2) if rats_sel else None
    perfil_out["nome_selecao"] = nome_sel
    if proj_idade.get("curva_empirica"):
        perfil_out["curva_projecao"] = proj_idade["curva_empirica"]

    eh_goleiro = (perfil_out.get("posicao") or "").strip().lower() == "goleiro"
    probabilidades_jogo = _calcular_probabilidades_jogador(rows_f, stats_comp, perfil_out.get("posicao"))
    resumo_filtrado = {
        "jogos": int(stats_comp.get("jogos") or 0),
        "jogos_titular": int(stats_comp.get("jogos_titular") or 0),
        "jogos_capitao": int(stats_comp.get("jogos_capitao") or 0),
        "minutos": int(stats_comp.get("minutos_jogados") or 0),
        "gols": int(stats_comp.get("gols") or 0),
        "gols_sofridos": int(stats_comp.get("gols_sofridos") or 0),
        "assistencias": int(stats_comp.get("assistencias") or 0),
        "rating_medio": stats_comp.get("rating_medio"),
        "eh_goleiro": eh_goleiro,
    }

    return {
        "perfil": perfil_out,
        "temporada_ativa": temporada,
        "clube_ativo": clube_id,
        "limite_jogos": lim_n,
        "opcoes_temporadas": opcoes_temporadas,
        "opcoes_clubes": opcoes_clubes,
        "resumo_filtrado": resumo_filtrado,
        "graficos_linha": {
            "por_temporada": serie_temporada,
            "por_clube": por_clube_chart,
        },
        "estatisticas_completas": stats_comp,
        "finalizacoes_resumo": finalizacoes_resumo,
        "probabilidades_jogo": probabilidades_jogo,
        "por_competicao": por_competicao,
        "por_competicao_total": por_competicao_total,
        "por_temporada": por_temporada,
        "partidas": partidas,
        "finalizacoes": fins_f,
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
    """, cache_key=f"clubes_list_v2_{campeonato_id}_{temporada}")

    paises_disp = sorted({(r.get("pais") or r.get("pais_liga") or "").strip() for r in rows if (r.get("pais") or r.get("pais_liga"))})
    q = (busca or "").strip().lower()
    q_pais = (pais or "").strip().lower()
    saida = []
    for r in rows:
        if q and q not in (r.get("clube") or "").lower() and q not in (r.get("campeonato") or "").lower():
            continue
        if q_pais:
            p_cl = (r.get("pais") or "").lower()
            p_lg = (r.get("pais_liga") or "").lower()
            if q_pais not in p_cl and q_pais not in p_lg:
                continue
        r["url_escudo"] = db.img_clube(r["id_clube"], r.get("url_escudo"))
        r["url_liga"] = db.img_liga(r.get("id_campeonato"))
        saida.append(r)

    return {"clubes": saida, "total": len(saida), "ligas": listar_ligas(), "paises": paises_disp}


def detalhe_clube(
    id_clube: int,
    temporada: str | None = None,
    limite_jogos: int | None = None,
) -> dict[str, Any] | None:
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
    todas_temps = (temporada or "").strip().lower() in ("todas", "__todas__", "all")
    if todas_temps:
        temp_ativa = "todas"
        filtro_temp = ""
    else:
        temp_ativa = temporada if temporada in temporadas else (temporadas[0] if temporadas else None)
        filtro_temp = f" AND j.temporada = {db.sql_str(temp_ativa)}" if temp_ativa else ""

    lim_n = int(limite_jogos) if limite_jogos and int(limite_jogos) > 0 else None
    lim_sql = f" ORDER BY j.data_partida ASC, j.timestamp_inicio ASC LIMIT {lim_n}" if lim_n else ""
    lim_tag = f"_lim{lim_n}" if lim_n else ""

    par_dados = db.run_parallel({
        "resumo": lambda: db.query(f"""
            WITH jogos_cl AS (
              SELECT
                j.id_jogo,
                CASE WHEN j.id_mandante = {db.sql_int(id_clube)} THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
                CASE WHEN j.id_mandante = {db.sql_int(id_clube)} THEN j.gols_visitante ELSE j.gols_mandante END AS gc,
                j.id_campeonato, j.campeonato, j.pais, COALESCE(j.divisao, 1) AS divisao
              FROM {t_j} j
              WHERE (j.id_mandante = {db.sql_int(id_clube)} OR j.id_visitante = {db.sql_int(id_clube)}){filtro_temp}{lim_sql}
            )
            SELECT
              ANY_VALUE(jc.id_campeonato) AS id_campeonato,
              ANY_VALUE(jc.campeonato) AS campeonato,
              ANY_VALUE(jc.divisao) AS divisao,
              COUNT(*) AS jogos,
              COUNT(*) FILTER (WHERE jc.gp > jc.gc) AS vitorias,
              COUNT(*) FILTER (WHERE jc.gp = jc.gc) AS empates,
              COUNT(*) FILTER (WHERE jc.gp < jc.gc) AS derrotas,
              COUNT(*) FILTER (WHERE jc.gc = 0) AS jogos_sem_sofrer_gol,
              SUM(COALESCE(jc.gp, 0)) AS gols_pro,
              SUM(COALESCE(jc.gc, 0)) AS gols_contra,
              ROUND(AVG(ec.rating), 2) AS rating_medio,
              ROUND(AVG(ec.posse_bola_pct), 1) AS posse_media,
              ROUND(SUM(COALESCE(ec.xg, 0)), 1) AS xg_pro,
              ROUND(AVG(ec.xg), 2) AS xg_jogo,
              ROUND(AVG(ec.xg), 2) AS xg_pro_jogo,
              ROUND(SUM(COALESCE(jc.gp, 0)) - SUM(COALESCE(ec.xg, 0)), 1) AS xg_diff,
              ROUND(AVG(ec.total_finalizacoes), 1) AS finalizacoes_jogo,
              ROUND(AVG(ec.finalizacoes_no_gol), 1) AS finalizacoes_no_gol_jogo,
              ROUND(AVG(ec.grandes_chances_criadas), 1) AS grandes_chances_jogo,
              ROUND(AVG(ec.toques_area_adversaria), 1) AS toques_area_jogo,
              ROUND(AVG(ec.escanteios), 1) AS escanteios_jogo,
              ROUND(AVG(ec.dribles_certos), 1) AS dribles_certos_jogo,
              ROUND(AVG(ec.total_passes), 0) AS total_passes_jogo,
              ROUND(AVG(ec.passes_certos), 0) AS passes_certos_jogo,
              ROUND(AVG(ec.passes_campo_adversario), 0) AS passes_campo_adv_jogo,
              ROUND(AVG(ec.duelos_ganhos_pct), 1) AS duelos_ganhos_pct,
              ROUND(AVG(ec.desarmes), 1) AS desarmes_jogo,
              ROUND(AVG(ec.interceptacoes), 1) AS interceptacoes_jogo,
              ROUND(AVG(ec.recuperacoes_bola), 1) AS recuperacoes_jogo,
              ROUND(AVG(ec.cortes), 1) AS cortes_jogo,
              ROUND(AVG(ec.defesas_goleiro), 1) AS defesas_goleiro_jogo,
              ROUND(AVG(ec.faltas_cometidas), 1) AS faltas_cometidas_jogo,
              SUM(COALESCE(ec.cartoes_amarelos, 0)) AS cartoes_amarelos,
              SUM(COALESCE(ec.cartoes_vermelhos, 0)) AS cartoes_vermelhos,
              ROUND(AVG(ec.distancia_percorrida_km), 1) AS km_jogo,
              ROUND(AVG(ec.sprints), 0) AS sprints_jogo
            FROM jogos_cl jc
            LEFT JOIN {t_ec} ec ON ec.id_jogo = jc.id_jogo AND ec.id_clube = {db.sql_int(id_clube)} AND ec.periodo = 'Completo'
        """, cache_key=f"cl_resumo_v3_{id_clube}_{temp_ativa}{lim_tag}"),
        "elenco": lambda: db.query(f"""
            WITH jogos_cl AS (
              SELECT j.id_jogo
              FROM {t_j} j
              WHERE (j.id_mandante = {db.sql_int(id_clube)} OR j.id_visitante = {db.sql_int(id_clube)}){filtro_temp}{lim_sql}
            )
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
            JOIN jogos_cl jc ON jc.id_jogo = ej.id_jogo
            WHERE ej.id_clube = {db.sql_int(id_clube)}
            GROUP BY ej.id_jogador
            ORDER BY minutos DESC
        """, cache_key=f"cl_elenco_v2_{id_clube}_{temp_ativa}{lim_tag}"),
        "jogos": lambda: db.query(f"""
            WITH jogos_cl AS (
              SELECT
                j.id_jogo,
                CAST(j.data_partida AS VARCHAR) AS data_partida,
                j.timestamp_inicio,
                j.campeonato, j.temporada, j.fase_rodada,
                j.id_mandante, j.mandante, j.gols_mandante,
                j.id_visitante, j.visitante, j.gols_visitante
              FROM {t_j} j
              WHERE (j.id_mandante = {db.sql_int(id_clube)} OR j.id_visitante = {db.sql_int(id_clube)}){filtro_temp}{lim_sql}
            )
            SELECT
              id_jogo, data_partida, campeonato, temporada, fase_rodada,
              id_mandante, mandante, gols_mandante,
              id_visitante, visitante, gols_visitante
            FROM jogos_cl
            ORDER BY data_partida DESC, timestamp_inicio DESC
            LIMIT 30
        """, cache_key=f"cl_jogos_v2_{id_clube}_{temp_ativa}{lim_tag}"),
    })

    mapas = _mapas_nomes()
    resumo = dict(par_dados["resumo"][0]) if par_dados["resumo"] else {}
    elenco_rows = par_dados["elenco"]
    pkl_idx, _ = db._disk_paths("indice_talentos_v3")
    if db.is_cached_in_memory("indice_talentos_v3") or pkl_idx.is_file():
        indice_id = analytics_talentos.obter_indice_talentos()["por_id"]
    else:
        indice_id = db.read_player_profiles_cloud([e["id_jogador"] for e in elenco_rows if e.get("id_jogador") is not None])
        if not indice_id and elenco_rows:
            indice_id = analytics_talentos.obter_indice_talentos()["por_id"]
    total_min_clube = sum(int(e.get("minutos") or 0) for e in elenco_rows) or 1
    min_sub21 = 0
    min_sub23 = 0
    min_sub25 = 0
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
        mins_e = int(e.get("minutos") or 0)
        if e["idade"] is not None:
            if e["idade"] <= 21.0:
                min_sub21 += mins_e
            if e["idade"] <= 23.0:
                min_sub23 += mins_e
            if e["idade"] <= 25.0:
                min_sub25 += mins_e

    resumo["pct_min_sub23"] = round((min_sub23 / total_min_clube) * 100.0, 1)
    if resumo.get("pct_min_sub21") is None:
        resumo["pct_min_sub21"] = round((min_sub21 / total_min_clube) * 100.0, 1)
    if resumo.get("pct_min_sub25") is None:
        resumo["pct_min_sub25"] = round((min_sub25 / total_min_clube) * 100.0, 1)
    idades_validas = [e["idade"] for e in elenco_rows if e.get("idade") is not None]
    resumo["idade_media_elenco"] = round(sum(idades_validas) / len(idades_validas), 1) if idades_validas else None

    # Análise completa de desempenho do clube (xG conversão, xPTS, PPDA, Field Tilt, 1T/2T, 15min, shotmap, físico)
    analise = analytics_clube.construir_analise_clube(
        id_clube=id_clube,
        temp_ativa=temp_ativa,
        todas_temps=todas_temps,
        filtro_temp=filtro_temp,
        limite_jogos=lim_n,
        lim_sql=lim_sql,
        lim_tag=lim_tag,
        mapas=mapas,
        elenco_rows=elenco_rows,
    )
    ra = analise.get("resumo_analitico") or {}
    fis_a = analise.get("fisico_analise") or {}
    for k in (
        "xg_pro", "xg_contra", "xg_pro_jogo", "xg_contra_jogo", "xg_saldo_jogo",
        "xg_diff", "xg_eficiencia", "xg_aproveitamento_pct", "xg_def_diff",
        "xgot_diff", "xpts_jogo", "xpts_diff", "ppda", "field_tilt_pct",
    ):
        if ra.get(k) is not None:
            resumo[k] = ra.get(k)
    cm_fis = fis_a.get("correu_mais") or {}
    if cm_fis.get("jogos"):
        resumo["jogos_correu_mais"] = cm_fis.get("jogos")
        resumo["pct_vit_correu_mais"] = cm_fis.get("pct_vitoria")

    # Score do clube: mediana (robusta contra outliers de reservas/promessas com poucos minutos) + média para referência
    scores_validos = [
        float(e["score_atual"])
        for e in elenco_rows
        if e.get("score_atual") is not None and float(e["score_atual"]) > 0
    ]
    pots_validos = [
        float(e["potencial"])
        for e in elenco_rows
        if e.get("potencial") is not None and float(e["potencial"]) > 0
    ]
    if scores_validos:
        resumo["score_atual"] = round(float(median(scores_validos)), 1)
        resumo["score_atual_media"] = round(sum(scores_validos) / len(scores_validos), 1)
        resumo["qtd_atletas_score"] = len(scores_validos)
        resumo["score_metodo"] = "mediana"
    else:
        resumo["score_atual"] = None
        resumo["score_atual_media"] = None
        resumo["qtd_atletas_score"] = 0
        resumo["score_metodo"] = "mediana"

    if pots_validos:
        resumo["potencial"] = round(float(median(pots_validos)), 1)
        resumo["potencial_media"] = round(sum(pots_validos) / len(pots_validos), 1)
    else:
        resumo["potencial"] = None
        resumo["potencial_media"] = None

    ref_tier = resumo["potencial"] if resumo["potencial"] is not None else resumo["score_atual"]
    if ref_tier is not None:
        if ref_tier >= 65.0:
            resumo["tier"] = {"codigo": "elite", "label": "Elenco de Elite", "cor": "#4ad7a0"}
        elif ref_tier >= 60.0:
            resumo["tier"] = {"codigo": "internacional", "label": "Alto Nível Internacional", "cor": "#ff762e"}
        elif ref_tier >= 54.0:
            resumo["tier"] = {"codigo": "primeira", "label": "Força de 1ª Divisão", "cor": "#75bef5"}
        elif ref_tier >= 48.0:
            resumo["tier"] = {"codigo": "rotacao", "label": "Elenco Competitivo", "cor": "#bba0ff"}
        else:
            resumo["tier"] = {"codigo": "base", "label": "Elenco em Formação", "cor": "#98a7ba"}
    else:
        resumo["tier"] = None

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
        "limite_jogos": lim_n,
        "resumo": resumo,
        "elenco": elenco_rows,
        "analise": analise,
        "jogos": jogos_clube,
    }


# =============================================================================
# 5. LABORATÓRIO DE ESTATÍSTICAS (ATLETAS, CLUBES E TÉCNICOS)
# =============================================================================

def _carregar_base_tecnicos(
    campeonato_id: int | None = None,
    temporada: str | None = None,
) -> list[dict[str, Any]]:
    def _load():
        t_tec = db.tbl("tecnicos")
        t_j = db.tbl("jogos")
        t_cl = db.tbl("clubes")
        t_jog = db.tbl("jogadores")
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
                cl.pais AS pais_clube,
                j.id_jogo,
                j.data_partida,
                j.campeonato,
                j.pais AS pais_liga,
                CASE WHEN t.mando = 'Casa' THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
                CASE WHEN t.mando = 'Casa' THEN j.gols_visitante ELSE j.gols_mandante END AS gc,
                CASE WHEN t.mando = 'Casa' THEN j.formacao_mandante ELSE j.formacao_visitante END AS formacao
              FROM {t_tec} t
              JOIN {t_j} j ON j.id_jogo = t.id_jogo
              LEFT JOIN {t_cl} cl ON cl.id_clube = t.id_clube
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
            ),
            nac_por_nome AS (
              SELECT
                LOWER(TRIM(nome_jogador)) AS nome_key,
                ANY_VALUE(nacionalidade) AS nacionalidade
              FROM {t_jog}
              WHERE nacionalidade IS NOT NULL AND TRIM(nacionalidade) <> ''
              GROUP BY 1
              HAVING COUNT(DISTINCT nacionalidade) = 1
            )
            SELECT
              b.id_tecnico,
              ANY_VALUE(b.nome_tecnico) AS nome_tecnico,
              arg_max(b.id_clube, b.data_partida) AS id_clube,
              arg_max(b.clube, b.data_partida) AS clube,
              list(DISTINCT b.id_clube) FILTER (WHERE b.id_clube IS NOT NULL) AS clubes_ids,
              arg_max(b.campeonato, b.data_partida) AS campeonato,
              ANY_VALUE(npn.nacionalidade) AS nacionalidade_jog,
              mode(b.formacao) FILTER (WHERE b.formacao IS NOT NULL AND TRIM(b.formacao) <> '') AS formacao_preferida,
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
            LEFT JOIN nac_por_nome npn ON npn.nome_key = LOWER(TRIM(b.nome_tecnico))
            GROUP BY b.id_tecnico
            ORDER BY jogos DESC, aproveitamento_pct DESC NULLS LAST
        """, cache_key=f"stats_tec_v5_{campeonato_id}_{temporada}")

        mapas = _mapas_nomes()
        mapa_nac_tec = _carregar_mapa_nacionalidades_tecnicos()
        out = []
        for r in rows:
            tid = int(r["id_tecnico"])
            cid = r.get("id_clube")
            cl_nome = _nome_clube(cid, r.get("clube"), mapas) or ""
            # Usa SOMENTE nacionalidade real (Wikidata/ex-jogador) — nunca infere pelo país do clube
            nac = mapa_nac_tec.get(tid) or r.get("nacionalidade_jog") or ""
            form = (r.get("formacao_preferida") or "").strip() or None
            cids = frozenset(int(c) for c in (r.get("clubes_ids") or []) if c is not None)
            out.append({
                "id_tecnico": tid,
                "nome_tecnico": r.get("nome_tecnico") or "",
                "_nome_l": (r.get("nome_tecnico") or "").lower(),
                "id_clube": int(cid) if cid is not None else None,
                "clube": cl_nome,
                "_clube_l": cl_nome.lower(),
                "_clubes_set": cids,
                "campeonato": r.get("campeonato") or "",
                "nacionalidade": nac or None,
                "_nac_l": nac.lower(),
                "formacao_preferida": form,
                "jogos": int(r.get("jogos") or 0),
                "vitorias": int(r.get("vitorias") or 0),
                "empates": int(r.get("empates") or 0),
                "derrotas": int(r.get("derrotas") or 0),
                "gols_pro": int(r.get("gols_pro") or 0),
                "gols_contra": int(r.get("gols_contra") or 0),
                "aproveitamento_pct": r.get("aproveitamento_pct"),
                "idade_media_escalada": r.get("idade_media_escalada"),
                "pct_min_sub23": r.get("pct_min_sub23"),
            })
        return out

    return db.cached_compute(f"catalogo_tecnicos_mem_v7_{campeonato_id}_{temporada}", _load, persist_disk=True)


def _formatar_tecnico(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id_tecnico": r["id_tecnico"],
        "nome_tecnico": r["nome_tecnico"],
        "id_clube": r["id_clube"],
        "clube": r["clube"],
        "campeonato": r["campeonato"],
        "nacionalidade": r["nacionalidade"],
        "formacao_preferida": r.get("formacao_preferida"),
        "jogos": r["jogos"],
        "vitorias": r["vitorias"],
        "empates": r["empates"],
        "derrotas": r["derrotas"],
        "gols_pro": r["gols_pro"],
        "gols_contra": r["gols_contra"],
        "aproveitamento_pct": r["aproveitamento_pct"],
        "idade_media_escalada": r["idade_media_escalada"],
        "pct_min_sub23": r["pct_min_sub23"],
        "url_foto": db.img_tecnico(r["id_tecnico"]),
        "url_escudo": db.img_clube(r["id_clube"]),
    }


def stats_tecnicos(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    busca_tecnico: str | None = None,
    busca_clube: str | None = None,
    nacionalidade: str | None = None,
    min_jogos: int = 3,
    limite: int = 150,
) -> list[dict[str, Any]]:
    rows = _carregar_base_tecnicos(campeonato_id=campeonato_id, temporada=temporada)
    mapas = _mapas_nomes()
    q_tec = (busca_tecnico or "").strip().lower()
    q_cl = (busca_clube or "").strip().lower()
    q_nac = (nacionalidade or "").strip().lower()
    clubes_match_ids = frozenset(cid for cid, cname in mapas["clubes"].items() if q_cl in (cname or "").lower()) if q_cl else None

    filtrados = [
        r for r in rows
        if (not min_jogos or r["jogos"] >= min_jogos)
        and (not q_tec or q_tec in r["_nome_l"])
        and (not q_cl or q_cl in r["_clube_l"] or (clubes_match_ids and not clubes_match_ids.isdisjoint(r["_clubes_set"])))
        and (not q_nac or q_nac in r["_nac_l"])
    ]
    filtrados.sort(key=lambda x: (x["aproveitamento_pct"] if x["aproveitamento_pct"] is not None else -1.0, x["jogos"]), reverse=True)
    corte = filtrados[:limite] if limite else filtrados
    return [_formatar_tecnico(r) for r in corte]


# =============================================================================
# 6. CATÁLOGOS PAGINADOS (50 POR PÁGINA): JOGADORES & TÉCNICOS
# =============================================================================

def _carregar_catalogo_jogadores() -> dict[str, Any]:
    """Carrega e cacheia o catálogo completo de todos os jogadores (em memória + disco .pkl)."""
    def _load():
        t_ej = db.tbl("estatisticas_jogadores")
        t_j = db.tbl("jogos")
        t_jog = db.tbl("jogadores")

        rows = db.query(f"""
            WITH base AS (
              SELECT
                ej.id_jogador,
                ej.nome_jogador,
                ej.id_clube,
                ej.clube,
                ej.posicao,
                ej.nacionalidade,
                ej.altura_cm,
                ej.idade_na_partida,
                ej.data_partida,
                ej.id_jogo,
                ej.minutos_jogados,
                ej.rating,
                ej.gols,
                ej.gols_sofridos,
                ej.assistencias,
                ej.xg,
                ej.xa,
                CASE WHEN j.id_campeonato IN ({SELECAO_COMP_SQL}) THEN 1 ELSE 0 END AS eh_selecao
              FROM {t_ej} ej
              LEFT JOIN {t_j} j ON j.id_jogo = ej.id_jogo
              WHERE ej.id_jogador IS NOT NULL
            ),
            agg AS (
              SELECT
                id_jogador,
                ANY_VALUE(nome_jogador) AS nome_jogador,
                arg_max(id_clube, data_partida) FILTER (WHERE eh_selecao = 0) AS id_clube_atual,
                arg_max(clube, data_partida) FILTER (WHERE eh_selecao = 0) AS clube_atual,
                arg_max(id_clube, data_partida) AS id_ultimo_time,
                arg_max(clube, data_partida) AS ultimo_time,
                list(DISTINCT id_clube) FILTER (WHERE id_clube IS NOT NULL) AS clubes_ids,
                arg_max(posicao, data_partida) FILTER (WHERE posicao IS NOT NULL) AS posicao,
                arg_max(nacionalidade, data_partida) FILTER (WHERE nacionalidade IS NOT NULL) AS nacionalidade,
                arg_max(altura_cm, data_partida) FILTER (WHERE altura_cm IS NOT NULL) AS altura_cm,
                arg_max(idade_na_partida, data_partida) FILTER (WHERE idade_na_partida IS NOT NULL) AS ultima_idade,
                COUNT(*) AS jogos,
                COUNT(DISTINCT id_jogo) FILTER (WHERE eh_selecao = 1 AND COALESCE(minutos_jogados, 0) > 0) AS jogos_selecao,
                SUM(COALESCE(minutos_jogados, 0)) AS minutos,
                ROUND(AVG(rating), 2) AS rating,
                SUM(COALESCE(gols, 0)) AS gols,
                SUM(COALESCE(gols_sofridos, 0)) AS gols_sofridos,
                SUM(COALESCE(assistencias, 0)) AS assistencias,
                ROUND(SUM(COALESCE(xg, 0)), 2) AS xg,
                ROUND(SUM(COALESCE(xa, 0)), 2) AS xa
              FROM base
              GROUP BY id_jogador
            )
            SELECT
              a.id_jogador,
              COALESCE(jog.nome_jogador, a.nome_jogador) AS nome_jogador,
              COALESCE(a.nacionalidade, jog.nacionalidade) AS nacionalidade,
              CAST(jog.data_nascimento AS VARCHAR) AS data_nascimento,
              a.altura_cm,
              a.ultima_idade,
              a.posicao,
              COALESCE(a.id_clube_atual, a.id_ultimo_time) AS id_clube_atual,
              COALESCE(a.clube_atual, a.ultimo_time) AS clube_atual,
              a.clubes_ids,
              a.jogos,
              a.jogos_selecao,
              a.minutos,
              a.rating,
              a.gols,
              a.gols_sofridos,
              a.assistencias,
              a.xg,
              a.xa
            FROM agg a
            LEFT JOIN {t_jog} jog ON jog.id_jogador = a.id_jogador
            ORDER BY a.jogos DESC, a.rating DESC NULLS LAST
        """, cache_key="catalogo_jogadores_v2")

        mapas = _mapas_nomes()
        lista = []
        nacs_set: set[str] = set()
        pos_set: set[str] = set()
        clubes_count: dict[str, int] = {}

        for r in rows:
            cid = r.get("id_clube_atual")
            cl_nome = _nome_clube(cid, r.get("clube_atual"), mapas) or ""
            nac = (r.get("nacionalidade") or "").strip() or None
            pos = (r.get("posicao") or "").strip() or None
            if nac:
                nacs_set.add(nac)
            if pos:
                pos_set.add(pos)
            if cl_nome:
                clubes_count[cl_nome] = clubes_count.get(cl_nome, 0) + 1
            cids_set = frozenset(int(c) for c in (r.get("clubes_ids") or []) if c is not None)
            lista.append({
                "id_jogador": int(r["id_jogador"]),
                "nome_jogador": r.get("nome_jogador") or f"Jogador #{r['id_jogador']}",
                "nome_lower": (r.get("nome_jogador") or "").lower(),
                "nacionalidade": nac,
                "nacionalidade_lower": (nac or "").lower(),
                "idade": _calc_idade(r.get("data_nascimento"), r.get("ultima_idade")),
                "altura_cm": int(r["altura_cm"]) if r.get("altura_cm") is not None else None,
                "posicao": pos,
                "id_clube_atual": int(cid) if cid is not None else None,
                "clube_atual": cl_nome,
                "clube_atual_lower": cl_nome.lower(),
                "clubes_ids_set": cids_set,
                "jogos": int(r.get("jogos") or 0),
                "jogos_selecao": int(r.get("jogos_selecao") or 0),
                "minutos": int(r.get("minutos") or 0),
                "rating": float(r["rating"]) if r.get("rating") is not None else None,
                "gols": int(r.get("gols") or 0),
                "gols_sofridos": int(r.get("gols_sofridos") or 0),
                "assistencias": int(r.get("assistencias") or 0),
                "xg": float(r["xg"]) if r.get("xg") is not None else 0.0,
                "xa": float(r["xa"]) if r.get("xa") is not None else 0.0,
            })

        clubes_sug = sorted(clubes_count.keys(), key=lambda x: (-clubes_count[x], x))
        return {
            "lista": lista,
            "nacionalidades": sorted(nacs_set),
            "posicoes": sorted(pos_set),
            "clubes": clubes_sug[:1500],
        }

    return db.cached_compute("catalogo_jogadores_mem_v3", _load, persist_disk=True)


def listar_jogadores_paginado(
    *,
    nome: str | None = None,
    nacionalidade: str | None = None,
    posicao: str | None = None,
    clube_atual: str | None = None,
    clube_passagem: str | None = None,
    ordenar: str = "jogos",
    ordem: str = "desc",
    pagina: int = 1,
    por_pagina: int = 50,
    incluir_filtros: bool = True,
) -> dict[str, Any]:
    cat = _carregar_catalogo_jogadores()
    lista = cat["lista"]

    q_nome = (nome or "").strip().lower()
    q_nac = (nacionalidade or "").strip().lower()
    q_pos = (posicao or "").strip()
    q_cl_atual = (clube_atual or "").strip().lower()
    q_cl_pass = (clube_passagem or "").strip().lower()
    tem_filtro = bool(q_nome or q_nac or q_pos or q_cl_atual or q_cl_pass)

    if not tem_filtro:
        filtrados = lista
    else:
        passagem_ids: frozenset[int] | None = None
        if q_cl_pass:
            mapas = _mapas_nomes()
            passagem_ids = frozenset(cid for cid, cname in mapas["clubes"].items() if q_cl_pass in (cname or "").lower())
            if not passagem_ids:
                filtrados = []
            else:
                filtrados = [
                    p for p in lista
                    if (not q_nome or q_nome in p["nome_lower"])
                    and (not q_nac or q_nac in p["nacionalidade_lower"])
                    and (not q_pos or p["posicao"] == q_pos)
                    and (not q_cl_atual or q_cl_atual in p["clube_atual_lower"])
                    and not passagem_ids.isdisjoint(p["clubes_ids_set"])
                ]
        else:
            filtrados = [
                p for p in lista
                if (not q_nome or q_nome in p["nome_lower"])
                and (not q_nac or q_nac in p["nacionalidade_lower"])
                and (not q_pos or p["posicao"] == q_pos)
                and (not q_cl_atual or q_cl_atual in p["clube_atual_lower"])
            ]

    reverso = (ordem or "desc").lower() != "asc"
    # Fast path: já vem pré-ordenado por jogos DESC!
    if not (ordenar == "jogos" and reverso):
        text_fields = {"nome_jogador", "nacionalidade", "posicao", "clube_atual"}
        if ordenar in text_fields:
            filtrados = sorted(filtrados, key=lambda x: (0 if x.get(ordenar) else 1, (x.get(ordenar) or "").lower()), reverse=reverso)
        else:
            num_field = ordenar if ordenar in {
                "idade", "altura_cm", "jogos", "jogos_selecao", "minutos",
                "rating", "gols", "gols_sofridos", "assistencias", "xg", "xa"
            } else "jogos"
            com_val = [x for x in filtrados if x.get(num_field) is not None]
            sem_val = [x for x in filtrados if x.get(num_field) is None]
            com_val.sort(key=lambda x: (x[num_field], x["jogos"]), reverse=reverso)
            filtrados = com_val + sem_val

    total = len(filtrados)
    por_pag = max(1, min(100, int(por_pagina)))
    total_pag = max(1, (total + por_pag - 1) // por_pag)
    pag = max(1, min(int(pagina), total_pag))
    ini = (pag - 1) * por_pag
    slice_itens = filtrados[ini:ini + por_pag]

    itens = [
        {
            "id_jogador": p["id_jogador"],
            "nome_jogador": p["nome_jogador"],
            "url_foto": db.img_jogador(p["id_jogador"]),
            "nacionalidade": p["nacionalidade"],
            "idade": p["idade"],
            "altura_cm": p["altura_cm"],
            "posicao": p["posicao"],
            "id_clube_atual": p["id_clube_atual"],
            "clube_atual": p["clube_atual"],
            "url_escudo_atual": db.img_clube(p["id_clube_atual"]),
            "jogos": p["jogos"],
            "jogos_selecao": p["jogos_selecao"],
            "minutos": p["minutos"],
            "rating": p["rating"],
            "gols": p["gols"],
            "gols_sofridos": p["gols_sofridos"],
            "assistencias": p["assistencias"],
            "xg": p["xg"],
            "xa": p["xa"],
        }
        for p in slice_itens
    ]

    resp: dict[str, Any] = {
        "itens": itens,
        "total": total,
        "pagina": pag,
        "por_pagina": por_pag,
        "total_paginas": total_pag,
        "ordenar": ordenar,
        "ordem": "desc" if reverso else "asc",
    }
    if incluir_filtros:
        resp["filtros"] = {
            "nacionalidades": cat["nacionalidades"],
            "posicoes": cat["posicoes"],
            "clubes": cat["clubes"],
        }
    return resp


def listar_tecnicos_paginado(
    *,
    nome: str | None = None,
    clube: str | None = None,
    nacionalidade: str | None = None,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    ordenar: str = "jogos",
    ordem: str = "desc",
    pagina: int = 1,
    por_pagina: int = 50,
) -> dict[str, Any]:
    rows = _carregar_base_tecnicos(campeonato_id=campeonato_id, temporada=temporada)
    q_tec = (nome or "").strip().lower()
    q_cl = (clube or "").strip().lower()
    q_nac = (nacionalidade or "").strip().lower()

    if not (q_tec or q_cl or q_nac):
        todos = rows
    else:
        clubes_match_ids = None
        if q_cl:
            mapas = _mapas_nomes()
            clubes_match_ids = frozenset(cid for cid, cname in mapas["clubes"].items() if q_cl in (cname or "").lower())
        todos = [
            r for r in rows
            if (not q_tec or q_tec in r["_nome_l"])
            and (not q_cl or q_cl in r["_clube_l"] or (clubes_match_ids and not clubes_match_ids.isdisjoint(r["_clubes_set"])))
            and (not q_nac or q_nac in r["_nac_l"])
        ]

    reverso = (ordem or "desc").lower() != "asc"
    if not (ordenar == "jogos" and reverso):
        text_fields = {"nome_tecnico", "clube", "nacionalidade", "campeonato", "formacao_preferida"}
        if ordenar in text_fields:
            todos = sorted(todos, key=lambda x: ((x.get(ordenar) or "").lower()), reverse=reverso)
        else:
            num_field = ordenar if ordenar in {
                "jogos", "vitorias", "empates", "derrotas", "gols_pro", "gols_contra",
                "aproveitamento_pct", "idade_media_escalada", "pct_min_sub23"
            } else "jogos"
            com_val = [x for x in todos if x.get(num_field) is not None]
            sem_val = [x for x in todos if x.get(num_field) is None]
            com_val.sort(key=lambda x: (x[num_field], x["jogos"]), reverse=reverso)
            todos = com_val + sem_val

    total = len(todos)
    por_pag = max(1, min(100, int(por_pagina)))
    total_pag = max(1, (total + por_pag - 1) // por_pag)
    pag = max(1, min(int(pagina), total_pag))
    ini = (pag - 1) * por_pag

    return {
        "itens": [_formatar_tecnico(r) for r in todos[ini:ini + por_pag]],
        "total": total,
        "pagina": pag,
        "por_pagina": por_pag,
        "total_paginas": total_pag,
        "ordenar": ordenar,
        "ordem": "desc" if reverso else "asc",
        "ligas": listar_ligas(),
    }


_EC_AVG_COLS = (
    "rating", "posse_bola_pct", "xg", "xgot", "xg_bola_rolando", "xg_bola_parada",
    "xg_sem_penaltis", "xg_contra", "total_finalizacoes", "finalizacoes_no_gol",
    "finalizacoes_fora", "finalizacoes_bloqueadas", "bolas_na_trave",
    "finalizacoes_dentro_area", "finalizacoes_fora_area", "grandes_chances_criadas",
    "grandes_chances_convertidas", "grandes_chances_perdidas", "escanteios",
    "entradas_terco_final", "toques_area_adversaria", "impedimentos",
    "total_passes", "passes_certos", "passes_proprio_campo", "passes_campo_adversario",
    "passes_terco_final_certos", "total_passes_terco_final", "passes_profundidade_certos",
    "bolas_longas_certas", "total_bolas_longas", "cruzamentos_certos", "total_cruzamentos",
    "dribles_certos", "total_dribles", "arremessos_laterais",
    "duelos_ganhos_pct", "duelos_terrestres_ganhos", "total_duelos_terrestres",
    "duelos_aereos_ganhos", "total_duelos_aereos", "faltas_cometidas", "tiros_livres",
    "cartoes_amarelos", "cartoes_vermelhos", "faltas_sofridas_terco_final", "desarmado",
    "desarmes", "desarmes_ganhos", "desarmes_ganhos_pct", "interceptacoes",
    "recuperacoes_bola", "cortes", "erros_finalizacao", "erros_gol",
    "defesas_goleiro", "grandes_defesas", "gols_evitados", "penaltis_defendidos",
    "saidas_alto_seguras", "socos_bola", "tiros_de_meta",
    "distancia_percorrida_km", "sprints", "meters_covered_high_speed_running",
    "meters_covered_sprinting", "top_speed",
)


def _obter_linhas_tecnico(tid: int) -> dict[str, Any]:
    t_tec = db.tbl("tecnicos")
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")

    sql_jogos = f"""
        SELECT
          t.id_tecnico,
          t.nome_tecnico,
          t.id_jogo,
          t.mando,
          t.id_clube,
          t.clube,
          CAST(j.data_partida AS VARCHAR) AS data_partida,
          j.id_campeonato,
          j.campeonato,
          j.temporada,
          j.fase_rodada,
          j.id_mandante, j.mandante, j.gols_mandante, j.formacao_mandante,
          j.id_visitante, j.visitante, j.gols_visitante, j.formacao_visitante,
          ec.rating,
          ec.posse_bola_pct,
          ec.xg, ec.xgot, ec.xg_bola_rolando, ec.xg_bola_parada, ec.xg_sem_penaltis,
          ec_adv.xg AS xg_contra,
          ec_adv.total_finalizacoes AS finalizacoes_contra,
          ec.total_finalizacoes, ec.finalizacoes_no_gol, ec.finalizacoes_fora,
          ec.finalizacoes_bloqueadas, ec.bolas_na_trave, ec.finalizacoes_dentro_area,
          ec.finalizacoes_fora_area, ec.grandes_chances_criadas, ec.grandes_chances_convertidas,
          ec.grandes_chances_perdidas, ec.escanteios, ec.entradas_terco_final,
          ec.toques_area_adversaria, ec.impedimentos,
          ec.total_passes, ec.passes_certos, ec.passes_proprio_campo, ec.passes_campo_adversario,
          ec.passes_terco_final_certos, ec.total_passes_terco_final, ec.passes_profundidade_certos,
          ec.bolas_longas_certas, ec.total_bolas_longas, ec.cruzamentos_certos, ec.total_cruzamentos,
          ec.dribles_certos, ec.total_dribles, ec.arremessos_laterais,
          ec.duelos_ganhos_pct, ec.duelos_terrestres_ganhos, ec.total_duelos_terrestres,
          ec.duelos_aereos_ganhos, ec.total_duelos_aereos, ec.faltas_cometidas, ec.tiros_livres,
          ec.cartoes_amarelos, ec.cartoes_vermelhos, ec.faltas_sofridas_terco_final, ec.desarmado,
          ec.desarmes, ec.desarmes_ganhos, ec.desarmes_ganhos_pct, ec.interceptacoes,
          ec.recuperacoes_bola, ec.cortes, ec.erros_finalizacao, ec.erros_gol,
          ec.defesas_goleiro, ec.grandes_defesas, ec.gols_evitados, ec.penaltis_defendidos,
          ec.saidas_alto_seguras, ec.socos_bola, ec.tiros_de_meta,
          ec.distancia_percorrida_km, ec.sprints,
          ec.meters_covered_high_speed_running, ec.meters_covered_sprinting, ec.top_speed
        FROM {t_tec} t
        JOIN {t_j} j ON j.id_jogo = t.id_jogo
        LEFT JOIN {t_ec} ec
          ON ec.id_jogo = t.id_jogo AND ec.id_clube = t.id_clube AND ec.periodo = 'Completo'
        LEFT JOIN {t_ec} ec_adv
          ON ec_adv.id_jogo = t.id_jogo AND ec_adv.id_clube <> t.id_clube AND ec_adv.periodo = 'Completo'
        WHERE t.id_tecnico = {db.sql_int(tid)}
        ORDER BY j.data_partida DESC, t.id_jogo DESC
    """
    sql_idade = f"""
        SELECT
          ej.id_jogo,
          ej.id_clube,
          AVG(ej.idade_na_partida) AS idade_media_jogo,
          CASE
            WHEN SUM(ej.minutos_jogados) IS NULL OR SUM(ej.minutos_jogados) = 0 THEN NULL
            ELSE SUM(CASE WHEN ej.idade_na_partida <= 23 THEN ej.minutos_jogados ELSE 0 END) * 100.0 / SUM(ej.minutos_jogados)
          END AS pct_u23_jogo
        FROM {t_ej} ej
        WHERE ej.id_jogo IN (SELECT id_jogo FROM {t_tec} WHERE id_tecnico = {db.sql_int(tid)})
        GROUP BY 1, 2
    """
    return db.run_parallel({
        "jogos": lambda: db.query(sql_jogos, cache_key=f"tec_raw_jogos_v2_{tid}"),
        "idades": lambda: db.query(sql_idade, cache_key=f"tec_raw_idades_v1_{tid}"),
    })


def detalhe_tecnico(
    id_tecnico: int,
    temporada: str | None = None,
    clube_id: int | None = None,
) -> dict[str, Any] | None:
    tid = int(id_tecnico)
    raw = _obter_linhas_tecnico(tid)
    all_rows = raw["jogos"] or []
    if not all_rows:
        return None

    idade_map = {
        (int(r["id_jogo"]), int(r["id_clube"])): (r.get("idade_media_jogo"), r.get("pct_u23_jogo"))
        for r in (raw["idades"] or [])
        if r.get("id_jogo") is not None and r.get("id_clube") is not None
    }

    mapas = _mapas_nomes()
    mapa_nac_tec = _carregar_mapa_nacionalidades_tecnicos()
    selecao_set = set(SELECAO_COMP_IDS)

    nome_tec = all_rows[0].get("nome_tecnico") or f"Técnico #{tid}"
    nacionalidade = mapa_nac_tec.get(tid)

    # 1. Metadados gerais de carreira (sem filtro)
    temps_set: set[str] = set()
    clubes_all: dict[int, dict[str, Any]] = {}
    form_counts_all: dict[str, int] = {}
    jogos_selecao = 0
    nome_selecao = None
    id_cl_atual = None
    cl_atual_nome = None

    for r in all_rows:
        cid = r.get("id_clube")
        cname = _nome_clube(cid, r.get("clube"), mapas) or ""
        camp_id = r.get("id_campeonato")
        eh_sel = (camp_id in selecao_set) if camp_id is not None else False
        tp = r.get("temporada")
        dp = r.get("data_partida") or ""
        if tp:
            temps_set.add(tp)
        if id_cl_atual is None and cid is not None:
            id_cl_atual = int(cid)
            cl_atual_nome = cname
        if eh_sel:
            jogos_selecao += 1
            if nome_selecao is None and cname:
                nome_selecao = cname

        eh_casa = (r.get("mando") == "Casa")
        form = ((r.get("formacao_mandante") if eh_casa else r.get("formacao_visitante")) or "").strip()
        if form:
            form_counts_all[form] = form_counts_all.get(form, 0) + 1

        if cid is not None:
            cid_i = int(cid)
            ci = clubes_all.get(cid_i)
            if ci is None:
                ci = {
                    "id_clube": cid_i, "clube": cname, "url_escudo": db.img_clube(cid_i),
                    "eh_selecao": eh_sel, "jogos": 0, "primeira_data": dp, "ultima_data": dp,
                }
                clubes_all[cid_i] = ci
            if eh_sel:
                ci["eh_selecao"] = True
            ci["jogos"] += 1
            if dp and (not ci["primeira_data"] or dp < ci["primeira_data"]):
                ci["primeira_data"] = dp
            if dp and dp > ci["ultima_data"]:
                ci["ultima_data"] = dp

    formacao_preferida = max(form_counts_all.items(), key=lambda kv: kv[1])[0] if form_counts_all else None
    opcoes_temporadas = sorted(temps_set, reverse=True)
    opcoes_clubes = sorted(clubes_all.values(), key=lambda x: (-x["jogos"], x["clube"]))

    # 2. Aplica filtros (temporada / clube_id) em memória (< 3ms!)
    rows_f = [
        r for r in all_rows
        if (not temporada or r.get("temporada") == temporada)
        and (not clube_id or (r.get("id_clube") is not None and int(r["id_clube"]) == int(clube_id)))
    ]

    # Helpers de acumulação
    def _novo_bucket() -> dict[str, Any]:
        return {
            "jogos": 0, "jogos_placar": 0, "vitorias": 0, "empates": 0, "derrotas": 0,
            "gols_pro": 0, "gols_contra": 0, "clean_sheets": 0, "clean_goals": 0,
            "jogos_marcando": 0, "ambos_clean": 0, "zero_a_zero": 0,
            "_rat_sum": 0.0, "_rat_n": 0, "_xg_sum": 0.0, "_xg_n": 0,
            "_xgc_sum": 0.0, "_xgc_n": 0, "_posse_sum": 0.0, "_posse_n": 0,
        }

    def _add_bucket(b: dict[str, Any], gp: int | None, gc: int | None, r: dict[str, Any]) -> None:
        b["jogos"] += 1
        if gp is not None and gc is not None:
            b["jogos_placar"] += 1
            b["gols_pro"] += gp
            b["gols_contra"] += gc
            if gp > gc:
                b["vitorias"] += 1
            elif gp == gc:
                b["empates"] += 1
            else:
                b["derrotas"] += 1
            nao_sofreu = (gc == 0)
            nao_marcou = (gp == 0)
            if nao_sofreu:
                b["clean_sheets"] += 1
            if nao_marcou:
                b["clean_goals"] += 1
            else:
                b["jogos_marcando"] += 1
            if nao_sofreu and not nao_marcou:
                b["ambos_clean"] += 1
            if gp == 0 and gc == 0:
                b["zero_a_zero"] += 1
        if r.get("rating") is not None:
            b["_rat_sum"] += float(r["rating"])
            b["_rat_n"] += 1
        if r.get("xg") is not None:
            b["_xg_sum"] += float(r["xg"])
            b["_xg_n"] += 1
        if r.get("xg_contra") is not None:
            b["_xgc_sum"] += float(r["xg_contra"])
            b["_xgc_n"] += 1
        if r.get("posse_bola_pct") is not None:
            b["_posse_sum"] += float(r["posse_bola_pct"])
            b["_posse_n"] += 1

    def _fechar_bucket(b: dict[str, Any]) -> dict[str, Any]:
        jp = b["jogos_placar"]
        pts = b["vitorias"] * 3 + b["empates"]
        return {
            "jogos": b["jogos"],
            "vitorias": b["vitorias"],
            "empates": b["empates"],
            "derrotas": b["derrotas"],
            "pontos": pts,
            "pontos_por_jogo": round(pts / jp, 2) if jp else None,
            "aproveitamento_pct": round(pts * 100.0 / (jp * 3), 1) if jp else None,
            "gols_pro": b["gols_pro"],
            "gols_contra": b["gols_contra"],
            "saldo_gols": b["gols_pro"] - b["gols_contra"],
            "gols_pro_jogo": round(b["gols_pro"] / jp, 2) if jp else None,
            "gols_contra_jogo": round(b["gols_contra"] / jp, 2) if jp else None,
            "clean_sheets": b["clean_sheets"],
            "clean_sheets_pct": round(b["clean_sheets"] * 100.0 / jp, 1) if jp else None,
            "clean_goals": b["clean_goals"],
            "clean_goals_pct": round(b["clean_goals"] * 100.0 / jp, 1) if jp else None,
            "jogos_marcando": b["jogos_marcando"],
            "ambos_clean": b["ambos_clean"],
            "zero_a_zero": b["zero_a_zero"],
            "rating": round(b["_rat_sum"] / b["_rat_n"], 2) if b["_rat_n"] else None,
            "xg_total": round(b["_xg_sum"], 2) if b["_xg_n"] else None,
            "xg_medio": round(b["_xg_sum"] / b["_xg_n"], 2) if b["_xg_n"] else None,
            "xg_contra_medio": round(b["_xgc_sum"] / b["_xgc_n"], 2) if b["_xgc_n"] else None,
            "posse_media": round(b["_posse_sum"] / b["_posse_n"], 1) if b["_posse_n"] else None,
        }

    total_b = _novo_bucket()
    por_temp_map: dict[str, dict[str, Any]] = {}
    por_clube_map: dict[int, dict[str, Any]] = {}
    por_form_map: dict[str, dict[str, Any]] = {}
    por_comp_map: dict[tuple[Any, str], dict[str, Any]] = {}

    # Acumuladores das 75 colunas de estatisticas_coletivas
    ec_sums: dict[str, float] = {c: 0.0 for c in _EC_AVG_COLS}
    ec_cnts: dict[str, int] = {c: 0 for c in _EC_AVG_COLS}
    ec_max_top_speed: float | None = None
    rats_list: list[float] = []
    idades_list: list[float] = []
    u23_list: list[float] = []
    partidas = []

    for r in rows_f:
        eh_casa = (r.get("mando") == "Casa")
        gm, gv = r.get("gols_mandante"), r.get("gols_visitante")
        gp = int(gm) if (eh_casa and gm is not None) else (int(gv) if (not eh_casa and gv is not None) else None)
        gc = int(gv) if (eh_casa and gv is not None) else (int(gm) if (not eh_casa and gm is not None) else None)

        _add_bucket(total_b, gp, gc, r)

        tp = r.get("temporada")
        if tp:
            tb = por_temp_map.setdefault(tp, _novo_bucket())
            _add_bucket(tb, gp, gc, r)

        cid = r.get("id_clube")
        cname = _nome_clube(cid, r.get("clube"), mapas) or ""
        eh_sel = (r.get("id_campeonato") in selecao_set) if r.get("id_campeonato") is not None else False
        if cid is not None:
            cid_i = int(cid)
            cb = por_clube_map.get(cid_i)
            if cb is None:
                cb = _novo_bucket()
                cb["id_clube"] = cid_i
                cb["clube"] = cname
                cb["url_escudo"] = db.img_clube(cid_i)
                cb["eh_selecao"] = eh_sel
                por_clube_map[cid_i] = cb
            _add_bucket(cb, gp, gc, r)

        form = ((r.get("formacao_mandante") if eh_casa else r.get("formacao_visitante")) or "").strip()
        if form:
            fb = por_form_map.setdefault(form, _novo_bucket())
            _add_bucket(fb, gp, gc, r)

        ckey = (r.get("id_campeonato"), r.get("campeonato") or "Outras Competições")
        comp_b = por_comp_map.get(ckey)
        if comp_b is None:
            comp_b = _novo_bucket()
            comp_b["id_campeonato"] = r.get("id_campeonato")
            comp_b["campeonato"] = r.get("campeonato") or "Outras Competições"
            comp_b["url_liga"] = db.img_liga(r.get("id_campeonato"))
            comp_b["_clubes"] = {}
            por_comp_map[ckey] = comp_b
        _add_bucket(comp_b, gp, gc, r)
        if cname:
            c_ent = comp_b["_clubes"].get(cname)
            if c_ent is None:
                c_ent = {"id_clube": cid, "clube": cname, "url_escudo": db.img_clube(cid), "jogos": 0}
                comp_b["_clubes"][cname] = c_ent
            c_ent["jogos"] += 1

        if r.get("rating") is not None:
            rats_list.append(float(r["rating"]))

        for col in _EC_AVG_COLS:
            val = r.get(col)
            if val is not None:
                fv = float(val)
                ec_sums[col] += fv
                ec_cnts[col] += 1
                if col == "top_speed" and (ec_max_top_speed is None or fv > ec_max_top_speed):
                    ec_max_top_speed = fv

        id_j_i = int(r["id_jogo"]) if r.get("id_jogo") is not None else None
        if id_j_i is not None and cid is not None and (id_j_i, int(cid)) in idade_map:
            im, u23 = idade_map[(id_j_i, int(cid))]
            if im is not None:
                idades_list.append(float(im))
            if u23 is not None:
                u23_list.append(float(u23))

        mand = _nome_clube(r.get("id_mandante"), r.get("mandante"), mapas)
        vis = _nome_clube(r.get("id_visitante"), r.get("visitante"), mapas)
        id_adv = r.get("id_visitante") if eh_casa else r.get("id_mandante")
        adv = vis if eh_casa else mand
        res_letra = "V" if (gp is not None and gc is not None and gp > gc) else ("E" if (gp is not None and gc is not None and gp == gc) else ("D" if (gp is not None and gc is not None) else "—"))
        partidas.append({
            "id_jogo": r.get("id_jogo"),
            "data_partida": r.get("data_partida"),
            "campeonato": r.get("campeonato"),
            "temporada": tp,
            "mando": r.get("mando"),
            "id_clube": cid, "clube": cname, "escudo_clube": db.img_clube(cid),
            "id_adversario": id_adv, "adversario": adv, "escudo_adversario": db.img_clube(id_adv),
            "mandante": mand, "visitante": vis,
            "gols_mandante": gm, "gols_visitante": gv,
            "gols_pro": gp, "gols_contra": gc,
            "resultado": res_letra,
            "formacao": form or None,
            "rating": round(float(r["rating"]), 2) if r.get("rating") is not None else None,
            "posse_bola_pct": round(float(r["posse_bola_pct"]), 1) if r.get("posse_bola_pct") is not None else None,
            "xg": round(float(r["xg"]), 2) if r.get("xg") is not None else None,
            "xg_contra": round(float(r["xg_contra"]), 2) if r.get("xg_contra") is not None else None,
            "finalizacoes": int(r["total_finalizacoes"]) if r.get("total_finalizacoes") is not None else None,
            "distancia_km": round(float(r["distancia_percorrida_km"]), 1) if r.get("distancia_percorrida_km") is not None else None,
        })

    resumo = _fechar_bucket(total_b)
    resumo["rating_max"] = round(max(rats_list), 2) if rats_list else None
    resumo["rating_min"] = round(min(rats_list), 2) if rats_list else None
    resumo["idade_media_escalada"] = round(sum(idades_list) / len(idades_list), 1) if idades_list else None
    resumo["pct_min_sub23"] = round(sum(u23_list) / len(u23_list), 1) if u23_list else None

    por_temporada = []
    for tp in sorted(por_temp_map.keys()):
        item = _fechar_bucket(por_temp_map[tp])
        item["temporada"] = tp
        por_temporada.append(item)

    por_clube = []
    for cid_i, cb in por_clube_map.items():
        item = _fechar_bucket(cb)
        item["id_clube"] = cb["id_clube"]
        item["clube"] = cb["clube"]
        item["url_escudo"] = cb["url_escudo"]
        item["eh_selecao"] = cb["eh_selecao"]
        por_clube.append(item)
    # Ordenado por pontos por jogo DESC por padrão
    por_clube.sort(key=lambda x: (x["pontos_por_jogo"] if x["pontos_por_jogo"] is not None else -1.0, x["jogos"]), reverse=True)

    por_formacao = []
    for form, fb in por_form_map.items():
        item = _fechar_bucket(fb)
        item["formacao"] = form
        por_formacao.append(item)
    por_formacao.sort(key=lambda x: (x["jogos"], x["aproveitamento_pct"] or 0.0), reverse=True)

    por_competicao = []
    for comp_b in por_comp_map.values():
        item = _fechar_bucket(comp_b)
        clubes_det = sorted(comp_b["_clubes"].values(), key=lambda x: (-x["jogos"], x["clube"]))
        item["id_campeonato"] = comp_b["id_campeonato"]
        item["campeonato"] = comp_b["campeonato"]
        item["url_liga"] = comp_b["url_liga"]
        item["id_clube"] = clubes_det[0]["id_clube"] if clubes_det else None
        item["clube"] = clubes_det[0]["clube"] if clubes_det else ""
        item["url_escudo"] = clubes_det[0]["url_escudo"] if clubes_det else None
        item["qtd_clubes"] = len(clubes_det)
        item["clubes_lista"] = clubes_det
        por_competicao.append(item)
    por_competicao.sort(key=lambda x: (x["jogos"], x["pontos"]), reverse=True)

    # Estatísticas coletivas médias e totais completas
    ec_medias = {c: (round(ec_sums[c] / ec_cnts[c], 2) if ec_cnts[c] else None) for c in _EC_AVG_COLS}
    ec_totais = {c: (round(ec_sums[c], 2) if ec_cnts[c] else 0) for c in _EC_AVG_COLS}
    ec_medias["top_speed_max"] = round(ec_max_top_speed, 1) if ec_max_top_speed is not None else None
    ec_medias["jogos_com_coletivas"] = ec_cnts.get("posse_bola_pct", 0) or ec_cnts.get("total_finalizacoes", 0)
    ec_medias["jogos_com_fisico"] = ec_cnts.get("distancia_percorrida_km", 0)

    return {
        "perfil": {
            "id_tecnico": tid,
            "nome_tecnico": nome_tec,
            "url_foto": db.img_tecnico(tid),
            "nacionalidade": nacionalidade,
            "id_clube_atual": id_cl_atual,
            "clube_atual": cl_atual_nome,
            "url_escudo_atual": db.img_clube(id_cl_atual),
            "formacao_preferida": formacao_preferida,
            "jogos_selecao": jogos_selecao,
            "nome_selecao": nome_selecao,
            "total_clubes": len(opcoes_clubes),
            "total_temporadas": len(opcoes_temporadas),
        },
        "temporada_ativa": temporada,
        "clube_ativo": clube_id,
        "opcoes_temporadas": opcoes_temporadas,
        "opcoes_clubes": opcoes_clubes,
        "resumo": resumo,
        "por_temporada": por_temporada,
        "por_clube": por_clube,
        "por_formacao": por_formacao,
        "por_competicao": por_competicao,
        "estatisticas_medias": ec_medias,
        "estatisticas_totais": ec_totais,
        "partidas": partidas,
    }

