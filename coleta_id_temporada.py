from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from teste_pode_apagar import (
    ARQUIVO_CAMPEONATOS_PADRAO,
    BASE_URL,
    ClienteSofascoreTurbo,
    tocar_bipe,
    traduzir_pais_pt,
)

# =============================================================================
# CONFIGURAÇÃO — INFORME AQUI A URL DA PRIMEIRA TEMPORADA NO SOFASCORE
# =============================================================================
URL_PRIMEIRA_TEMPORADA = "https://www.sofascore.com/pt/football/tournament/saudi-arabia/saudi-super-cup/2119#id:10697"

# Opcionais (deixe None para detectar automaticamente)
NOME_CAMPEONATO: str | None = None
PAIS_CAMPEONATO: str | None = None
DIVISAO_CAMPEONATO: int | None = None
SALVAR_NO_JSON: bool = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("coleta_id_temporada")


# =============================================================================
# PARSING DA URL E NORMALIZAÇÃO DE TEMPORADA / DIVISÃO
# =============================================================================

def extrair_info_url(url: str) -> dict[str, Any]:
    """Extrai id_torneio, id_temporada_inicial (opcional), link_base e slugs de uma URL Sofascore."""
    limpa = (url or "").strip().strip('"').strip("'")
    if not limpa:
        raise ValueError("Informe uma URL válida do Sofascore.")

    parsed = urlparse(limpa)
    partes = [p for p in parsed.path.split("/") if p]
    if not partes:
        raise ValueError(f"URL inválida: {url}")

    # Localiza o último segmento numérico do path como unique-tournament ID
    idx_id = None
    for i in range(len(partes) - 1, -1, -1):
        if partes[i].isdigit():
            idx_id = i
            break
    if idx_id is None:
        raise ValueError(f"Não foi possível identificar o ID do campeonato na URL: {url}")

    id_torneio = int(partes[idx_id])
    caminho_base = "/".join(partes[:idx_id])
    esquema = parsed.scheme or "https"
    host = parsed.netloc or "www.sofascore.com"
    link_base = f"{esquema}://{host}/{caminho_base}/"

    slug_liga = partes[idx_id - 1].lower() if idx_id >= 1 else ""
    slug_pais = partes[idx_id - 2].lower() if idx_id >= 2 else ""

    # ID da temporada inicial via fragment (#id:6075 ou #id=6075) ou query (?id=6075)
    id_temporada_inicial: int | None = None
    frag = parsed.fragment or ""
    m_frag = re.search(r"id\s*[:=]\s*(\d+)", frag)
    if m_frag:
        id_temporada_inicial = int(m_frag.group(1))
    else:
        qs = parse_qs(parsed.query)
        for chave in ("id", "season", "seasonId"):
            if chave in qs and qs[chave] and str(qs[chave][0]).isdigit():
                id_temporada_inicial = int(qs[chave][0])
                break

    return {
        "id_torneio": id_torneio,
        "id_temporada_inicial": id_temporada_inicial,
        "link_base": link_base,
        "slug_liga": slug_liga,
        "slug_pais": slug_pais,
    }


def _expandir_ano_2d(dois_digitos: str) -> int:
    n = int(dois_digitos)
    return 1900 + n if n >= 70 else 2000 + n


def normalizar_ano_temporada(year_raw: Any, name_raw: Any = None) -> str:
    """Padroniza '25/26' -> '2025/2026', '2026' -> '2026', '99/00' -> '1999/2000'."""
    texto = str(year_raw or "").strip()
    if not texto and name_raw:
        m = re.search(r"((?:19|20)?\d{2}\s*/\s*(?:19|20)?\d{2}|(?:19|20)\d{2})", str(name_raw))
        texto = m.group(1) if m else str(name_raw).strip()

    m_full = re.match(r"^(\d{4})\s*/\s*(\d{4})$", texto)
    if m_full:
        return f"{m_full.group(1)}/{m_full.group(2)}"

    m_mix = re.match(r"^(\d{4})\s*/\s*(\d{2})$", texto)
    if m_mix:
        a1 = int(m_mix.group(1))
        a2 = _expandir_ano_2d(m_mix.group(2))
        if a2 < a1:
            a2 = a1 + 1
        return f"{a1}/{a2}"

    m_short = re.match(r"^(\d{2})\s*/\s*(\d{2})$", texto)
    if m_short:
        a1 = _expandir_ano_2d(m_short.group(1))
        a2 = _expandir_ano_2d(m_short.group(2))
        if a2 < a1:
            a2 += 100
        return f"{a1}/{a2}"

    m_single = re.match(r"^(\d{4})$", texto)
    if m_single:
        return m_single.group(1)

    m_2d = re.match(r"^(\d{2})$", texto)
    if m_2d:
        return str(_expandir_ano_2d(m_2d.group(1)))

    return texto


