"""Camada de acesso ao MotherDuck / DuckDB para o Web App Futebol em Dados.

Recursos de performance:
  - Cache em 2 níveis (memória + disco binário rápido `.pkl` em `.bq_cache/`, TTL 24h)
  - Stale-While-Revalidate (SWR): retorna dados em cache instantaneamente e atualiza em segundo plano
  - Single-flight por chave (evita consultas idênticas simultâneas)
  - Pool de threads `run_parallel()` para executar queries independentes em paralelo
  - Proxy local com cache em disco para fotos de atletas e escudos (`/api/img/{tipo}/{id}`)
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import pickle
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("db_cache")

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = Path(__file__).resolve().parent
IS_VERCEL = bool(os.environ.get("VERCEL"))
BQ_CACHE_DIR = (
    Path(tempfile.gettempdir()) / "futebolemdados_bq_cache"
    if IS_VERCEL
    else WEB_DIR / ".bq_cache"
)
BQ_CACHE_DIR.mkdir(parents=True, exist_ok=True)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from motherduck_db import MotherDuckClient  # noqa: E402

_CLIENT_LOCK = threading.Lock()
_CLIENT: MotherDuckClient | None = None

_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, Any]] = {}
_KEY_LOCKS_GUARD = threading.Lock()
_KEY_LOCKS: dict[str, threading.Lock] = {}
_SWR_INFLIGHT_LOCK = threading.Lock()
_SWR_INFLIGHT: set[str] = set()

_EXECUTOR = ThreadPoolExecutor(max_workers=12, thread_name_prefix="md_pool")
_SWR_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="md_swr")
DEFAULT_TTL = 86400.0  # 24 horas (limpável a qualquer momento pelo botão Atualizar)
MAX_STALE_EXTRA = 86400.0 * 14  # serve stale instantaneamente e revalida em segundo plano

CLOUD_CACHE_TABLE = "_app_cache"
CLOUD_PROFILES_TABLE = "_talentos_perfis"
_CLOUD_TABLE_READY = False
_CLOUD_TABLE_LOCK = threading.Lock()

# Chaves analíticas pesadas pré-computadas em MotherDuck `_app_cache` (carregam em ms no Vercel/cold start)
CLOUD_CACHE_KEYS: set[str] = {
    "home_talentos_default_v1",
    "indice_talentos_v3",
    "painel_idades_engine_v1",
    "forca_ligas_map_v1",
    "forca_clubes_map_v1",
    "mapas_nomes_oficiais_v2",
    "catalogo_jogadores_mem_v3",
    "catalogo_tecnicos_mem_v7_None_None",
    "q:resumo_painel_meta_v1",
    "q:listar_ligas_v1",
    "q:clubes_list_v2_None_None",
    "q:jogos_None_None_None_100",
    "q:jogos_None_None_None_80",
    "q:col_avanc_v1_None_None_None",
    "q:fis_res_v1_None_None",
    "q:fis_cl_v1_None_None",
    "q:fis_lg_v1_None_None",
    "q:fis_ind_v1_None_None_None",
}


def get_client() -> MotherDuckClient:
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = MotherDuckClient()
        return _CLIENT


def tbl(nome: str) -> str:
    return get_client().tbl_ref(nome)


def sql_str(valor: str) -> str:
    escapado = str(valor).replace("'", "''")
    return f"'{escapado}'"


def sql_int(valor: int) -> str:
    return str(int(valor))


def _lock_for(chave: str) -> threading.Lock:
    with _KEY_LOCKS_GUARD:
        lk = _KEY_LOCKS.get(chave)
        if lk is None:
            lk = threading.Lock()
            _KEY_LOCKS[chave] = lk
        return lk


def _disk_paths(chave: str) -> tuple[Path, Path]:
    h = hashlib.sha1(chave.encode("utf-8")).hexdigest()
    return BQ_CACHE_DIR / f"{h}.pkl", BQ_CACHE_DIR / f"{h}.json"


def _read_disk(chave: str, ttl: float) -> tuple[bool, bool, Any]:
    """Retorna (encontrou, precisa_revalidar, valor)."""
    pkl_path, json_path = _disk_paths(chave)
    agora = time.time()
    max_age = ttl + MAX_STALE_EXTRA

    if pkl_path.is_file():
        try:
            idade = agora - pkl_path.stat().st_mtime
            if idade <= max_age:
                with pkl_path.open("rb") as f:
                    val = pickle.load(f)
                return True, idade > ttl, val
        except Exception:
            pass

    if json_path.is_file():
        try:
            idade = agora - json_path.stat().st_mtime
            if idade <= max_age:
                val = json.loads(json_path.read_text(encoding="utf-8"))
                # Migra silenciosamente para .pkl para próximas leituras serem 10x mais rápidas
                _write_disk(chave, val)
                return True, idade > ttl, val
        except Exception:
            pass

    return False, False, None


def _write_disk(chave: str, valor: Any) -> None:
    pkl_path, _ = _disk_paths(chave)
    try:
        tmp = pkl_path.with_suffix(f".{threading.get_ident()}.tmp")
        with tmp.open("wb") as f:
            pickle.dump(valor, f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp.replace(pkl_path)
    except Exception:
        pass


def _ensure_cloud_cache_table() -> None:
    global _CLOUD_TABLE_READY
    if _CLOUD_TABLE_READY:
        return
    with _CLOUD_TABLE_LOCK:
        if _CLOUD_TABLE_READY:
            return
        try:
            get_client().executar(
                f"CREATE TABLE IF NOT EXISTS {tbl(CLOUD_CACHE_TABLE)} ("
                f"chave VARCHAR PRIMARY KEY, "
                f"payload BLOB, "
                f"atualizado_em TIMESTAMP"
                f")"
            )
            _CLOUD_TABLE_READY = True
        except Exception as exc:
            logger.warning("Não foi possível garantir tabela %s: %s", CLOUD_CACHE_TABLE, exc)


def _read_cloud_cache(chave: str) -> tuple[bool, Any]:
    """Lê snapshot comprimido pré-computado de `futebol.main._app_cache` (Level 3 cache)."""
    try:
        rows = get_client().consultar(
            f"SELECT payload FROM {tbl(CLOUD_CACHE_TABLE)} WHERE chave = ? LIMIT 1",
            [chave],
        )
        if not rows or rows[0].get("payload") is None:
            return False, None
        raw = bytes(rows[0]["payload"])
        val = pickle.loads(gzip.decompress(raw))
        return True, val
    except Exception:
        return False, None


def write_cloud_cache(chave: str, valor: Any) -> int:
    """Grava snapshot comprimido (gzip+pickle) em `futebol.main._app_cache` e no cache local."""
    _ensure_cloud_cache_table()
    blob = gzip.compress(pickle.dumps(valor, protocol=pickle.HIGHEST_PROTOCOL), compresslevel=6)
    get_client().executar(
        f"INSERT OR REPLACE INTO {tbl(CLOUD_CACHE_TABLE)} (chave, payload, atualizado_em) "
        f"VALUES (?, ?, CURRENT_TIMESTAMP)",
        [chave, blob],
    )
    with _CACHE_LOCK:
        _CACHE[chave] = (time.monotonic(), valor)
    _write_disk(chave, valor)
    return len(blob)


def read_player_profile_cloud(id_jogador: int) -> dict[str, Any] | None:
    """Lê o perfil pré-computado de 1 jogador em `futebol.main._talentos_perfis` (~150ms, ~2KB)."""
    res = read_player_profiles_cloud([int(id_jogador)])
    return res.get(int(id_jogador))


def read_player_profiles_cloud(ids_jogadores: list[int]) -> dict[int, dict[str, Any]]:
    """Lê perfis pré-computados de um conjunto de jogadores em 1 única query leve."""
    ids = sorted({int(x) for x in ids_jogadores if x is not None})
    if not ids:
        return {}
    try:
        id_list = ",".join(str(x) for x in ids)
        rows = get_client().consultar(
            f"SELECT id_jogador, payload FROM {tbl(CLOUD_PROFILES_TABLE)} "
            f"WHERE id_jogador IN ({id_list})"
        )
        out: dict[int, dict[str, Any]] = {}
        for r in rows:
            if r.get("id_jogador") is not None and r.get("payload") is not None:
                out[int(r["id_jogador"])] = pickle.loads(gzip.decompress(bytes(r["payload"])))
        return out
    except Exception:
        return {}


def write_player_profiles_cloud(por_id: dict[int, dict[str, Any]]) -> int:
    """Grava todos os perfis individuais em lote na tabela indexada `_talentos_perfis`."""
    import pyarrow as pa

    client = get_client()
    ids_col: list[int] = []
    blobs_col: list[bytes] = []
    for jid, perf in por_id.items():
        ids_col.append(int(jid))
        blobs_col.append(gzip.compress(pickle.dumps(perf, protocol=pickle.HIGHEST_PROTOCOL), compresslevel=5))

    arrow_tbl = pa.table({
        "id_jogador": pa.array(ids_col, type=pa.int64()),
        "payload": pa.array(blobs_col, type=pa.binary()),
    })
    tmp_name = "_tmp_talentos_perfis"
    ref = tbl(CLOUD_PROFILES_TABLE)
    with client._write_lock:
        cur = client._cursor()
        try:
            cur.register(tmp_name, arrow_tbl)
            cur.execute(
                f"CREATE OR REPLACE TABLE {ref} AS "
                f"SELECT id_jogador, payload, CURRENT_TIMESTAMP AS atualizado_em FROM {tmp_name}"
            )
            cur.unregister(tmp_name)
        finally:
            cur.close()
    return len(ids_col)


def _schedule_swr(chave: str, fn: Callable[[], Any], persist_disk: bool) -> None:
    with _SWR_INFLIGHT_LOCK:
        if chave in _SWR_INFLIGHT:
            return
        _SWR_INFLIGHT.add(chave)

    def _refresh():
        try:
            resultado = fn()
            with _CACHE_LOCK:
                _CACHE[chave] = (time.monotonic(), resultado)
            if persist_disk:
                _write_disk(chave, resultado)
        except Exception:
            pass
        finally:
            with _SWR_INFLIGHT_LOCK:
                _SWR_INFLIGHT.discard(chave)

    _SWR_EXECUTOR.submit(_refresh)


def is_cached_in_memory(chave: str) -> bool:
    with _CACHE_LOCK:
        return chave in _CACHE


def query(sql: str, *, ttl: float = DEFAULT_TTL, cache_key: str | None = None) -> list[dict[str, Any]]:
    chave = f"q:{cache_key or sql}"
    return cached_compute(chave, lambda: get_client().consultar(sql), ttl=ttl, persist_disk=True)


def cached_compute(
    chave: str,
    fn: Callable[[], Any],
    *,
    ttl: float = DEFAULT_TTL,
    persist_disk: bool = True,
    cloud_cache: bool = False,
) -> Any:
    usar_cloud = cloud_cache or (chave in CLOUD_CACHE_KEYS)
    agora = time.monotonic()
    if ttl > 0:
        with _CACHE_LOCK:
            hit = _CACHE.get(chave)
            if hit is not None:
                idade = agora - hit[0]
                if idade < ttl:
                    return hit[1]
                if idade < ttl + MAX_STALE_EXTRA:
                    _schedule_swr(chave, fn, persist_disk)
                    return hit[1]

    with _lock_for(chave):
        agora = time.monotonic()
        if ttl > 0:
            with _CACHE_LOCK:
                hit = _CACHE.get(chave)
                if hit is not None:
                    idade = agora - hit[0]
                    if idade < ttl:
                        return hit[1]
                    if idade < ttl + MAX_STALE_EXTRA:
                        _schedule_swr(chave, fn, persist_disk)
                        return hit[1]
            if persist_disk:
                ok, stale, disk_val = _read_disk(chave, ttl)
                if ok:
                    with _CACHE_LOCK:
                        _CACHE[chave] = (time.monotonic(), disk_val)
                    if stale:
                        _schedule_swr(chave, fn, persist_disk)
                    return disk_val
            if usar_cloud:
                ok_c, cloud_val = _read_cloud_cache(chave)
                if ok_c:
                    with _CACHE_LOCK:
                        _CACHE[chave] = (time.monotonic(), cloud_val)
                    if persist_disk:
                        _write_disk(chave, cloud_val)
                    return cloud_val

        resultado = fn()
        if ttl > 0:
            with _CACHE_LOCK:
                _CACHE[chave] = (time.monotonic(), resultado)
            if persist_disk:
                _write_disk(chave, resultado)
        return resultado


def run_parallel(tasks: dict[str, Callable[[], Any]]) -> dict[str, Any]:
    """Executa múltiplas consultas/funções independentes em paralelo."""
    if len(tasks) <= 1:
        return {k: fn() for k, fn in tasks.items()}
    futs = {k: _EXECUTOR.submit(fn) for k, fn in tasks.items()}
    return {k: f.result() for k, f in futs.items()}


def clear_cache() -> int:
    with _CACHE_LOCK:
        n = len(_CACHE)
        _CACHE.clear()
    for pat in ("*.json", "*.pkl", "*.tmp"):
        for f in BQ_CACHE_DIR.glob(pat):
            try:
                f.unlink()
            except OSError:
                pass
    return n


# =============================================================================
# URLs de Imagens via Proxy Local Cacheado (/api/img/{tipo}/{id})
# =============================================================================

def img_clube(id_clube: int | None, url_salva: str | None = None) -> str | None:
    if id_clube is None:
        return None
    return f"/api/img/team/{int(id_clube)}"


def img_jogador(id_jogador: int | None, url_salva: str | None = None) -> str | None:
    if id_jogador is None:
        return None
    return f"/api/img/player/{int(id_jogador)}"


def img_liga(id_campeonato: int | None) -> str | None:
    if id_campeonato is None:
        return None
    return f"/api/img/unique-tournament/{int(id_campeonato)}"


def img_tecnico(id_tecnico: int | None) -> str | None:
    if id_tecnico is None:
        return None
    return f"/api/img/manager/{int(id_tecnico)}"
