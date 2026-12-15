"""Backup diario automatico do PostgreSQL local (Docker: futebol-postgres) para o Google Drive via rclone.

- Gera dump SQL compactado (.sql.gz) dos schemas da aplicacao:
  public, galileu_private, nostradamus_private, odds_private
- Nome do arquivo no Drive: YYYY-MM-DD_HH-MM-SS.sql.gz
- Envia via rclone para o remote 'futebol_drive:' (pasta 1uEjJO06qFo_TFEu7G_KIFE3zwTkEIUNb)
- Valida o tamanho exato no Drive antes de remover backups antigos
- Mantem os ultimos 3 backups (deleta permanentemente os mais antigos sem acumular na lixeira)
"""
from __future__ import annotations

import gzip
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuracao
# ---------------------------------------------------------------------------
DOCKER_CONTAINER = "futebol-postgres"
PG_USER = "postgres"
PG_DB = "postgres"
SCHEMAS = ("public", "galileu_private", "nostradamus_private", "odds_private")

RCLONE_REMOTE = "futebol_drive:"
KEEP_LAST_N = 3
MIN_VALID_SIZE_BYTES = 100 * 1024  # 100 KB minimo de sanidade
BACKUP_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.sql\.gz$")

SCRIPT_DIR = Path(__file__).resolve().parent
LOG_DIR = SCRIPT_DIR / "backups_logs"
LOG_FILE = LOG_DIR / "backup_postgres_drive.log"


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("backup_postgres_drive")
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    if not logger.handlers:
        fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(sh)
    return logger


def find_rclone() -> str:
    found = shutil.which("rclone")
    if found:
        return found
    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates = [
        local_app / "Microsoft" / "WinGet" / "Links" / "rclone.exe",
        Path(r"C:\Program Files\rclone\rclone.exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    # Busca em WinGet Packages
    pkgs = local_app / "Microsoft" / "WinGet" / "Packages"
    if pkgs.is_dir():
        for exe in pkgs.rglob("rclone.exe"):
            return str(exe)
    raise FileNotFoundError("rclone.exe nao encontrado no sistema.")


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_NO_WINDOW,
    )


def ensure_postgres_running(logger: logging.Logger) -> None:
    res = _run(["docker", "inspect", "-f", "{{.State.Running}}", DOCKER_CONTAINER], timeout=30)
    if res.returncode != 0:
        raise RuntimeError(
            f"Container '{DOCKER_CONTAINER}' nao encontrado ou Docker Desktop desligado: {res.stderr.strip()}"
        )
    if res.stdout.strip().lower() != "true":
        logger.info("Container '%s' parado. Iniciando...", DOCKER_CONTAINER)
        start = _run(["docker", "start", DOCKER_CONTAINER], timeout=60)
        if start.returncode != 0:
            raise RuntimeError(f"Falha ao iniciar container: {start.stderr.strip()}")

    for _ in range(30):
        ready = _run(
            ["docker", "exec", DOCKER_CONTAINER, "pg_isready", "-U", PG_USER, "-d", PG_DB],
            timeout=15,
        )
        if ready.returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError(f"PostgreSQL no container '{DOCKER_CONTAINER}' nao ficou pronto a tempo.")


def dump_postgres_gzip(dest_path: Path, logger: logging.Logger) -> int:
    cmd = [
        "docker", "exec", DOCKER_CONTAINER,
        "pg_dump", "-U", PG_USER, "-d", PG_DB,
        "--no-owner", "--no-acl", "--format=plain",
    ]
    for schema in SCHEMAS:
        cmd.extend(["-n", schema])

    logger.info("Gerando dump compactado em %s ...", dest_path.name)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
    assert proc.stdout is not None and proc.stderr is not None

    with gzip.open(dest_path, "wb", compresslevel=6) as gz:
        while True:
            chunk = proc.stdout.read(1024 * 1024)
            if not chunk:
                break
            gz.write(chunk)

    stderr_bytes = proc.stderr.read()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"pg_dump falhou (exit {rc}): {stderr_bytes.decode('utf-8', errors='replace')}")

    size = dest_path.stat().st_size
    if size < MIN_VALID_SIZE_BYTES:
        raise RuntimeError(f"Arquivo de backup muito pequeno ({size} bytes); abortando upload.")

    with gzip.open(dest_path, "rb") as gz:
        head = gz.read(512)
        if b"PostgreSQL database dump" not in head:
            raise RuntimeError("Cabecalho esperado do pg_dump nao encontrado no arquivo gerado.")

    logger.info("Dump concluido e validado: %.2f MB (%d bytes)", size / (1024 * 1024), size)
    return size


RCLONE_COMMON_FLAGS = (
    "--retries", "5",
    "--retries-sleep", "20s",
    "--low-level-retries", "10",
    "--drive-pacer-min-sleep", "100ms",
    "--drive-pacer-burst", "50",
)
RCLONE_RETRYABLE_HINTS = (
    "rate_limit_exceeded",
    "ratelimitexceeded",
    "userratelimitexceeded",
    "quota exceeded",
    "error 403",
    "error 429",
    "500 internal",
    "502 bad gateway",
    "503 service unavailable",
    "504 gateway timeout",
    "connection reset",
    "timeout",
    "eof",
)


