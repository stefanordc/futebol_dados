"""Enriquece a nacionalidade real dos técnicos usando:
  1. API aberta do Wikidata (P1532 nacionalidade esportiva + P27 cidadania)
  2. Tabela `jogadores` do próprio banco (ex-jogadores que viraram técnicos)

Salva o resultado em `data/tecnicos_nacionalidades.json` (mapeado por id_tecnico).
Nunca infere nacionalidade pelo país do clube onde o treinador trabalha.
"""

from __future__ import annotations

import json
import os
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import httpx

WEB_DIR = Path(__file__).resolve().parents[1]
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

import db  # noqa: E402

OUT_PATH = WEB_DIR / "data" / "tecnicos_nacionalidades.json"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "Accept": "application/sparql-results+json",
    "User-Agent": "ScoutMatchAnalytics/1.0 (https://github.com/stefanordc/futebol_dados) httpx/0.27",
}

NORMALIZAR_PAIS = {
    "Países Baixos": "Holanda",
    "Reino dos Países Baixos": "Holanda",
    "Estados Unidos da América": "Estados Unidos",
    "Chéquia": "República Tcheca",
    "República Checa": "República Tcheca",
    "República Popular da China": "China",
    "Federação da Rússia": "Rússia",
    "República da Irlanda": "Irlanda",
    "República da Coreia": "Coreia do Sul",
    "República Democrática Popular da Coreia": "Coreia do Norte",
    "República Islâmica do Irã": "Irã",
    "Irão": "Irã",
    "República Democrática do Congo": "RD Congo",
    "República do Congo": "Congo",
    "Macedónia do Norte": "Macedônia do Norte",
    "Bósnia e Hercegovina": "Bósnia e Herzegovina",
    "Roménia": "Romênia",
    "Polónia": "Polônia",
    "Eslovénia": "Eslovênia",
    "Estónia": "Estônia",
    "Letónia": "Letônia",
    "Lituânia": "Lituânia",
    "Arménia": "Armênia",
    "Ucrânia": "Ucrânia",
    "Colômbia": "Colômbia",
    "Espanha": "Espanha",
    "Inglaterra": "Inglaterra",
    "Escócia": "Escócia",
    "País de Gales": "País de Gales",
    "Irlanda do Norte": "Irlanda do Norte",
    "Gales": "País de Gales",
    "União Soviética": "Rússia",
    "Iugoslávia": "Sérvia",
    "Jugoslávia": "Sérvia",
    "República Socialista Federativa da Jugoslávia": "Sérvia",
    "República Federal da Alemanha": "Alemanha",
    "Alemanha Ocidental": "Alemanha",
    "Alemanha Oriental": "Alemanha",
    "Tchecoslováquia": "República Tcheca",
    "Checoslováquia": "República Tcheca",
    "Áustria-Hungria": "Áustria",
    "República da Macedónia": "Macedônia do Norte",
    "Costa do Marfim": "Costa do Marfim",
    "Cabo Verde": "Cabo Verde",
    "Camarões": "Camarões",
    "Guiné-Bissau": "Guiné-Bissau",
    "Guiné Equatorial": "Guiné Equatorial",
    "São Tomé e Príncipe": "São Tomé e Príncipe",
    "África do Sul": "África do Sul",
    "Nova Zelândia": "Nova Zelândia",
    "Arábia Saudita": "Arábia Saudita",
    "Emirados Árabes Unidos": "Emirados Árabes Unidos",
    "Catar": "Catar",
    "Qatar": "Catar",
    "Vietname": "Vietnã",
    "Tailândia": "Tailândia",
    "Indonésia": "Indonésia",
    "Malásia": "Malásia",
    "Singapura": "Singapura",
    "Filipinas": "Filipinas",
    "Índia": "Índia",
    "Paquistão": "Paquistão",
    "Austrália": "Austrália",
    "Japão": "Japão",
    "Canadá": "Canadá",
    "México": "México",
    "Brasil": "Brasil",
    "Argentina": "Argentina",
    "Uruguai": "Uruguai",
    "Paraguai": "Paraguai",
    "Chile": "Chile",
    "Peru": "Peru",
    "Equador": "Equador",
    "Bolívia": "Bolívia",
    "Venezuela": "Venezuela",
    "França": "França",
    "Itália": "Itália",
    "Alemanha": "Alemanha",
    "Portugal": "Portugal",
    "Bélgica": "Bélgica",
    "Suíça": "Suíça",
    "Suécia": "Suécia",
    "Noruega": "Noruega",
    "Dinamarca": "Dinamarca",
    "Finlândia": "Finlândia",
    "Islândia": "Islândia",
    "Áustria": "Áustria",
    "Grécia": "Grécia",
    "Turquia": "Turquia",
    "Croácia": "Croácia",
    "Sérvia": "Sérvia",
    "Hungria": "Hungria",
    "Eslováquia": "Eslováquia",
    "Bulgária": "Bulgária",
    "Albânia": "Albânia",
    "Montenegro": "Montenegro",
    "Geórgia": "Geórgia",
    "Israel": "Israel",
    "Marrocos": "Marrocos",
    "Argélia": "Argélia",
    "Tunísia": "Tunísia",
    "Egito": "Egito",
    "Nigéria": "Nigéria",
    "Senegal": "Senegal",
    "Gana": "Gana",
    "Mali": "Mali",
    "Angola": "Angola",
    "Moçambique": "Moçambique",
}


