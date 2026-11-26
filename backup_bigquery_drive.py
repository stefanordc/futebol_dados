"""Backup diário automático do BigQuery (futebol-515411.futebol) para o Google Drive via rclone.

Funciona 100% sem Docker — tanto no GitHub Actions (na nuvem, mesmo com o PC desligado)
quanto localmente no Windows.

- Exporta TODAS as tabelas do dataset via API nativa `tabledata.list` (custo zero de queries no Sandbox)
- Salva por tabela:
    - schemas/<tabela>.json       (schema oficial no BigQuery)
    - dados/<tabela>.ndjson.gz    (registros em NDJSON prontos para restauração)
- Inclui também config/campeonatos.json e config/clubes.json (quando presentes)
- Gera manifest.json com contagem exata de linhas, tamanhos e checksum SHA-256
- Empacota tudo em YYYY-MM-DD_HH-MM-SS_bigquery.tar.gz
- Envia via rclone para 'futebol_drive:', valida tamanho exato no Drive e mantém os últimos 3 backups

Modos de autenticação suportados (nesta ordem):
  1. Variável de ambiente GCP_SA_KEY (JSON da Service Account ou caminho do arquivo)
  2. Variável de ambiente GOOGLE_APPLICATION_CREDENTIALS (caminho do JSON da Service Account)
  3. Variável de ambiente BQ_ACCESS_TOKEN (Bearer token OAuth2 direto)
  4. Fallback local: `gcloud auth print-access-token` (usando BQ_ACCOUNT / conta padrão)

Restauração de emergência:
  python backup_bigquery_drive.py --restaurar caminho/para/2026-11-26_22-00-00_bigquery.tar.gz
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:
    httpx = None

try:
    from google.oauth2 import service_account
    try:
        from google.auth.transport.requests import Request as GoogleAuthRequest
    except ImportError:
        from google.auth.transport.urllib3 import Request as _Urllib3Request
        import urllib3 as _urllib3

        def GoogleAuthRequest():  # type: ignore[misc]
            return _Urllib3Request(_urllib3.PoolManager())
except ImportError:
    GoogleAuthRequest = None
    service_account = None

# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
LOG_DIR = SCRIPT_DIR / "backups_logs"
LOG_FILE = LOG_DIR / "backup_bigquery_drive.log"

BASE_API = "https://bigquery.googleapis.com/bigquery/v2"
UPLOAD_API = "https://bigquery.googleapis.com/upload/bigquery/v2"
BQ_SCOPES = ["https://www.googleapis.com/auth/bigquery"]
BRASILIA_TZ = timezone(timedelta(hours=-3))

DEFAULT_PROJECT_ID = "futebol-515411"
DEFAULT_DATASET_ID = "futebol"
DEFAULT_LOCATION = "southamerica-east1"
DEFAULT_ACCOUNT = "stefanobrunofaria@gmail.com"
DEFAULT_RCLONE_REMOTE = "futebol_drive:"

KEEP_LAST_N = 3
MIN_VALID_SIZE_BYTES = 20 * 1024  # 20 KB mínimo de sanidade
BACKUP_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_bigquery\.tar\.gz$")
CONFIG_FILES_TO_INCLUDE = ("campeonatos.json", "clubes.json")

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _carregar_env_local() -> None:
    env_path = SCRIPT_DIR / ".env"
    if not env_path.is_file():
        return
    try:
        for linha in env_path.read_text(encoding="utf-8-sig").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, valor = linha.split("=", 1)
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            if chave and chave not in os.environ:
                os.environ[chave] = valor
    except Exception:
        pass


_carregar_env_local()


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("backup_bigquery_drive")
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
    pkgs = local_app / "Microsoft" / "WinGet" / "Packages"
    if pkgs.is_dir():
        for exe in pkgs.rglob("rclone.exe"):
            return str(exe)
    raise FileNotFoundError("rclone não encontrado no sistema.")


def _find_gcloud() -> str:
    for nome in ("gcloud.cmd", "gcloud.exe", "gcloud"):
        found = shutil.which(nome)
        if found:
            return found
    for cand in (
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Cloud SDK" / "google-cloud-sdk" / "bin" / "gcloud.cmd",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Cloud SDK" / "google-cloud-sdk" / "bin" / "gcloud.cmd",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google" / "Cloud SDK" / "google-cloud-sdk" / "bin" / "gcloud.cmd",
    ):
        if cand.is_file():
            return str(cand)
    raise FileNotFoundError("gcloud CLI não encontrado e nenhuma credencial GCP_SA_KEY/GOOGLE_APPLICATION_CREDENTIALS definida.")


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


# ---------------------------------------------------------------------------
# Cliente BigQuery leve (suporta Service Account no CI e gcloud local)
# ---------------------------------------------------------------------------
class BigQueryBackupClient:
    def __init__(self, project_id: str, dataset_id: str, location: str, account: str):
        self.project_id = project_id
        self.dataset_id = dataset_id
        self.location = location
        self.account = account
        self._token: str | None = None
        self._token_ts: float = 0.0
        self._token_lock = threading.Lock()
        self._sa_creds = self._init_sa_credentials()
        self._http = (
            httpx.Client(
                http2=False,
                timeout=httpx.Timeout(120.0, connect=20.0),
                limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
            )
            if httpx is not None
            else None
        )

    def _init_sa_credentials(self):
        sa_raw = (os.environ.get("GCP_SA_KEY") or "").strip()
        gac_path = (os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or "").strip()

        if not sa_raw and not gac_path:
            return None

        if service_account is None:
            raise RuntimeError(
                "Credencial de Service Account detectada, mas o pacote 'google-auth' não está instalado. "
                "Instale com: pip install google-auth"
            )

        if sa_raw:
            if sa_raw.startswith("{"):
                info = json.loads(sa_raw)
                return service_account.Credentials.from_service_account_info(info, scopes=BQ_SCOPES)
            p = Path(sa_raw)
            if p.is_file():
                return service_account.Credentials.from_service_account_file(str(p), scopes=BQ_SCOPES)
            raise RuntimeError("GCP_SA_KEY definida, mas não é um JSON válido nem um caminho de arquivo existente.")

        p = Path(gac_path)
        if not p.is_file():
            raise RuntimeError(f"Arquivo GOOGLE_APPLICATION_CREDENTIALS não encontrado: {gac_path}")
        return service_account.Credentials.from_service_account_file(str(p), scopes=BQ_SCOPES)

    def _get_token(self, force: bool = False) -> str:
        with self._token_lock:
            now = time.monotonic()
            if not force and self._token and (now - self._token_ts) < 2400:
                return self._token

            # 1. Service Account (GitHub Actions / servidor)
            if self._sa_creds is not None:
                self._sa_creds.refresh(GoogleAuthRequest())
                self._token = self._sa_creds.token
                self._token_ts = now
                return self._token

            # 2. Token direto via env (ex.: google-github-actions/auth)
            env_token = (os.environ.get("BQ_ACCESS_TOKEN") or "").strip()
            if env_token:
                self._token = env_token
                self._token_ts = now
                return self._token

            # 3. Fallback local via gcloud CLI
            gcloud = _find_gcloud()
            cmd = [gcloud, "auth", "print-access-token"]
            if self.account:
                cmd.append(f"--account={self.account}")
            res = _run(cmd, timeout=45)
            if res.returncode != 0 or not res.stdout.strip():
                raise RuntimeError(f"Falha ao obter token gcloud: {res.stderr.strip() or res.stdout.strip()}")
            self._token = res.stdout.strip()
            self._token_ts = now
            return self._token

    def request(
        self,
        method: str,
        url: str,
        body: bytes | None = None,
        content_type: str = "application/json; charset=UTF-8",
        timeout: int = 120,
        allow_404: bool = False,
    ) -> dict[str, Any] | None:
        for attempt in range(1, 5):
            token = self._get_token(force=(attempt > 1))
            headers = {"Authorization": f"Bearer {token}"}
            if body is not None:
                headers["Content-Type"] = content_type

            if self._http is not None:
                try:
                    resp = self._http.request(method, url, content=body, headers=headers, timeout=float(timeout))
                    if resp.status_code == 404 and allow_404:
                        return None
                    if resp.status_code == 401 and attempt < 4:
                        continue
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < 4:
                        time.sleep(2.0 * attempt)
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"BigQuery HTTP {resp.status_code} em {method} {url}: {resp.text}")
                    return json.loads(resp.text) if resp.text.strip() else {}
                except httpx.HTTPError as exc:
                    if attempt < 4:
                        time.sleep(2.0 * attempt)
                        continue
                    raise RuntimeError(f"Erro de rede BigQuery ({url}): {exc}") from exc

            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw.strip() else {}
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")
                if exc.code == 404 and allow_404:
                    return None
                if exc.code == 401 and attempt < 4:
                    continue
                if exc.code in (429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(2.0 * attempt)
                    continue
                raise RuntimeError(f"BigQuery HTTP {exc.code} em {method} {url}: {err_body}") from exc
            except urllib.error.URLError as exc:
                if attempt < 4:
                    time.sleep(2.0 * attempt)
                    continue
                raise RuntimeError(f"Erro de rede BigQuery ({url}): {exc}") from exc
        return None

    def list_tables(self) -> list[str]:
        tables: list[str] = []
        page_token: str | None = None
        while True:
            qs = "?maxResults=200"
            if page_token:
                qs += f"&pageToken={urllib.parse.quote(page_token)}"
            url = f"{BASE_API}/projects/{self.project_id}/datasets/{self.dataset_id}/tables{qs}"
            data = self.request("GET", url) or {}
            for item in data.get("tables") or []:
                if item.get("type") in (None, "TABLE"):
                    tid = (item.get("tableReference") or {}).get("tableId")
                    if tid:
                        tables.append(tid)
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return sorted(tables)

    def get_table_meta(self, table_id: str) -> dict[str, Any]:
        url = f"{BASE_API}/projects/{self.project_id}/datasets/{self.dataset_id}/tables/{table_id}"
        meta = self.request("GET", url)
        if not meta:
            raise RuntimeError(f"Tabela '{table_id}' não encontrada em {self.project_id}.{self.dataset_id}")
        return meta

    def export_table_to_ndjson_gz(
        self,
        table_id: str,
        schema_dest: Path,
        data_dest: Path,
    ) -> dict[str, Any]:
        meta = self.get_table_meta(table_id)
        schema_fields = (meta.get("schema") or {}).get("fields") or []
        expected_rows = int(meta.get("numRows") or 0)

        schema_dest.write_text(
            json.dumps(schema_fields, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        colunas = [(f["name"], f["type"], f.get("mode", "NULLABLE")) for f in schema_fields]

        def _conv(v: Any, ctype: str) -> Any:
            if v is None:
                return None
            if ctype in ("INTEGER", "INT64"):
                return int(v)
            if ctype in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
                return float(v)
            if ctype in ("BOOLEAN", "BOOL"):
                return str(v).lower() == "true"
            return v

        def _decode_row(raw_row: dict[str, Any]) -> dict[str, Any]:
            vals = raw_row.get("f") or []
            obj: dict[str, Any] = {}
            for (cname, ctype, cmode), cell in zip(colunas, vals):
                v = cell.get("v")
                if cmode == "REPEATED":
                    obj[cname] = [_conv(item.get("v"), ctype) for item in (v or [])]
                else:
                    obj[cname] = _conv(v, ctype)
            return obj

        exported_rows = 0
        page_token: str | None = None
        with gzip.open(data_dest, "wt", encoding="utf-8", compresslevel=6) as gz:
            while True:
                qs = "?maxResults=10000"
                if page_token:
                    qs += f"&pageToken={urllib.parse.quote(page_token)}"
                url = f"{BASE_API}/projects/{self.project_id}/datasets/{self.dataset_id}/tables/{table_id}/data{qs}"
                resp = self.request("GET", url) or {}
                rows = resp.get("rows") or []
                if rows:
                    lines = [
                        json.dumps(_decode_row(r), ensure_ascii=False, separators=(",", ":"))
                        for r in rows
                    ]
                    gz.write("\n".join(lines) + "\n")
                    exported_rows += len(rows)
                page_token = resp.get("pageToken")
                if not page_token:
                    break

        if expected_rows > 0 and exported_rows != expected_rows:
            raise RuntimeError(
                f"Contagem divergente em '{table_id}': BigQuery numRows={expected_rows}, exportado={exported_rows}"
            )

        return {
            "tabela": table_id,
            "linhas": exported_rows,
            "tamanho_gz_bytes": data_dest.stat().st_size,
            "sha256_gz": _sha256(data_dest),
            "colunas": len(schema_fields),
        }

    def close(self) -> None:
        if self._http is not None:
            try:
                self._http.close()
            except Exception:
                pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Empacotamento, Upload no Drive, Verificação e Retenção
# ---------------------------------------------------------------------------
def criar_pacote_backup(
    client: BigQueryBackupClient,
    dest_tar_gz: Path,
    logger: logging.Logger,
) -> dict[str, Any]:
    t0 = time.monotonic()
    tables = client.list_tables()
    if not tables:
        raise RuntimeError(f"Nenhuma tabela encontrada em {client.project_id}.{client.dataset_id}.")

    logger.info(
        "Dataset %s.%s: %d tabela(s) detectada(s): %s",
        client.project_id, client.dataset_id, len(tables), ", ".join(tables),
    )

    stage_dir = dest_tar_gz.parent / "stage"
    schemas_dir = stage_dir / "schemas"
    dados_dir = stage_dir / "dados"
    config_dir = stage_dir / "config"
    schemas_dir.mkdir(parents=True, exist_ok=True)
    dados_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    resultados_tabelas: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {
            pool.submit(
                client.export_table_to_ndjson_gz,
                tid,
                schemas_dir / f"{tid}.json",
                dados_dir / f"{tid}.ndjson.gz",
            ): tid
            for tid in tables
        }
        for fut in as_completed(futs):
            tid = futs[fut]
            info = fut.result()
            resultados_tabelas.append(info)
            logger.info(
                "  Exportado %-24s | %8d linha(s) | %6.2f MB (.ndjson.gz)",
                info["tabela"], info["linhas"], info["tamanho_gz_bytes"] / (1024 * 1024),
            )

    resultados_tabelas.sort(key=lambda r: r["tabela"])

    configs_incluidos: list[dict[str, Any]] = []
    for cfg_name in CONFIG_FILES_TO_INCLUDE:
        src = SCRIPT_DIR / cfg_name
        if src.is_file():
            dst = config_dir / cfg_name
            shutil.copy2(src, dst)
            configs_incluidos.append({
                "arquivo": cfg_name,
                "tamanho_bytes": dst.stat().st_size,
                "sha256": _sha256(dst),
            })
            logger.info("  Config incluído: %s (%d bytes)", cfg_name, dst.stat().st_size)
        else:
            logger.warning("  Config não encontrado (ignorado): %s", src)

    total_linhas = sum(r["linhas"] for r in resultados_tabelas)
    manifest = {
        "gerado_em_brasilia": datetime.now(BRASILIA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "project_id": client.project_id,
        "dataset_id": client.dataset_id,
        "location": client.location,
        "total_tabelas": len(resultados_tabelas),
        "total_linhas": total_linhas,
        "tabelas": resultados_tabelas,
        "configs": configs_incluidos,
    }
    manifest_path = stage_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Cria o arquivo .tar.gz final (usa compresslevel=1 no wrapper porque os .ndjson.gz já estão comprimidos)
    with tarfile.open(dest_tar_gz, "w:gz", compresslevel=1) as tar:
        tar.add(manifest_path, arcname="manifest.json")
        for sub in ("schemas", "dados", "config"):
            sub_dir = stage_dir / sub
            for item in sorted(sub_dir.iterdir()):
                tar.add(item, arcname=f"{sub}/{item.name}")

    # Validação local de integridade do pacote
    size = dest_tar_gz.stat().st_size
    if size < MIN_VALID_SIZE_BYTES:
        raise RuntimeError(f"Pacote de backup muito pequeno ({size} bytes); abortando upload.")
    with tarfile.open(dest_tar_gz, "r:gz") as tar:
        names = tar.getnames()
        if "manifest.json" not in names:
            raise RuntimeError("manifest.json ausente no pacote gerado.")

    dur = time.monotonic() - t0
    logger.info(
        "Pacote validado: %s | %.2f MB (%d bytes) | %d tabelas | %d linhas | %.1fs",
        dest_tar_gz.name, size / (1024 * 1024), size, len(resultados_tabelas), total_linhas, dur,
    )
    return {"size": size, "manifest": manifest}


def upload_and_verify(
    rclone_exe: str,
    rclone_remote: str,
    local_path: Path,
    drive_name: str,
    expected_size: int,
    logger: logging.Logger,
) -> list[dict[str, Any]]:
    logger.info("Enviando '%s' (%.2f MB) para %s ...", drive_name, expected_size / (1024 * 1024), rclone_remote)
    up = _run(
        [
            rclone_exe, "copyto",
            str(local_path),
            f"{rclone_remote}{drive_name}",
            "--retries", "3",
            "--low-level-retries", "5",
        ],
        timeout=900,
    )
    if up.returncode != 0:
        raise RuntimeError(f"rclone copyto falhou (exit {up.returncode}): {up.stderr.strip()}")

    ls = _run([rclone_exe, "lsjson", rclone_remote, "--files-only"], timeout=120)
    if ls.returncode != 0:
        raise RuntimeError(f"rclone lsjson falhou (exit {ls.returncode}): {ls.stderr.strip()}")

    files = json.loads(ls.stdout or "[]")
    uploaded = next((f for f in files if f.get("Name") == drive_name), None)
    if not uploaded:
        raise RuntimeError(f"Arquivo '{drive_name}' não encontrado no Drive após upload.")

    remote_size = int(uploaded.get("Size", -1))
    if remote_size != expected_size:
        raise RuntimeError(f"Tamanho divergente no Drive: local={expected_size}, remoto={remote_size}")

    logger.info("Upload confirmado no Drive! Nome=%s | Tamanho=%d bytes", drive_name, remote_size)
    return files


def prune_old_backups(
    rclone_exe: str,
    rclone_remote: str,
    remote_files: list[dict[str, Any]],
    keep_last_n: int,
    logger: logging.Logger,
) -> None:
    backups = [f for f in remote_files if BACKUP_NAME_RE.match(f.get("Name", ""))]
    backups.sort(key=lambda f: f["Name"], reverse=True)

    kept = backups[:keep_last_n]
    to_delete = backups[keep_last_n:]
    logger.info(
        "Retenção BigQuery (últimos %d): mantendo %d, removendo %d",
        keep_last_n, len(kept), len(to_delete),
    )

    for old in to_delete:
        name = old["Name"]
        dl = _run(
            [rclone_exe, "deletefile", f"{rclone_remote}{name}", "--drive-use-trash=false"],
            timeout=120,
        )
        if dl.returncode != 0:
            logger.warning("Falha ao remover backup antigo '%s': %s", name, dl.stderr.strip())
        else:
            logger.info("Backup antigo removido permanentemente: %s", name)


# ---------------------------------------------------------------------------
# Restauração opcional a partir de um .tar.gz do Drive
# ---------------------------------------------------------------------------
def restaurar_backup(tar_path: Path, project_id: str, dataset_id: str, logger: logging.Logger) -> int:
    if not tar_path.is_file():
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {tar_path}")

    sys.path.insert(0, str(SCRIPT_DIR))
    from bigquery_db import BigQueryClient

    bq = BigQueryClient(project_id=project_id, dataset_id=dataset_id)
    bq.garantir_dataset()

    with tempfile.TemporaryDirectory(prefix="futebol_bq_restore_") as tmp:
        tmp_dir = Path(tmp)
        with tarfile.open(tar_path, "r:gz") as tar:
            tar.extractall(tmp_dir)

        manifest = json.loads((tmp_dir / "manifest.json").read_text(encoding="utf-8"))
        logger.info(
            "Restaurando backup de %s (%d tabelas, %d linhas) -> %s.%s",
            manifest.get("gerado_em_brasilia"),
            manifest.get("total_tabelas"),
            manifest.get("total_linhas"),
            project_id,
            dataset_id,
        )

        for tab_info in manifest.get("tabelas") or []:
            tid = tab_info["tabela"]
            schema_fields = json.loads((tmp_dir / "schemas" / f"{tid}.json").read_text(encoding="utf-8"))
            gz_path = tmp_dir / "dados" / f"{tid}.ndjson.gz"
            linhas: list[dict[str, Any]] = []
            with gzip.open(gz_path, "rt", encoding="utf-8") as gz:
                for line in gz:
                    line = line.strip()
                    if line:
                        linhas.append(json.loads(line))
            bq.carregar_ndjson(
                tid,
                linhas,
                write_disposition="WRITE_TRUNCATE",
                schema_fields=schema_fields,
            )
            logger.info("  Tabela restaurada: %-24s (%d linhas)", tid, len(linhas))

    logger.info("=== Restauração concluída com sucesso ===")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backup diário BigQuery -> Google Drive via rclone (100% sem Docker)"
    )
    parser.add_argument("--projeto", default=os.environ.get("BQ_PROJECT_ID", DEFAULT_PROJECT_ID))
    parser.add_argument("--dataset", default=os.environ.get("BQ_DATASET", DEFAULT_DATASET_ID))
    parser.add_argument("--location", default=os.environ.get("BQ_LOCATION", DEFAULT_LOCATION))
    parser.add_argument("--account", default=os.environ.get("BQ_ACCOUNT", DEFAULT_ACCOUNT))
    parser.add_argument("--remote", default=os.environ.get("RCLONE_REMOTE", DEFAULT_RCLONE_REMOTE))
    parser.add_argument("--manter", type=int, default=KEEP_LAST_N, help="Quantidade de backups a manter no Drive")
    parser.add_argument("--sem-upload", action="store_true", help="Apenas gera e valida o pacote localmente (teste)")
    parser.add_argument("--restaurar", default="", help="Caminho de um arquivo *_bigquery.tar.gz para restaurar no BigQuery")
    args = parser.parse_args()

    logger = setup_logging()

    if args.restaurar:
        return restaurar_backup(Path(args.restaurar), args.projeto, args.dataset, logger)

    logger.info("=== Iniciando backup diário BigQuery (%s.%s) -> Google Drive ===", args.projeto, args.dataset)
    stamp = datetime.now(BRASILIA_TZ).strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"{stamp}_bigquery.tar.gz"

    tmp_dir = Path(tempfile.mkdtemp(prefix="futebol_bq_backup_"))
    tmp_file = tmp_dir / filename
    client = BigQueryBackupClient(args.projeto, args.dataset, args.location, args.account)
    try:
        rclone_exe = None if args.sem_upload else find_rclone()
        info = criar_pacote_backup(client, tmp_file, logger)
        if not args.sem_upload:
            assert rclone_exe is not None
            remote_files = upload_and_verify(rclone_exe, args.remote, tmp_file, filename, info["size"], logger)
            prune_old_backups(rclone_exe, args.remote, remote_files, args.manter, logger)
        else:
            logger.info("Modo --sem-upload: pacote gerado e validado com sucesso (upload ignorado).")
        logger.info("=== Backup diário BigQuery concluído com sucesso ===")
        return 0
    except Exception as exc:
        logger.exception("Falha no backup diário BigQuery: %s", exc)
        return 1
    finally:
        client.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