def detectar_divisao(torneio_api: dict[str, Any] | None, slug_liga: str) -> int | None:
    """Infere a divisão (1, 2, 3, 4) pelo nome/slug oficial da competição."""
    nome = str((torneio_api or {}).get("name") or "").lower()
    slug = str((torneio_api or {}).get("slug") or slug_liga or "").lower()
    texto = f" {nome} {slug} "

    # Checa da 4ª para a 1ª para evitar falsos positivos (ex.: '2. Bundesliga' antes de 'Bundesliga')
    padroes_4 = (
        r"serie[\s\-_]*d\b", r"série[\s\-_]*d\b", r"league[\s\-_]*two\b",
        r"segunda[\s\-_]*federaci", r"\b3[\.\s\-_]*lig\b", r"regionalliga",
        r"\b4[\.\s\-_]*(divis|liga)\b", r"national[\s\-_]*2\b",
    )
    if any(re.search(p, texto) for p in padroes_4):
        return 4

    padroes_3 = (
        r"serie[\s\-_]*c\b", r"série[\s\-_]*c\b", r"league[\s\-_]*one\b",
        r"\b3[\.\s\-_]*liga\b", r"primera[\s\-_]*federaci", r"liga[\s\-_]*3\b",
        r"\b2[\.\s\-_]*lig\b", r"j3[\s\-_]*league", r"national[\s\-_]*1\b",
        r"\b3[\.\s\-_]*divis",
    )
    if any(re.search(p, texto) for p in padroes_3):
        return 3

    padroes_2 = (
        r"serie[\s\-_]*b\b", r"série[\s\-_]*b\b", r"\bchampionship\b",
        r"\b2[\.\s\-_]*bundesliga\b", r"laliga[\s\-_]*2\b", r"la[\s\-_]*liga[\s\-_]*2\b",
        r"segunda[\s\-_]*divis", r"ligue[\s\-_]*2\b", r"eerste[\s\-_]*divisie",
        r"liga[\s\-_]*portugal[\s\-_]*2\b", r"segunda[\s\-_]*liga\b",
        r"\b1[\.\s\-_]*lig\b", r"tff[\s\-_]*1", r"challenger[\s\-_]*pro",
        r"primera[\s\-_]*nacional", r"primera[\s\-_]*b\b", r"j2[\s\-_]*league",
        r"k[\s\-_]*league[\s\-_]*2", r"superettan", r"obos[\s\-_]*ligaen",
        r"2nd[\s\-_]*division", r"1st[\s\-_]*division", r"division[\s\-_]*2\b",
    )
    if any(re.search(p, texto) for p in padroes_2):
        return 2

    padroes_1 = (
        r"serie[\s\-_]*a\b", r"série[\s\-_]*a\b", r"brasileir[aã]o",
        r"premier[\s\-_]*league\b", r"\blaliga\b", r"la[\s\-_]*liga\b",
        r"\bbundesliga\b", r"ligue[\s\-_]*1\b", r"eredivisie",
        r"primeira[\s\-_]*liga", r"liga[\s\-_]*portugal\b",
        r"s[uü]per[\s\-_]*lig\b", r"super[\s\-_]*lig\b",
        r"eliteserien", r"superliga\b", r"pro[\s\-_]*league\b", r"jupiler",
        r"liga[\s\-_]*mx\b", r"\bmls\b", r"major[\s\-_]*league[\s\-_]*soccer",
        r"primera[\s\-_]*divis", r"liga[\s\-_]*profesional", r"premiership\b",
        r"ekstraklasa", r"super[\s\-_]*league\b", r"allsvenskan", r"veikkausliiga",
        r"a[\s\-_]*league\b", r"j1[\s\-_]*league", r"k[\s\-_]*league[\s\-_]*1",
        r"primera[\s\-_]*a\b", r"liga[\s\-_]*1\b",
    )
    if any(re.search(p, texto) for p in padroes_1):
        return 1

    return None