def _run_rclone_with_retry(
    cmd_builder,
    timeout: int,
    logger: logging.Logger,
    label: str,
    max_attempts: int = 4,
    backoffs: tuple[int, ...] = (45, 90, 150),
) -> subprocess.CompletedProcess:
    last_res: subprocess.CompletedProcess | None = None
    for attempt in range(1, max_attempts + 1):
        res = _run(cmd_builder(attempt), timeout=timeout)
        if res.returncode == 0:
            return res
        last_res = res
        low = (res.stderr or "").lower()
        if attempt < max_attempts and any(h in low for h in RCLONE_RETRYABLE_HINTS):
            wait_s = backoffs[min(attempt - 1, len(backoffs) - 1)]
            logger.warning(
                "%s falhou por erro transitorio/quota do Google Drive (tentativa %d/%d); aguardando %ds...",
                label, attempt, max_attempts, wait_s,
            )
            time.sleep(wait_s)
            continue
        break
    assert last_res is not None
    return last_res


def upload_and_verify(rclone_exe: str, local_path: Path, drive_name: str, expected_size: int, logger: logging.Logger) -> list[dict]:
    logger.info("Enviando '%s' (%.2f MB) para %s ...", drive_name, expected_size / (1024 * 1024), RCLONE_REMOTE)

    def _copy_cmd(attempt: int) -> list[str]:
        cmd = [
            rclone_exe, "copyto",
            str(local_path),
            f"{RCLONE_REMOTE}{drive_name}",
            "--no-traverse",
            "--drive-chunk-size", "64M",
            *RCLONE_COMMON_FLAGS,
        ]
        if attempt == 1:
            cmd.append("--no-check-dest")
        return cmd

    up = _run_rclone_with_retry(_copy_cmd, timeout=1800, logger=logger, label="rclone copyto")
    if up.returncode != 0:
        raise RuntimeError(f"rclone copyto falhou (exit {up.returncode}): {up.stderr.strip()}")

    ls = _run_rclone_with_retry(
        lambda _attempt: [rclone_exe, "lsjson", RCLONE_REMOTE, "--files-only", *RCLONE_COMMON_FLAGS],
        timeout=300,
        logger=logger,
        label="rclone lsjson",
    )
    if ls.returncode != 0:
        raise RuntimeError(f"rclone lsjson falhou (exit {ls.returncode}): {ls.stderr.strip()}")

    files = json.loads(ls.stdout or "[]")
    uploaded = next((f for f in files if f.get("Name") == drive_name), None)
    if not uploaded:
        raise RuntimeError(f"Arquivo '{drive_name}' nao encontrado no Drive apos upload.")

    remote_size = int(uploaded.get("Size", -1))
    if remote_size != expected_size:
        raise RuntimeError(f"Tamanho divergente no Drive: local={expected_size}, remoto={remote_size}")

    logger.info("Upload confirmado no Drive! Nome=%s | Tamanho=%d bytes", drive_name, remote_size)
    return files


def prune_old_backups(rclone_exe: str, remote_files: list[dict], keep_last_n: int, logger: logging.Logger) -> None:
    backups = [f for f in remote_files if BACKUP_NAME_RE.match(f.get("Name", ""))]
    backups.sort(key=lambda f: f["Name"], reverse=True)

    kept = backups[:keep_last_n]
    to_delete = backups[keep_last_n:]
    logger.info("Retencao (ultimos %d): mantendo %d, removendo %d", keep_last_n, len(kept), len(to_delete))

    for old in to_delete:
        name = old["Name"]
        dl = _run_rclone_with_retry(
            lambda _attempt, target=name: [
                rclone_exe, "deletefile", f"{RCLONE_REMOTE}{target}",
                "--drive-use-trash=false",
                *RCLONE_COMMON_FLAGS,
            ],
            timeout=300,
            logger=logger,
            label=f"rclone deletefile ({name})",
            max_attempts=3,
        )
        if dl.returncode != 0:
            logger.warning("Falha ao remover backup antigo '%s': %s", name, dl.stderr.strip())
        else:
            logger.info("Backup antigo removido permanentemente: %s", name)


def main() -> int:
    logger = setup_logging()
    logger.info("=== Iniciando backup diario PostgreSQL -> Google Drive ===")
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"{stamp}.sql.gz"

    tmp_dir = Path(tempfile.mkdtemp(prefix="futebol_pg_backup_"))
    tmp_file = tmp_dir / filename
    try:
        rclone_exe = find_rclone()
        ensure_postgres_running(logger)
        size = dump_postgres_gzip(tmp_file, logger)
        remote_files = upload_and_verify(rclone_exe, tmp_file, filename, size, logger)
        prune_old_backups(rclone_exe, remote_files, KEEP_LAST_N, logger)
        logger.info("=== Backup diario concluido com sucesso ===")
        return 0
    except Exception as exc:
        logger.exception("Falha no backup diario: %s", exc)
        return 1
    finally:
        try:
            if tmp_file.exists():
                tmp_file.unlink()
            if tmp_dir.exists():
                tmp_dir.rmdir()
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
