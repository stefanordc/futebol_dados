"""Sincroniza tabelas do PostgreSQL local (SUPABASE_DB_URL) para o BigQuery (futebol-515411).

Por que batch load (`bq load --replace`) em vez de INSERT/UPDATE direto no BigQuery?
- O projeto futebol-515411 esta no BigQuery Sandbox (gratuito, sem billing), onde DML
  (INSERT/UPDATE/DELETE) e streaming inserts sao bloqueados pelo Google Cloud.
- Batch load via NDJSON compactado (.jsonl.gz) e 100% gratuito no Sandbox, mantem os IDs
  identicos aos do PostgreSQL e ainda renova o prazo de expiracao das tabelas no Sandbox.

Uso:
  python sync_postgres_to_bigquery.py                 # sincroniza todas as tabelas alteradas/todas
  python sync_postgres_to_bigquery.py --fotmob        # sincroniza apenas as 14 tabelas do FotMob
  python sync_postgres_to_bigquery.py public.jogos    # sincroniza tabelas especificas
"""
from __future__ import annotations

import argparse
import datetime as dt
import decimal
import gzip
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

DIR = Path(__file__).resolve().parent
load_dotenv(DIR / ".env")

PROJECT_ID = os.environ.get("BQ_PROJECT_ID", "futebol-515411")
LOCATION = os.environ.get("BQ_LOCATION", "southamerica-east1")
ALL_SCHEMAS = ("public", "galileu_private", "nostradamus_private", "odds_private")

FOTMOB_TABLES = (
    "public.continentes",
    "public.paises",
    "public.campeonatos",
    "public.clubes",
    "public.clubes_fontes",
    "public.tecnicos",
    "public.arbitros",
    "public.jogadores",
    "public.jogadores_fontes",
    "public.jogos",
    "public.odds_fotmob",
    "public.estatisticas",
    "public.individual",
    "public.finalizacoes",
)

DADOS_FISICOS_TABLES = (
    "public.dados_fisicos",
)

logger = logging.getLogger("sync_pg_to_bq")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_bq() -> str:
    for name in ("bq.cmd", "bq"):
        found = shutil.which(name)
        if found:
            return found
    fallback = Path.home() / r"AppData\Local\Google\Cloud SDK\google-cloud-sdk\bin\bq.cmd"
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("CLI 'bq' (Google Cloud SDK) nao encontrada no PATH.")


def _run_bq(bq_bin: str, args: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    cmd = [bq_bin, f"--project_id={PROJECT_ID}"] + args
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_NO_WINDOW,
    )


def _map_pg_to_bq(data_type: str, udt_name: str, is_nullable: str) -> tuple[str, str]:
    dt_l = data_type.lower()
    udt_l = udt_name.lower()
    if dt_l == "array":
        if udt_l in ("_int2", "_int4", "_int8"):
            return "INT64", "REPEATED"
        if udt_l in ("_float4", "_float8"):
            return "FLOAT64", "REPEATED"
        if udt_l == "_bool":
            return "BOOL", "REPEATED"
        return "STRING", "REPEATED"

    mode = "NULLABLE" if is_nullable.upper() == "YES" else "REQUIRED"
    if dt_l in ("integer", "bigint", "smallint"):
        return "INT64", mode
    if dt_l == "boolean":
        return "BOOL", mode
    if dt_l == "date":
        return "DATE", mode
    if dt_l == "timestamp with time zone":
        return "TIMESTAMP", mode
    if dt_l == "timestamp without time zone":
        return "DATETIME", mode
    if dt_l in ("numeric", "decimal"):
        return "NUMERIC", mode
    if dt_l in ("double precision", "real"):
        return "FLOAT64", mode
    if dt_l in ("json", "jsonb"):
        return "JSON", mode
    return "STRING", mode