def _carregar_campeonatos_existentes(caminho: Path) -> dict[str, Any]:
    if not caminho.is_file():
        return {}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8-sig"))
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _chave_ordenacao_ano(ano_str: str) -> tuple[int, str]:
    m = re.search(r"(\d{4})", str(ano_str))
    return (int(m.group(1)) if m else 0, str(ano_str))


# =============================================================================
# COLETA VIA SOFASCORE + MONTAGEM DO BLOCO JSON
# =============================================================================

def coletar_bloco_campeonato(
    cliente: ClienteSofascoreTurbo,
    url: str,
    *,
    nome_override: str | None = None,
    pais_override: str | None = None,
    divisao_override: int | None = None,
    existentes: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    info = extrair_info_url(url)
    id_torneio = info["id_torneio"]
    id_temp_ini = info["id_temporada_inicial"]
    chave_torneio = str(id_torneio)
    bloco_existente = (existentes or {}).get(chave_torneio) if isinstance((existentes or {}).get(chave_torneio), dict) else {}

    url_torneio = f"{BASE_URL}/unique-tournament/{id_torneio}"
    url_seasons = f"{BASE_URL}/unique-tournament/{id_torneio}/seasons"

    sucessos, erros_404, falhas = cliente.fetch_json_batch([url_torneio, url_seasons])
    resp_seasons = sucessos.get(url_seasons)
    if not resp_seasons:
        motivo = falhas.get(url_seasons) or ("HTTP 404" if url_seasons in erros_404 else "sem resposta")
        raise RuntimeError(f"Não foi possível buscar as temporadas do torneio {id_torneio}: {motivo}")

    resp_torneio = sucessos.get(url_torneio) or {}
    torneio_api = resp_torneio.get("uniqueTournament") or resp_torneio or {}
    seasons_api = resp_seasons.get("seasons") or []
    if not seasons_api:
        raise RuntimeError(f"Nenhuma temporada retornada pela API para o torneio {id_torneio}.")

    # Filtra da temporada inicial até a mais atual
    if id_temp_ini is not None:
        idx_ini = None
        for idx, s in enumerate(seasons_api):
            if int(s.get("id") or -1) == id_temp_ini:
                idx_ini = idx
                break
        if idx_ini is None:
            ids_disp = [s.get("id") for s in seasons_api[:10]]
            raise ValueError(
                f"Temporada inicial {id_temp_ini} não encontrada no torneio {id_torneio}. "
                f"Exemplos disponíveis (mais recentes): {ids_disp}"
            )
        # API Sofascore vem da mais nova (índice 0) para a mais antiga
        selecionadas = seasons_api[: idx_ini + 1]
    else:
        selecionadas = list(seasons_api)

    # Ordena da temporada mais antiga para a mais nova
    selecionadas_ord = list(reversed(selecionadas))

    # Resolve metadados (prioridade: override CLI > campeonatos.json existente > API Sofascore)
    nome_campeonato = (
        (nome_override or "").strip()
        or str(bloco_existente.get("campeonato") or "").strip()
        or str(torneio_api.get("name") or info["slug_liga"].replace("-", " ").title()).strip()
    )

    cat = torneio_api.get("category") or {}
    pais_en = (cat.get("country") or {}).get("name") or cat.get("name") or info["slug_pais"].replace("-", " ").title()
    pais_pt = (
        (pais_override or "").strip()
        or str(bloco_existente.get("pais") or "").strip()
        or traduzir_pais_pt(pais_en)
        or pais_en
    )

    divisao = divisao_override
    if divisao is None and bloco_existente.get("divisao") is not None:
        try:
            divisao = int(bloco_existente["divisao"])
        except (TypeError, ValueError):
            divisao = None
    if divisao is None:
        divisao = detectar_divisao(torneio_api, info["slug_liga"])

    bloco: dict[str, Any] = {
        "link_base": info["link_base"],
        "campeonato": nome_campeonato,
        "pais": pais_pt,
    }
    if divisao is not None:
        bloco["divisao"] = divisao

    # Monta pares "id_temporada": "ano" da mais antiga para a mais nova
    pares_temp: list[tuple[str, str]] = []
    vistos: set[str] = set()
    for s in selecionadas_ord:
        sid = s.get("id")
        if sid is None:
            continue
        sid_str = str(int(sid))
        if sid_str in vistos:
            continue
        vistos.add(sid_str)
        ano_fmt = normalizar_ano_temporada(s.get("year"), s.get("name"))
        pares_temp.append((sid_str, ano_fmt))

    # Garantia extra de ordem cronológica crescente (mais antiga -> mais nova)
    pares_temp.sort(key=lambda item: _chave_ordenacao_ano(item[1]))
    for sid_str, ano_fmt in pares_temp:
        bloco[sid_str] = ano_fmt

    return chave_torneio, bloco


def formatar_bloco_para_colar(chave_torneio: str, bloco: dict[str, Any]) -> str:
    corpo = json.dumps({chave_torneio: bloco}, ensure_ascii=False, indent=4)
    # Remove chaves externas { } para ficar pronto para colar dentro do campeonatos.json
    linhas = corpo.splitlines()
    if len(linhas) >= 3 and linhas[0].strip() == "{" and linhas[-1].strip() == "}":
        return "\n".join(linhas[1:-1]) + ","
    return corpo


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Coleta IDs de temporadas do Sofascore (da mais antiga informada até a atual) no formato do campeonatos.json."
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="Link(s) da primeira temporada no Sofascore (ex.: https://www.sofascore.com/pt/football/tournament/brazil/brasileirao-serie-a/325#id:6075)",
    )
    parser.add_argument("--nome", default=None, help="Opcional: nome amigável do campeonato (ex.: Brasileiro)")
    parser.add_argument("--pais", default=None, help="Opcional: país em PT-BR (ex.: Brasil)")
    parser.add_argument("--divisao", type=int, default=None, help="Opcional: força o número da divisão (ex.: 1, 2)")
    parser.add_argument(
        "--campeonatos",
        default=str(ARQUIVO_CAMPEONATOS_PADRAO),
        help="Caminho do campeonatos.json (usado para reaproveitar nome/salvar)",
    )
    parser.add_argument(
        "--salvar",
        action="store_true",
        help="Salva/atualiza o resultado diretamente no campeonatos.json",
    )
    args = parser.parse_args()

    urls = list(args.urls)
    if not urls and URL_PRIMEIRA_TEMPORADA.strip():
        urls = [URL_PRIMEIRA_TEMPORADA.strip()]
    if not urls:
        try:
            entrada = input("Cole o link da primeira temporada no Sofascore: ").strip()
        except EOFError:
            entrada = ""
        if not entrada:
            print("Nenhum link informado.", file=sys.stderr)
            return 1
        urls = [entrada]

    # Mostra exatamente qual URL/ID está sendo usado (evita rodar versão antiga sem perceber)
    logger.info("Arquivo executado: %s", Path(__file__).resolve())
    for u in urls:
        info_u = extrair_info_url(u)
        logger.info(
            "URL usada: %s -> torneio %s, temporada inicial %s",
            u, info_u["id_torneio"], info_u["id_temporada_inicial"],
        )

    nome_efetivo = args.nome if args.nome is not None else NOME_CAMPEONATO
    pais_efetivo = args.pais if args.pais is not None else PAIS_CAMPEONATO
    divisao_efetiva = args.divisao if args.divisao is not None else DIVISAO_CAMPEONATO
    salvar_efetivo = bool(args.salvar or SALVAR_NO_JSON)

    caminho_json = Path(args.campeonatos)
    existentes = _carregar_campeonatos_existentes(caminho_json)

    cliente = ClienteSofascoreTurbo(concorrencia=4, stagger_ms=80)
    resultados: dict[str, dict[str, Any]] = {}
    try:
        for url in urls:
            chave, bloco = coletar_bloco_campeonato(
                cliente,
                url,
                nome_override=nome_efetivo if len(urls) == 1 else None,
                pais_override=pais_efetivo if len(urls) == 1 else None,
                divisao_override=divisao_efetiva if len(urls) == 1 else None,
                existentes=existentes,
            )
            resultados[chave] = bloco
    finally:
        cliente.close()

    print()
    for chave, bloco in resultados.items():
        print(formatar_bloco_para_colar(chave, bloco))
        print()

    if salvar_efetivo:
        atualizado = dict(existentes)
        atualizado.update(resultados)
        tmp = caminho_json.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(atualizado, ensure_ascii=False, indent=4), encoding="utf-8")
        tmp.replace(caminho_json)
        logger.info("Salvo/atualizado em %s (%d campeonato(s)).", caminho_json, len(resultados))

    return 0

if __name__ == "__main__":
    codigo = 1
    try:
        codigo = main()
    finally:
        tocar_bipe(1000, 500)
    raise SystemExit(codigo)