def norm_nome(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", (s or "").strip().lower())
        if unicodedata.category(c) != "Mn"
    )


def norm_pais(p: str | None) -> str | None:
    if not p:
        return None
    p = p.strip()
    if not p or p.startswith("Q") and p[1:].isdigit():
        return None
    return NORMALIZAR_PAIS.get(p, p)


def consultar_lote_wikidata(client: httpx.Client, nomes: list[str], usar_alt: bool = False) -> dict[str, str]:
    """Retorna {nome_norm: pais_pt} para um lote de nomes de treinadores."""
    limpos = [n.replace("\\", "").replace('"', "").strip() for n in nomes if n and n.strip()]
    if not limpos:
        return {}
    vals = " ".join(f'"{n}"@en "{n}"@pt "{n}"@es' for n in limpos)
    pred = "(rdfs:label|skos:altLabel)" if usar_alt else "rdfs:label"
    query = f"""
    SELECT DISTINCT ?label ?sportLabel ?countryLabel WHERE {{
      VALUES ?label {{ {vals} }}
      ?p {pred} ?label .
      ?p wdt:P106 wd:Q628099 .
      OPTIONAL {{ ?p wdt:P1532 ?sport . }}
      OPTIONAL {{ ?p wdt:P27 ?country . }}
      FILTER(BOUND(?sport) || BOUND(?country))
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "pt-br,pt,en". }}
    }}
    """
    for tentativa in range(3):
        try:
            r = client.post(
                "https://query.wikidata.org/sparql",
                data={"query": query},
                headers=HEADERS,
                timeout=45,
            )
            if r.status_code == 200:
                bindings = r.json().get("results", {}).get("bindings", [])
                res: dict[str, str] = {}
                for b in bindings:
                    lbl = b.get("label", {}).get("value", "")
                    k = norm_nome(lbl)
                    sport = norm_pais(b.get("sportLabel", {}).get("value"))
                    country = norm_pais(b.get("countryLabel", {}).get("value"))
                    escolhido = sport or country
                    if not escolhido:
                        continue
                    # Prefere P1532 (sport) sobre P27 (country) e evita sobrescrever específico com Reino Unido
                    if k not in res or (sport and res[k] == "Reino Unido"):
                        res[k] = escolhido
                return res
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2.5 * (tentativa + 1))
                continue
            return {}
        except Exception:
            time.sleep(2.0 * (tentativa + 1))
    return {}


