"""Camada de acesso ao BigQuery para o Web App ScoutMatch.

Recursos de performance:
  - Cache em 2 níveis (memória + disco em `.bq_cache/`, TTL padrão 30 min)
  - Single-flight por chave (evita consultas idênticas simultâneas)
  - Pool de threads `run_parallel()` para executar queries independentes em paralelo
  - Proxy local com cache em disco para fotos de atletas e escudos (`/api/img/{tipo}/{id}`)
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = Path(__file__).resolve().parent
BQ_CACHE_DIR = WEB_DIR / ".bq_cache"
BQ_CACHE_DIR.mkdir(exist_ok=True)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bigquery_db import BigQueryClient  # noqa: E402

_CLIENT_LOCK = threading.Lock()
_CLIENT: BigQueryClient | None = None

_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, Any]] = {}
_KEY_LOCKS_GUARD = threading.Lock()
_KEY_LOCKS: dict[str, threading.Lock] = {}

_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="bq_pool")
DEFAULT_TTL = 1800.0  # 30 minutos (limpável a qualquer momento pelo botão Atualizar)


def get_client() -> BigQueryClient:
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = BigQueryClient()
        return _CLIENT


def tbl(nome: str) -> str:
    c = get_client()
    return f"`{c.project_id}.{c.dataset_id}.{nome}`"


def sql_str(valor: str) -> str:
    escapado = str(valor).replace("\\", "\\\\").replace("'", "\\'")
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


def _disk_path(chave: str) -> Path:
    h = hashlib.sha1(chave.encode("utf-8")).hexdigest()
    return BQ_CACHE_DIR / f"{h}.json"


def _read_disk(chave: str, ttl: float) -> tuple[bool, Any]:
    p = _disk_path(chave)
    if not p.is_file():
        return False, None
    try:
        idade = time.time() - p.stat().st_mtime
        if idade > ttl:
            return False, None
        return True, json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return False, None


def _write_disk(chave: str, valor: Any) -> None:
    p = _disk_path(chave)
    try:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(valor, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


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
            if hit is not None and (agora - hit[0]) < ttl:
                return hit[1]

    with _lock_for(chave):
        agora = time.monotonic()
        if ttl > 0:
            with _CACHE_LOCK:
                hit = _CACHE.get(chave)
                if hit is not None and (agora - hit[0]) < ttl:
                    return hit[1]
            if persist_disk:
                ok, disk_val = _read_disk(chave, ttl)
                if ok:
                    with _CACHE_LOCK:
                        _CACHE[chave] = (time.monotonic(), disk_val)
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
    for f in BQ_CACHE_DIR.glob("*.json"):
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
