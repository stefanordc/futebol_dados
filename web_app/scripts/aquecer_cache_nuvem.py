"""Pré-computa todos os snapshots analíticos pesados e grava em MotherDuck `_app_cache` + cache local.

Garante carregamento instantâneo (< 1s) na Vercel (cold start) e no localhost,
eliminando o recálculo de milhões de linhas a cada abertura de página.

Uso:
  python web_app/scripts/aquecer_cache_nuvem.py
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Any, Callable

WEB_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = WEB_DIR.parent
for p in (str(WEB_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import analytics_contexto  # noqa: E402
import analytics_rankings_fisico  # noqa: E402
import analytics_talentos  # noqa: E402
import db  # noqa: E402
import queries_bq  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("aquecer_cache")


def _publicar(chave: str, fn: Callable[[], Any]) -> None:
    t0 = time.monotonic()
    val = fn()
    nbytes = db.write_cloud_cache(chave, val)
    dt_s = time.monotonic() - t0
    logger.info("OK %-38s | %8.1f KB | %.2fs", chave, nbytes / 1024.0, dt_s)


def main() -> int:
    t_all = time.monotonic()
    logger.info("=== Iniciando pré-aquecimento do cache na nuvem (MotherDuck _app_cache) ===")

    # Limpa RAM/disco local e desabilita temporariamente leitura da nuvem para forçar recálculo fresco
    db.clear_cache()
    orig_read_cloud = db._read_cloud_cache
    db._read_cloud_cache = lambda _chave: (False, None)

    try:
        # 1. Cadastros base e dimensões
        _publicar("mapas_nomes_oficiais_v2", queries_bq._mapas_nomes)
        _publicar(
            "q:listar_ligas_v1",
            lambda: (queries_bq.listar_ligas(), db._CACHE.get("q:listar_ligas_v1", (0, []))[1])[1],
        )
        _publicar(
            "q:resumo_painel_meta_v1",
            lambda: db.get_client().consultar(f"""
                SELECT
                  (SELECT COUNT(*) FROM {db.tbl('jogos')}) AS total_jogos,
                  (SELECT COUNT(*) FROM {db.tbl('campeonatos')}) AS total_campeonatos,
                  (SELECT COUNT(*) FROM {db.tbl('clubes')}) AS total_clubes,
                  (SELECT CAST(MAX(data_partida) AS VARCHAR) FROM {db.tbl('jogos')}) AS ultima_data
            """),
        )

        # 2. Força de ligas e clubes
        _publicar("forca_ligas_map_v1", analytics_contexto.obter_forca_ligas)
        _publicar("forca_clubes_map_v1", analytics_contexto.obter_forca_clubes)

        # 3. Índice de talentos completo + perfis individuais indexados + snapshot leve da Home padrão
        _publicar("indice_talentos_v3", analytics_talentos.obter_indice_talentos)
        t_pf = time.monotonic()
        n_perfis = db.write_player_profiles_cloud(analytics_talentos.obter_indice_talentos()["por_id"])
        logger.info("OK %-38s | %8d perfis | %.2fs", "_talentos_perfis (tabela indexada)", n_perfis, time.monotonic() - t_pf)
        _publicar(
            "home_talentos_default_v1",
            lambda: queries_bq._listar_talentos_impl(
                idade_max=None,
                faixa_etaria="jovens",
                apenas_treino=False,
                posicao=None,
                campeonato_id=None,
                temporada=None,
                nacionalidade=None,
                min_minutos=180,
                busca=None,
                busca_jogador=None,
                busca_clube=None,
                ordenar="potencial",
                ordem="desc",
                limite=120,
            ),
        )

        # 4. Projeção histórica por idade (pares ±1 ano)
        _publicar("painel_idades_engine_v1", analytics_talentos.obter_painel_idades)

        # 5. Catálogos principais (clubes, jogadores, técnicos, jogos)
        _publicar(
            "q:clubes_list_v2_None_None",
            lambda: (queries_bq.listar_clubes(), db._CACHE.get("q:clubes_list_v2_None_None", (0, []))[1])[1],
        )
        _publicar("catalogo_jogadores_mem_v3", queries_bq._carregar_catalogo_jogadores)
        _publicar(
            "catalogo_tecnicos_mem_v7_None_None",
            lambda: queries_bq._carregar_base_tecnicos(campeonato_id=None, temporada=None),
        )
        _publicar(
            "q:jogos_None_None_None_80",
            lambda: (queries_bq.listar_jogos(limite=80), db._CACHE.get("q:jogos_None_None_None_80", (0, []))[1])[1],
        )
        _publicar(
            "q:jogos_None_None_None_100",
            lambda: (queries_bq.listar_jogos(limite=100), db._CACHE.get("q:jogos_None_None_None_100", (0, []))[1])[1],
        )

        # 6. Rankings coletivos e painel físico
        _publicar(
            "q:col_avanc_v1_None_None_None",
            lambda: (
                analytics_rankings_fisico.obter_metricas_coletivas_avancadas(),
                db._CACHE.get("q:col_avanc_v1_None_None_None", (0, []))[1],
            )[1],
        )
        analytics_rankings_fisico.analise_fisica_coletiva()
        for k in ("q:fis_res_v1_None_None", "q:fis_cl_v1_None_None", "q:fis_lg_v1_None_None"):
            if k in db._CACHE:
                _publicar(k, lambda _k=k: db._CACHE[_k][1])

        analytics_rankings_fisico.analise_fisica_individual()
        if "q:fis_ind_v1_None_None_None" in db._CACHE:
            _publicar("q:fis_ind_v1_None_None_None", lambda: db._CACHE["q:fis_ind_v1_None_None_None"][1])

    finally:
        db._read_cloud_cache = orig_read_cloud

    logger.info("=== Cache na nuvem atualizado com sucesso em %.1fs ===", time.monotonic() - t_all)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
