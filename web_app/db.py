"""Camada de acesso ao MotherDuck / DuckDB para o Web App Futebol em Dados.

Recursos de performance:
  - Cache em 2 níveis (memória + disco binário rápido `.pkl` em `.bq_cache/`, TTL 24h)
  - Stale-While-Revalidate (SWR): retorna dados em cache instantaneamente e atualiza em segundo plano
  - Single-flight por chave (evita consultas idênticas simultâneas)
  - Pool de threads `run_parallel()` para executar queries independentes em paralelo
  - Proxy local com cache em disco para fotos de atletas e escudos (`/api/img/{tipo}/{id}`)
"""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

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
) -> Any:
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
