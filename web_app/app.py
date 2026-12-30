"""Futebol em Dados — Web App de Análise de Dados, Desempenho & Projeção de Jovens Talentos.

Backend FastAPI conectado diretamente ao BigQuery (`futebol-515411.futebol`) com:
  - Pré-aquecimento em segundo plano ao iniciar o servidor
  - Cache em 2 níveis (memória + disco) para respostas instantâneas
  - Proxy local cacheado em disco (`/api/img/{tipo}/{id}`) para escudos e fotos 100% confiáveis
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import analytics_contexto
import analytics_gols
import analytics_ranking_geral
import analytics_rankings_fisico
import analytics_talentos
import analytics_transferencia
import db
import queries_bq

logger = logging.getLogger("scoutmatch_app")

DIR = Path(__file__).resolve().parent
TEMPLATES = DIR / "templates"
STATIC = DIR / "static"
IS_VERCEL = bool(os.environ.get("VERCEL"))
IMG_CACHE_DIR = (
    Path(tempfile.gettempdir()) / "futebolemdados_img_cache"
    if IS_VERCEL
    else DIR / ".img_cache"
)
IMG_CACHE_DIR.mkdir(parents=True, exist_ok=True)

_IMG_SEM = threading.Semaphore(6)
_IMG_LOCKS_GUARD = threading.Lock()
_IMG_LOCKS: dict[str, threading.Lock] = {}
_IMG_HTTP = httpx.Client(
    timeout=httpx.Timeout(12.0, connect=6.0),
    limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
    follow_redirects=True,
    headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Referer": "https://www.sofascore.com/",
    },
)
_IMG_TYPES = {"team", "player", "unique-tournament", "manager"}
_FLAG_CODE_RE = re.compile(r"^[a-z]{2}(-[a-z]{3})?$")


def _preaquecer_cache_bg() -> None:
    def _run():
        try:
            # 1. Prioridade máxima: catálogos leves/muito acessados (carregam em ms do .pkl em disco)
            db.run_parallel({
                "jogadores_cat": queries_bq._carregar_catalogo_jogadores,
                "tecnicos_cat": lambda: queries_bq.stats_tecnicos(min_jogos=1, limite=0),
                "ligas": queries_bq.listar_ligas,
                "forca_ligas": analytics_contexto.obter_forca_ligas,
                "forca_clubes": analytics_contexto.obter_forca_clubes,
                "talentos": analytics_talentos.obter_indice_talentos,
            })
            db.run_parallel({
                "resumo": queries_bq.resumo_painel,
                "clubes": lambda: queries_bq.listar_clubes(),
                "jogos": lambda: queries_bq.listar_jogos(limite=100),
                "painel_idades": analytics_talentos.obter_painel_idades,
            })
        except Exception as exc:
            logger.warning("Pré-aquecimento parcial: %s", exc)

    threading.Thread(target=_run, daemon=True, name="sm_warmup").start()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not IS_VERCEL:
        _preaquecer_cache_bg()
    yield
    try:
        _IMG_HTTP.close()
    except Exception:
        pass


app = FastAPI(title="Futebol em Dados — Talentos & Desempenho", version="2.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


# =============================================================================
# PROXY LOCAL COM CACHE EM DISCO PARA FOTOS DE ATLETAS E ESCUDOS DE CLUBES
# =============================================================================

def _img_lock(key: str) -> threading.Lock:
    with _IMG_LOCKS_GUARD:
        lk = _IMG_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _IMG_LOCKS[key] = lk
        return lk


@app.get("/api/img/flag/{code}")
def api_bandeira_proxy(code: str):
    c = (code or "").strip().lower()
    if not _FLAG_CODE_RE.match(c):
        raise HTTPException(status_code=400, detail="Código de bandeira inválido")

    chave = f"flag_{c}"
    bin_path = IMG_CACHE_DIR / f"{chave}.bin"
    ct_path = IMG_CACHE_DIR / f"{chave}.ct"
    miss_path = IMG_CACHE_DIR / f"{chave}.404"

    if bin_path.is_file():
        ct = ct_path.read_text(encoding="utf-8").strip() if ct_path.is_file() else "image/png"
        return Response(
            content=bin_path.read_bytes(),
            media_type=ct,
            headers={"Cache-Control": "public, max-age=2592000, immutable"},
        )
    if miss_path.is_file() and (time.time() - miss_path.stat().st_mtime) < 86400:
        raise HTTPException(status_code=404, detail="Bandeira indisponível")

    with _img_lock(chave):
        if bin_path.is_file():
            ct = ct_path.read_text(encoding="utf-8").strip() if ct_path.is_file() else "image/png"
            return Response(
                content=bin_path.read_bytes(),
                media_type=ct,
                headers={"Cache-Control": "public, max-age=2592000, immutable"},
            )
        urls = (
            f"https://flagcdn.com/w40/{c}.png",
            f"https://flagcdn.com/w80/{c}.png",
        )
        for url in urls:
            with _IMG_SEM:
                try:
                    resp = _IMG_HTTP.get(url)
                    ct = resp.headers.get("content-type", "image/png").split(";")[0].strip()
                    if resp.status_code == 200 and resp.content and ct.startswith("image/"):
                        bin_path.write_bytes(resp.content)
                        ct_path.write_text(ct, encoding="utf-8")
                        miss_path.unlink(missing_ok=True)
                        return Response(
                            content=resp.content,
                            media_type=ct,
                            headers={"Cache-Control": "public, max-age=2592000, immutable"},
                        )
                except httpx.HTTPError:
                    pass
        miss_path.write_text("404", encoding="utf-8")
    raise HTTPException(status_code=404, detail="Bandeira não encontrada")


@app.get("/api/img/{tipo}/{entity_id}")
def api_imagem_proxy(tipo: str, entity_id: int):
    if tipo not in _IMG_TYPES or entity_id <= 0:
        raise HTTPException(status_code=400, detail="Tipo de imagem inválido")

    chave = f"{tipo}_{entity_id}"
    bin_path = IMG_CACHE_DIR / f"{chave}.bin"
    ct_path = IMG_CACHE_DIR / f"{chave}.ct"
    miss_path = IMG_CACHE_DIR / f"{chave}.404"

    # 1. Hit rápido em disco (< 1 ms)
    if bin_path.is_file():
        ct = ct_path.read_text(encoding="utf-8").strip() if ct_path.is_file() else "image/webp"
        return Response(
            content=bin_path.read_bytes(),
            media_type=ct,
            headers={"Cache-Control": "public, max-age=604800, immutable"},
        )
    if miss_path.is_file() and (time.time() - miss_path.stat().st_mtime) < 86400:
        raise HTTPException(status_code=404, detail="Imagem indisponível")

    # 2. Single-flight por imagem + semáforo global (evita 429 da CDN do SofaScore)
    with _img_lock(chave):
        if bin_path.is_file():
            ct = ct_path.read_text(encoding="utf-8").strip() if ct_path.is_file() else "image/webp"
            return Response(
                content=bin_path.read_bytes(),
                media_type=ct,
                headers={"Cache-Control": "public, max-age=604800, immutable"},
            )

        urls = (
            f"https://img.sofascore.com/api/v1/{tipo}/{entity_id}/image",
            f"https://api.sofascore.app/api/v1/{tipo}/{entity_id}/image",
        )
        ultimo_status = 0
        for tentativa in range(3):
            for url in urls:
                with _IMG_SEM:
                    try:
                        resp = _IMG_HTTP.get(url)
                        ultimo_status = resp.status_code
                        ct = resp.headers.get("content-type", "image/webp").split(";")[0].strip()
                        if resp.status_code == 200 and resp.content and ct.startswith("image/"):
                            bin_path.write_bytes(resp.content)
                            ct_path.write_text(ct, encoding="utf-8")
                            miss_path.unlink(missing_ok=True)
                            return Response(
                                content=resp.content,
                                media_type=ct,
                                headers={"Cache-Control": "public, max-age=604800, immutable"},
                            )
                        if resp.status_code == 404:
                            break
                    except httpx.HTTPError:
                        ultimo_status = 0
            if ultimo_status == 404:
                miss_path.write_text("404", encoding="utf-8")
                raise HTTPException(status_code=404, detail="Imagem não cadastrada na origem")
            time.sleep(0.35 * (tentativa + 1))

    raise HTTPException(status_code=404, detail="Imagem temporariamente indisponível")


# =============================================================================
# PÁGINAS HTML
# =============================================================================

@app.get("/favicon.ico", include_in_schema=False)
def favicon_ico():
    ico = STATIC / "img" / "favicon.ico"
    if ico.is_file():
        return FileResponse(ico, media_type="image/x-icon")
    return FileResponse(STATIC / "img" / "favicon.png", media_type="image/png")


@app.get("/")
def pagina_talentos():
    return FileResponse(TEMPLATES / "index.html")


@app.get("/jogador/{jogador_id}")
def pagina_jogador(jogador_id: int):
    return FileResponse(TEMPLATES / "jogador.html")


@app.get("/comparar")
def pagina_comparar():
    return FileResponse(TEMPLATES / "comparar.html")


@app.get("/jogos")
def pagina_jogos():
    return FileResponse(TEMPLATES / "jogos.html")


@app.get("/jogo/{jogo_id}")
def pagina_jogo(jogo_id: int):
    return FileResponse(TEMPLATES / "match.html")


@app.get("/campeonatos")
def pagina_campeonatos():
    return FileResponse(TEMPLATES / "campeonatos.html")


@app.get("/liga/{campeonato_id}")
def pagina_liga(campeonato_id: int):
    return FileResponse(TEMPLATES / "league.html")


@app.get("/clubes")
def pagina_clubes():
    return FileResponse(TEMPLATES / "clubes.html")


@app.get("/clube/{clube_id}")
def pagina_clube(clube_id: int):
    return FileResponse(TEMPLATES / "club.html")


@app.get("/estatisticas")
def pagina_estatisticas():
    return FileResponse(TEMPLATES / "stats.html")


@app.get("/rankings")
def pagina_rankings():
    return FileResponse(TEMPLATES / "rankings.html")


@app.get("/fisico")
def pagina_fisico():
    return FileResponse(TEMPLATES / "fisico.html")


@app.get("/gols")
def pagina_gols():
    return FileResponse(TEMPLATES / "gols.html")


@app.get("/ranking")
def pagina_ranking_geral():
    return FileResponse(TEMPLATES / "ranking.html")


@app.get("/jogadores")
def pagina_jogadores():
    return FileResponse(TEMPLATES / "jogadores.html")


@app.get("/tecnicos")
def pagina_tecnicos():
    return FileResponse(TEMPLATES / "tecnicos.html")


@app.get("/tecnico/{tecnico_id}")
def pagina_tecnico(tecnico_id: int):
    return FileResponse(TEMPLATES / "tecnico.html")


# =============================================================================
# ENDPOINTS API JSON (100% BIGQUERY)
# =============================================================================

@app.post("/api/cache/limpar")
def api_limpar_cache():
    removidos = db.clear_cache()
    _preaquecer_cache_bg()
    return {"ok": True, "entradas_removidas": removidos}


@app.get("/api/talentos")
def api_talentos(
    idade_max: float | None = Query(25.0, ge=15.0, le=45.0),
    todas_idades: bool = Query(False),
    faixa_etaria: str | None = None,
    apenas_treino: bool = Query(False),
    posicao: str | None = None,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    nacionalidade: str | None = None,
    min_minutos: int = Query(180, ge=0, le=5000),
    busca: str | None = None,
    busca_jogador: str | None = None,
    busca_clube: str | None = None,
    ordenar: str = "potencial",
    ordem: str = "desc",
    limite: int = Query(120, ge=10, le=500),
):
    return queries_bq.listar_talentos(
        idade_max=None if (todas_idades or faixa_etaria) else idade_max,
        faixa_etaria=faixa_etaria or None,
        apenas_treino=apenas_treino,
        posicao=posicao or None,
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        nacionalidade=nacionalidade or None,
        min_minutos=min_minutos,
        busca=busca,
        busca_jogador=busca_jogador,
        busca_clube=busca_clube,
        ordenar=ordenar,
        ordem=ordem,
        limite=limite,
    )


@app.get("/api/atletas/buscar")
def api_buscar_atletas(q: str = "", limite: int = Query(20, ge=1, le=50)):
    return {"itens": queries_bq.buscar_atletas_rapido(q, limite=limite)}


class RenomearPayload(BaseModel):
    nome: str


@app.patch("/api/jogador/{jogador_id}/nome")
def api_renomear_jogador(jogador_id: int, payload: RenomearPayload):
    nome = (payload.nome or "").strip()
    if len(nome) < 2 or len(nome) > 120:
        raise HTTPException(status_code=422, detail="Informe um nome entre 2 e 120 caracteres.")
    try:
        res = db.get_client().renomear_jogador(jogador_id, nome)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not res:
        raise HTTPException(status_code=404, detail="Atleta não encontrado no BigQuery.")
    db.clear_cache()
    _preaquecer_cache_bg()
    return {"ok": True, "id_jogador": jogador_id, "nome": res["nome_jogador"]}


@app.patch("/api/clube/{clube_id}/nome")
def api_renomear_clube(clube_id: int, payload: RenomearPayload):
    nome = (payload.nome or "").strip()
    if len(nome) < 2 or len(nome) > 120:
        raise HTTPException(status_code=422, detail="Informe um nome entre 2 e 120 caracteres.")
    try:
        res = db.get_client().renomear_clube(clube_id, nome)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not res:
        raise HTTPException(status_code=404, detail="Clube não encontrado no BigQuery.")
    db.clear_cache()
    _preaquecer_cache_bg()
    return {"ok": True, "id_clube": clube_id, "nome": res["clube"]}


@app.get("/api/jogador/{jogador_id}")
def api_jogador(
    jogador_id: int,
    temporada: str | None = None,
    clube_id: int | None = None,
    limite_jogos: int | None = Query(None, ge=1, le=200),
):
    dados = queries_bq.detalhe_jogador(
        jogador_id,
        temporada=temporada or None,
        clube_id=clube_id,
        limite_jogos=limite_jogos,
    )
    if not dados:
        raise HTTPException(status_code=404, detail="Atleta não encontrado no banco")
    return dados


@app.get("/api/jogadores")
def api_jogadores(
    nome: str | None = None,
    nacionalidade: str | None = None,
    posicao: str | None = None,
    clube_atual: str | None = None,
    clube_passagem: str | None = None,
    ordenar: str = "jogos",
    ordem: str = "desc",
    pagina: int = Query(1, ge=1, le=5000),
    por_pagina: int = Query(50, ge=10, le=100),
    incluir_filtros: bool = Query(True),
):
    return queries_bq.listar_jogadores_paginado(
        nome=nome or None,
        nacionalidade=nacionalidade or None,
        posicao=posicao or None,
        clube_atual=clube_atual or None,
        clube_passagem=clube_passagem or None,
        ordenar=ordenar,
        ordem=ordem,
        pagina=pagina,
        por_pagina=por_pagina,
        incluir_filtros=incluir_filtros,
    )


@app.get("/api/tecnicos")
def api_tecnicos(
    nome: str | None = None,
    clube: str | None = None,
    nacionalidade: str | None = None,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    ordenar: str = "jogos",
    ordem: str = "desc",
    pagina: int = Query(1, ge=1, le=2000),
    por_pagina: int = Query(50, ge=10, le=100),
):
    return queries_bq.listar_tecnicos_paginado(
        nome=nome or None,
        clube=clube or None,
        nacionalidade=nacionalidade or None,
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        ordenar=ordenar,
        ordem=ordem,
        pagina=pagina,
        por_pagina=por_pagina,
    )


@app.get("/api/tecnico/{tecnico_id}")
def api_tecnico(
    tecnico_id: int,
    temporada: str | None = None,
    clube_id: int | None = None,
):
    dados = queries_bq.detalhe_tecnico(
        tecnico_id,
        temporada=temporada or None,
        clube_id=clube_id,
    )
    if not dados:
        raise HTTPException(status_code=404, detail="Técnico não encontrado no banco")
    return dados


@app.get("/api/comparar")
def api_comparar(a: int = Query(..., ge=1), b: int = Query(..., ge=1)):
    dados = queries_bq.comparar_jogadores(a, b)
    if not dados:
        raise HTTPException(status_code=404, detail="Um ou ambos os atletas não foram encontrados")
    return dados


@app.get("/api/ligas")
def api_ligas():
    return {"ligas": queries_bq.listar_ligas()}


@app.get("/api/liga/{campeonato_id}")
def api_liga(campeonato_id: int, temporada: str | None = None):
    dados = queries_bq.detalhe_liga(campeonato_id, temporada=temporada or None)
    if not dados:
        raise HTTPException(status_code=404, detail="Campeonato não encontrado")
    return dados


@app.get("/api/jogos")
def api_jogos(
    campeonato_id: int | None = None,
    temporada: str | None = None,
    busca: str | None = None,
    limite: int = Query(80, ge=1, le=300),
):
    return queries_bq.listar_jogos(
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        busca=busca,
        limite=limite,
    )


@app.get("/api/jogo/{jogo_id}")
def api_jogo(jogo_id: int):
    dados = queries_bq.detalhe_jogo(jogo_id)
    if not dados:
        raise HTTPException(status_code=404, detail="Partida não encontrada")
    return dados


@app.get("/api/clubes")
def api_clubes(
    campeonato_id: int | None = None,
    temporada: str | None = None,
    pais: str | None = None,
    busca: str | None = None,
):
    return queries_bq.listar_clubes(
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        pais=pais or None,
        busca=busca,
    )


@app.get("/api/clube/{clube_id}")
def api_clube(
    clube_id: int,
    temporada: str | None = None,
    limite_jogos: int | None = Query(None, ge=1, le=200),
):
    dados = queries_bq.detalhe_clube(
        clube_id,
        temporada=temporada or None,
        limite_jogos=limite_jogos,
    )
    if not dados:
        raise HTTPException(status_code=404, detail="Clube não encontrado")
    return dados


@app.get("/api/stats/tecnicos")
def api_stats_tecnicos(
    campeonato_id: int | None = None,
    temporada: str | None = None,
    busca_tecnico: str | None = None,
    busca_clube: str | None = None,
    nacionalidade: str | None = None,
):
    return {
        "itens": queries_bq.stats_tecnicos(
            campeonato_id=campeonato_id,
            temporada=temporada or None,
            busca_tecnico=busca_tecnico or None,
            busca_clube=busca_clube or None,
            nacionalidade=nacionalidade or None,
        )
    }


@app.get("/api/rankings")
def api_rankings(
    escopo: str = Query("coletivo"),
    metrica: str | None = None,
    ordem: str | None = None,
    temporada: str | None = None,
    campeonato_id: int | None = None,
    clube_id: int | None = None,
    posicao: str | None = None,
    jogador: str | None = None,
    faixa_etaria: str | None = None,
    min_minutos: int = Query(450, ge=0, le=10000),
    min_jogos: int = Query(5, ge=1, le=200),
    apenas_treino: bool = Query(False),
    pagina: int = Query(1, ge=1, le=2000),
):
    return analytics_rankings_fisico.consultar_rankings(
        escopo=escopo,
        metrica=metrica or None,
        ordem=ordem or None,
        temporada=temporada or None,
        campeonato_id=campeonato_id,
        clube_id=clube_id,
        posicao=posicao or None,
        jogador=jogador or None,
        faixa_etaria=faixa_etaria or None,
        min_minutos=min_minutos,
        min_jogos=min_jogos,
        apenas_treino=apenas_treino,
        pagina=pagina,
    )


@app.get("/api/fisico/coletivo")
def api_fisico_coletivo(
    campeonato_id: int | None = None,
    temporada: str | None = None,
    clube_id: int | None = None,
    ordenar: str = "pct_vitoria_correu_mais",
    ordem: str = "desc",
    pagina: int = Query(1, ge=1, le=500),
):
    return analytics_rankings_fisico.analise_fisica_coletiva(
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        clube_id=clube_id,
        ordenar=ordenar,
        ordem=ordem,
        pagina=pagina,
    )


@app.get("/api/fisico/individual")
def api_fisico_individual(
    campeonato_id: int | None = None,
    temporada: str | None = None,
    clube_id: int | None = None,
    posicao: str | None = None,
    busca: str | None = None,
    min_minutos: int = Query(270, ge=90, le=5000),
    ordenar: str = "distancia_km_p90",
    ordem: str = "desc",
    pagina: int = Query(1, ge=1, le=2000),
):
    return analytics_rankings_fisico.analise_fisica_individual(
        campeonato_id=campeonato_id,
        temporada=temporada or None,
        clube_id=clube_id,
        posicao=posicao or None,
        busca=busca or None,
        min_minutos=min_minutos,
        ordenar=ordenar,
        ordem=ordem,
        pagina=pagina,
    )


@app.get("/api/gols")
def api_gols(
    categoria: str = Query("penalti"),
    modo: str = Query("proporcional"),
    ordenar: str | None = None,
    ordem: str = Query("desc"),
    temporada: str | None = None,
    campeonato_id: int | None = None,
    pais: str | None = None,
    clube: str | None = None,
    posicao: str | None = None,
    jogador: str | None = None,
    busca: str | None = None,
    pagina: int = Query(1, ge=1, le=2000),
):
    return analytics_gols.consultar_gols(
        categoria=categoria,
        modo=modo,
        ordenar=ordenar or None,
        ordem=ordem,
        temporada=temporada or None,
        campeonato_id=campeonato_id,
        pais=pais or None,
        clube=clube or None,
        posicao=posicao or None,
        jogador=jogador or None,
        busca=busca or None,
        pagina=pagina,
    )


@app.get("/api/ranking")
def api_ranking_geral(
    aba: str = Query("clubes"),
    subaba: str | None = None,
    modo_tempo: str = Query("temporada"),
    periodo: str | None = None,
    pais: str | None = None,
    campeonato_id: int | None = None,
    clube: str | None = None,
    posicao: str | None = None,
    busca: str | None = None,
    min_jogos: int = Query(1, ge=0, le=5000),
    ordenar: str | None = None,
    ordem: str = Query("desc"),
    pagina: int = Query(1, ge=1, le=5000),
):
    return analytics_ranking_geral.consultar_ranking_geral(
        aba=aba,
        subaba=subaba or None,
        modo_tempo=modo_tempo,
        periodo=periodo or None,
        pais=pais or None,
        campeonato_id=campeonato_id,
        clube=clube or None,
        posicao=posicao or None,
        busca=busca or None,
        min_jogos=min_jogos,
        ordenar=ordenar or None,
        ordem=ordem,
        pagina=pagina,
    )


@app.get("/api/transferencia/opcoes")
def api_transferencia_opcoes(
    campeonato_id: int | None = None,
    divisao: int | None = Query(None, ge=1, le=6),
):
    return analytics_transferencia.opcoes_transferencia(
        campeonato_id=campeonato_id,
        divisao=divisao,
    )


@app.get("/api/transferencia/simular")
def api_transferencia_simular(
    jogador_id: int = Query(..., ge=1),
    campeonato_id: int = Query(..., ge=1),
    divisao: int = Query(1, ge=1, le=6),
    clube_id: int | None = None,
):
    res = analytics_transferencia.simular_transferencia(
        id_jogador=jogador_id,
        campeonato_destino_id=campeonato_id,
        divisao_destino=divisao,
        clube_destino_id=clube_id,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Atleta ou liga destino não encontrados.")
    return res


@app.middleware("http")
async def cache_static(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/static/"):
        if "v=" in str(request.url.query):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "public, max-age=3600, stale-while-revalidate=86400"
    elif request.method == "GET" and response.status_code == 200:
        if path.startswith("/api/") and not path.startswith("/api/img/"):
            response.headers["Cache-Control"] = "public, max-age=60, s-maxage=300, stale-while-revalidate=3600"
        elif not path.startswith("/api/"):
            response.headers["Cache-Control"] = "public, max-age=60, s-maxage=300, stale-while-revalidate=3600"
    return response


if __name__ == "__main__":
    import os
    import uvicorn

    # No Windows, reload=True envia CTRL_C_EVENT ao console compartilhado ao recarregar,
    # o que derruba processos pai/CLI (ex.: agy) rodando na mesma sessão de terminal.
    # Ative apenas em uma aba separada com UVICORN_RELOAD=1 ou `uvicorn app:app --reload`.
    use_reload = os.getenv("UVICORN_RELOAD", "").strip().lower() in {"1", "true", "yes"}
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=use_reload)