def _serialize_val(val, bq_type: str, mode: str):
    if val is None:
        return [] if mode == "REPEATED" else None
    if mode == "REPEATED":
        return [int(x) if bq_type == "INT64" else x for x in val]
    if isinstance(val, decimal.Decimal):
        return format(val, "f")
    if isinstance(val, dt.datetime):
        if val.tzinfo is None:
            return val.isoformat(sep=" ")
        return val.isoformat(sep=" ")
    if isinstance(val, dt.date):
        return val.isoformat()
    if isinstance(val, uuid.UUID):
        return str(val)
    return val


def _get_pg_tables(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_schema || '.' || table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema = ANY(%s)
            ORDER BY table_schema, table_name
            """,
            (list(ALL_SCHEMAS),),
        )
        return [r[0] for r in cur.fetchall()]


def _export_table(dsn: str, full_table: str, tmp_dir: Path) -> tuple[str, int, Path, Path | None]:
    schema, table = full_table.split(".", 1)
    conn = psycopg2.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT column_name, data_type, udt_name, is_nullable
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position
                """,
                (schema, table),
            )
            col_rows = cur.fetchall()
            if not col_rows:
                raise ValueError(f"Tabela {full_table} nao encontrada no PostgreSQL.")

        bq_schema = []
        col_meta = []
        for cname, dtype, udt, nullable in col_rows:
            bq_type, mode = _map_pg_to_bq(dtype, udt, nullable)
            bq_schema.append({"name": cname, "type": bq_type, "mode": mode})
            col_meta.append((cname, bq_type, mode))

        schema_path = tmp_dir / f"{full_table}.schema.json"
        data_path = tmp_dir / f"{full_table}.jsonl.gz"

        # Stream rows with server-side cursor to keep memory usage low
        cols_sql = ", ".join(f'"{c[0]}"' for c in col_meta)
        row_count = 0
        high_scale_cols = set()

        with conn.cursor(name=f"exp_{schema}_{table}") as scur:
            scur.itersize = 10000
            scur.execute(f'SELECT {cols_sql} FROM "{schema}"."{table}"')
            with gzip.open(data_path, "wt", encoding="utf-8", compresslevel=5) as gz:
                for row in scur:
                    obj = {}
                    for (cname, bq_type, mode), val in zip(col_meta, row):
                        sval = _serialize_val(val, bq_type, mode)
                        if bq_type == "NUMERIC" and isinstance(sval, str) and "." in sval:
                            int_p, frac_p = sval.lstrip("-").split(".", 1)
                            if len(frac_p) > 9 or len(int_p) > 29:
                                high_scale_cols.add(cname)
                        obj[cname] = sval
                    gz.write(json.dumps(obj, ensure_ascii=False) + "\n")
                    row_count += 1

        if high_scale_cols:
            for field in bq_schema:
                if field["name"] in high_scale_cols:
                    field["type"] = "BIGNUMERIC"

        schema_path.write_text(json.dumps(bq_schema, indent=2), encoding="utf-8")
        if row_count == 0:
            data_path.unlink(missing_ok=True)
            return full_table, 0, schema_path, None
        return full_table, row_count, schema_path, data_path
    finally:
        conn.close()