def _carregar_local_ou_db() -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Lê técnicos e jogadores do cache local `.bq_cache/` instantaneamente (fallback para MotherDuck)."""
    tecs: list[dict[str, Any]] = []
    ok_t, _, cached_t = db._read_disk("catalogo_tecnicos_mem_v3_None_None", ttl=db.DEFAULT_TTL)
    if ok_t and cached_t:
        tecs = [
            {"id_tecnico": r["id_tecnico"], "nome_tecnico": r["nome_tecnico"], "jogos": r.get("jogos", 0)}
            for r in cached_t if r.get("id_tecnico") and r.get("nome_tecnico")
        ]
    else:
        ok_q, _, cached_q = db._read_disk("q:stats_tec_v3_None_None", ttl=db.DEFAULT_TTL)
        if ok_q and cached_q:
            tecs = [
                {"id_tecnico": r["id_tecnico"], "nome_tecnico": r["nome_tecnico"], "jogos": r.get("jogos", 0)}
                for r in cached_q if r.get("id_tecnico") and r.get("nome_tecnico")
            ]

    if not tecs:
        t_tec = db.tbl("tecnicos")
        tecs = db.get_client().consultar(f"""
            SELECT id_tecnico, ANY_VALUE(nome_tecnico) AS nome_tecnico, COUNT(*) AS jogos
            FROM {t_tec}
            WHERE id_tecnico IS NOT NULL AND nome_tecnico IS NOT NULL
            GROUP BY id_tecnico
            ORDER BY jogos DESC
        """)
    else:
        tecs.sort(key=lambda x: int(x.get("jogos") or 0), reverse=True)

    # Mapa de ex-jogadores (apenas nomes com nacionalidade única)
    jog_nac_map: dict[str, str] = {}
    ok_j, _, cached_j = db._read_disk("catalogo_jogadores_mem_v2", ttl=db.DEFAULT_TTL)
    if ok_j and cached_j and isinstance(cached_j, dict):
        counts: dict[str, set[str]] = {}
        for j in cached_j.get("lista") or []:
            nk = norm_nome(j.get("nome_jogador") or "")
            nac = norm_pais(j.get("nacionalidade"))
            if nk and nac:
                counts.setdefault(nk, set()).add(nac)
        jog_nac_map = {nk: next(iter(s)) for nk, s in counts.items() if len(s) == 1}
    return tecs, jog_nac_map


def main() -> None:
    existente: dict[str, str] = {}
    if OUT_PATH.is_file():
        try:
            existente = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        except Exception:
            existente = {}

    print("Carregando lista de técnicos e ex-jogadores (cache local / banco)...", flush=True)
    tecs, jog_nac_map = _carregar_local_ou_db()
    print(f"Total de técnicos distintos: {len(tecs)} | Ex-jogadores c/ nacionalidade única: {len(jog_nac_map)}", flush=True)

    # Filtra quem ainda falta resolver
    pendentes = [t for t in tecs if str(t["id_tecnico"]) not in existente]
    print(f"Pendentes para enriquecer: {len(pendentes)}", flush=True)

    # 2. Consulta Wikidata em lotes de 80 (priorizando os com mais jogos!)
    # Fazemos TODOS os técnicos com >= 5 jogos (ou até 4000 principais) primeiro para velocidade,
    # e salvamos incrementalmente a cada lote!
    alvo_wd = [t for t in pendentes if int(t["jogos"] or 0) >= 5]
    print(f"Técnicos com >= 5 jogos para consulta Wikidata: {len(alvo_wd)}")

    wd_map: dict[str, str] = {}
    with httpx.Client(follow_redirects=True) as client:
        batch_size = 110
        for i in range(0, len(alvo_wd), batch_size):
            lote = alvo_wd[i:i + batch_size]
            nomes = [t["nome_tecnico"] for t in lote]
            achados = consultar_lote_wikidata(client, nomes, usar_alt=False)
            wd_map.update(achados)

            # Para os que têm >= 30 jogos e não bateram no rdfs:label, tenta skos:altLabel (ex.: Renato Portaluppi)
            faltaram_top = [t["nome_tecnico"] for t in lote if int(t["jogos"] or 0) >= 30 and norm_nome(t["nome_tecnico"]) not in wd_map]
            if faltaram_top:
                achados_alt = consultar_lote_wikidata(client, faltaram_top, usar_alt=True)
                wd_map.update(achados_alt)

            for t in lote:
                tid = str(t["id_tecnico"])
                nk = norm_nome(t["nome_tecnico"])
                nac = wd_map.get(nk) or jog_nac_map.get(nk)
                if nac:
                    existente[tid] = nac

            if (i // batch_size) % 3 == 0 or i + batch_size >= len(alvo_wd):
                OUT_PATH.write_text(json.dumps(existente, ensure_ascii=False, indent=None, sort_keys=True), encoding="utf-8")
                print(f"  Lote {i + len(lote)}/{len(alvo_wd)} | Total resolvidos: {len(existente)}", flush=True)
            time.sleep(0.15)

    # 3. Para técnicos com < 5 jogos, aproveita o que já bateu no wd_map ou jog_nac_map
    for t in pendentes:
        tid = str(t["id_tecnico"])
        if tid in existente:
            continue
        nk = norm_nome(t["nome_tecnico"])
        nac = wd_map.get(nk) or jog_nac_map.get(nk)
        if nac:
            existente[tid] = nac

    OUT_PATH.write_text(json.dumps(existente, ensure_ascii=False, indent=None, sort_keys=True), encoding="utf-8")
    print(f"CONCLUÍDO! {len(existente)} técnicos salvos com nacionalidade real em {OUT_PATH}")


if __name__ == "__main__":
    main()