def _sync_one_table(dsn: str, bq_bin: str, full_table: str, tmp_dir: Path) -> tuple[str, int, int]:
    schema, table = full_table.split(".", 1)
    fq = f"{PROJECT_ID}:{schema}.{table}"

    _, pg_rows, schema_path, data_path = _export_table(dsn, full_table, tmp_dir)

    if data_path is None or pg_rows == 0:
        _run_bq(bq_bin, ["rm", "-f", "-t", fq])
        res = _run_bq(bq_bin, ["mk", "--table", f"--location={LOCATION}", fq, str(schema_path)])
        if res.returncode != 0:
            raise RuntimeError(f"Falha ao criar tabela vazia {fq}: {res.stdout} {res.stderr}")
    else:
        res = _run_bq(
            bq_bin,
            [
                "load",
                f"--location={LOCATION}",
                "--source_format=NEWLINE_DELIMITED_JSON",
                "--replace",
                fq,
                str(data_path),
                str(schema_path),
            ],
            timeout=900,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Falha no bq load de {fq}: {res.stdout} {res.stderr}")

    # Verifica contagem final no BigQuery
    chk = _run_bq(bq_bin, ["show", "--format=json", fq])
    if chk.returncode != 0:
        raise RuntimeError(f"Falha ao validar {fq}: {chk.stdout} {chk.stderr}")
    bq_rows = int(json.loads(chk.stdout).get("numRows", 0))
    if bq_rows != pg_rows:
        raise RuntimeError(f"Divergencia em {fq}: postgres={pg_rows}, bigquery={bq_rows}")
    return full_table, pg_rows, bq_rows


def sync_tables(tables: list[str] | tuple[str, ...] | None = None, max_workers: int = 6) -> dict[str, int]:
    """Sincroniza as tabelas informadas (ou todas) do PostgreSQL local para o BigQuery."""
    dsn = os.environ.get("SUPABASE_DB_URL")
    if not dsn:
        raise RuntimeError("SUPABASE_DB_URL nao definida no .env.")

    bq_bin = find_bq()

    # Checa acesso rapido ao projeto BigQuery
    chk = _run_bq(bq_bin, ["ls", f"--project_id={PROJECT_ID}"])
    if chk.returncode != 0:
        raise RuntimeError(
            f"Sem acesso ao BigQuery ({PROJECT_ID}). Rode 'gcloud auth login' se o token expirou.\n"
            f"{chk.stdout.strip()} {chk.stderr.strip()}"
        )

    if not tables:
        conn = psycopg2.connect(dsn)
        try:
            tables = _get_pg_tables(conn)
        finally:
            conn.close()

    logger.info("Sincronizando %d tabela(s) do PostgreSQL -> BigQuery (%s)...", len(tables), PROJECT_ID)
    tmp_dir = Path(tempfile.mkdtemp(prefix="pg_to_bq_"))
    results: dict[str, int] = {}
    errors: list[tuple[str, str]] = []

    try:
        with ThreadPoolExecutor(max_workers=min(max_workers, max(1, len(tables)))) as ex:
            futs = {ex.submit(_sync_one_table, dsn, bq_bin, tbl, tmp_dir): tbl for tbl in tables}
            for fut in as_completed(futs):
                tbl = futs[fut]
                try:
                    name, pg_rows, bq_rows = fut.result()
                    results[name] = bq_rows
                    logger.info("  [OK] %-40s | %8d linhas", name, bq_rows)
                except Exception as exc:
                    errors.append((tbl, str(exc)))
                    logger.error("  [ERRO] %-38s | %s", tbl, exc)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if errors:
        msg = "; ".join(f"{t}: {e}" for t, e in errors)
        raise RuntimeError(f"{len(errors)} tabela(s) falharam na sincronizacao com BigQuery: {msg}")

    logger.info(
        "Sincronizacao BigQuery concluida com sucesso: %d tabela(s), %d registros totais.",
        len(results),
        sum(results.values()),
    )
    return results


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description="Sincroniza PostgreSQL local para o BigQuery.")
    parser.add_argument("--fotmob", action="store_true", help="Sincroniza apenas as 14 tabelas do FotMob.")
    parser.add_argument("--fisicos", action="store_true", help="Sincroniza apenas a tabela public.dados_fisicos.")
    parser.add_argument("tables", nargs="*", help="Lista opcional de tabelas (ex: public.jogos public.clubes).")
    args = parser.parse_args()

    if args.tables:
        target = args.tables
    elif args.fotmob:
        target = list(FOTMOB_TABLES)
    elif args.fisicos:
        target = list(DADOS_FISICOS_TABLES)
    else:
        target = None

    sync_tables(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
