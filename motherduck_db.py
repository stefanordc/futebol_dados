"""Camada de acesso ao MotherDuck / DuckDB para o ScoutMatch.

Drop-in replacement de `bigquery_db.py`, mantendo a mesma interface pública e os
mesmos schemas das 10 tabelas no banco `futebol` (na nuvem MotherDuck `md:futebol`
ou localmente se `DUCKDB_PATH` estiver definido no `.env`).

Vantagens sobre o BigQuery Sandbox:
  - 10 GB de armazenamento físico compactado grátis (sem cartão e sem expiração de 60 dias)
  - Suporte nativo a INSERT / UPDATE / DELETE reais (sem WRITE_TRUNCATE de tabelas inteiras)
  - Ingestão em lote via PyArrow -> DuckDB/MotherDuck em poucos segundos
  - Consultas analíticas ultra-rápidas compatíveis com o Web App (`run_parallel` via `cursor()`)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

import duckdb
try:
    import pyarrow as pa
except ImportError:
    pa = None  # type: ignore[assignment]

from bigquery_db import (
    CONTINENTES_SEED,
    MAPA_CONTINENTES_POR_ID,
    ORDEM_TABELAS,
    PAISES_SEED,
    SCHEMAS_TABELAS,
    TABELAS_DADOS,
    agora_brasilia_str,
    resolver_pais_referencia,
    sanitizar_linhas_para_schema,
)

logger = logging.getLogger("motherduck_db")

DIR = Path(__file__).resolve().parent
DEFAULT_MD_DB = "futebol"


def _carregar_env_local(caminho_env: Path | None = None) -> None:
    """Carrega variáveis de .env sem sobrescrever variáveis já definidas no ambiente."""
    env_path = caminho_env or (DIR / ".env")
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
    except OSError:
        pass


_carregar_env_local()


def _bq_type_to_duckdb(bq_type: str) -> str:
    t = bq_type.upper()
    if t in ("INTEGER", "INT64"):
        return "BIGINT"
    if t in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
        return "DOUBLE"
    if t in ("BOOLEAN", "BOOL"):
        return "BOOLEAN"
    if t == "DATE":
        return "DATE"
    if t in ("DATETIME", "TIMESTAMP"):
        return "TIMESTAMP"
    return "VARCHAR"


def _bq_type_to_arrow(bq_type: str) -> pa.DataType:
    t = bq_type.upper()
    if t in ("INTEGER", "INT64"):
        return pa.int64()
    if t in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
        return pa.float64()
    if t in ("BOOLEAN", "BOOL"):
        return pa.bool_()
    if t == "DATE":
        return pa.date32()
    if t in ("DATETIME", "TIMESTAMP"):
        return pa.timestamp("us")
    return pa.string()


def _parse_date(v: Any) -> dt.date | None:
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v).strip()[:10])
    except ValueError:
        return None


def _parse_datetime(v: Any) -> dt.datetime | None:
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    s = str(v).strip()
    if s.endswith("Z"):
        s = s[:-1]
    try:
        return dt.datetime.fromisoformat(s).replace(tzinfo=None)
    except ValueError:
        try:
            return dt.datetime.fromtimestamp(float(s), tz=dt.timezone.utc).replace(tzinfo=None)
        except ValueError:
            return None


def _normalizar_valor_saida(v: Any) -> Any:
    """Normaliza tipos retornados pelo DuckDB para tipos Python/JSON equivalentes ao BigQueryClient."""
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, list):
        return [_normalizar_valor_saida(x) for x in v]
    if isinstance(v, dict):
        return {k: _normalizar_valor_saida(val) for k, val in v.items()}
    return v


def _linhas_para_arrow_table(
    linhas: list[dict[str, Any]],
    campos: list[dict[str, str]],
) -> pa.Table:
    """Converte lista de dicionários sanitizados em uma PyArrow Table tipada."""
    arrays = []
    pa_fields = []
    for campo in campos:
        nome = campo["name"]
        bq_type = campo["type"].upper()
        arrow_type = _bq_type_to_arrow(bq_type)
        pa_fields.append(pa.field(nome, arrow_type))

        if bq_type in ("INTEGER", "INT64"):
            vals = [int(r[nome]) if r.get(nome) is not None else None for r in linhas]
        elif bq_type in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
            vals = [float(r[nome]) if r.get(nome) is not None else None for r in linhas]
        elif bq_type in ("BOOLEAN", "BOOL"):
            vals = [bool(r[nome]) if r.get(nome) is not None else None for r in linhas]
        elif bq_type == "DATE":
            vals = [_parse_date(r.get(nome)) for r in linhas]
        elif bq_type in ("DATETIME", "TIMESTAMP"):
            vals = [_parse_datetime(r.get(nome)) for r in linhas]
        else:
            vals = [str(r[nome]) if r.get(nome) is not None else None for r in linhas]

        arrays.append(pa.array(vals, type=arrow_type))

    return pa.Table.from_arrays(arrays, schema=pa.schema(pa_fields))


class MotherDuckClient:
    """Cliente MotherDuck/DuckDB compatível com a interface de `BigQueryClient`."""

    def __init__(
        self,
        project_id: str | None = None,
        dataset_id: str | None = None,
        token: str | None = None,
        local_path: str | None = None,
    ):
        _carregar_env_local()
        self.local_path = (local_path or os.environ.get("DUCKDB_PATH") or "").strip() or None
        self.dataset_id = dataset_id or os.environ.get("MOTHERDUCK_DB") or DEFAULT_MD_DB
        self.project_id = project_id or ("duckdb-local" if self.local_path else "motherduck")
        self.token = token or os.environ.get("MOTHERDUCK_TOKEN") or ""
        self._conn_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._con: duckdb.DuckDBPyConnection | None = None
        self._colunas_cache: dict[str, set[str]] = {}

    def _get_root_conn(self) -> duckdb.DuckDBPyConnection:
        with self._conn_lock:
            if self._con is not None:
                return self._con
            if self.local_path:
                Path(self.local_path).parent.mkdir(parents=True, exist_ok=True)
                con = duckdb.connect(self.local_path)
            else:
                if self.token and not os.environ.get("MOTHERDUCK_TOKEN"):
                    os.environ["MOTHERDUCK_TOKEN"] = self.token
                if not os.environ.get("MOTHERDUCK_TOKEN"):
                    raise RuntimeError(
                        "MOTHERDUCK_TOKEN não encontrado no ambiente nem no .env."
                    )
                if os.environ.get("VERCEL"):
                    os.environ["HOME"] = "/tmp"
                    Path("/tmp/.duckdb_ext").mkdir(parents=True, exist_ok=True)
                    Path("/tmp/.duckdb_tmp").mkdir(parents=True, exist_ok=True)
                    con = duckdb.connect(
                        "md:",
                        config={
                            "home_directory": "/tmp",
                            "extension_directory": "/tmp/.duckdb_ext",
                            "temp_directory": "/tmp/.duckdb_tmp",
                        },
                    )
                else:
                    con = duckdb.connect("md:")
                con.execute(f'CREATE DATABASE IF NOT EXISTS "{self.dataset_id}"')
                con.execute(f'USE "{self.dataset_id}"')
            try:
                con.execute("SET TimeZone = 'America/Sao_Paulo'")
            except Exception:
                pass
            self._con = con
            return con

    def _cursor(self) -> duckdb.DuckDBPyConnection:
        """Retorna um cursor isolado e thread-safe ligado à conexão raiz."""
        root = self._get_root_conn()
        cur = root.cursor()
        if not self.local_path:
            cur.execute(f'USE "{self.dataset_id}"')
        return cur

    def close(self) -> None:
        with self._conn_lock:
            if self._con is not None:
                try:
                    self._con.close()
                except Exception:
                    pass
                self._con = None

    def tbl_ref(self, table_id: str) -> str:
        """Referência SQL totalmente qualificada de uma tabela."""
        if self.local_path:
            return f'main."{table_id}"'
        return f'"{self.dataset_id}".main."{table_id}"'

    # -------------------------------------------------------------------------
    # Queries e Metadados
    # -------------------------------------------------------------------------

    def consultar(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        cur = self._cursor()
        try:
            if params is not None:
                res = cur.execute(sql, params)
            else:
                res = cur.execute(sql)
            cols = [desc[0] for desc in (res.description or [])]
            if not cols:
                return []
            rows = res.fetchall()
            return [
                {col: _normalizar_valor_saida(val) for col, val in zip(cols, row)}
                for row in rows
            ]
        finally:
            cur.close()

    def executar(self, sql: str, params: list[Any] | None = None) -> None:
        with self._write_lock:
            cur = self._cursor()
            try:
                if params is not None:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)
            finally:
                cur.close()

    def tabela_existe(self, table_id: str) -> bool:
        sql = (
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_name = ? "
        )
        params: list[Any] = [table_id]
        if not self.local_path:
            sql += "AND table_catalog = ? "
            params.append(self.dataset_id)
        return bool(self.consultar(sql, params))

    def colunas_tabela(self, table_id: str, usar_cache: bool = True) -> set[str]:
        if usar_cache and table_id in self._colunas_cache:
            return self._colunas_cache[table_id]
        sql = (
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
        )
        params: list[Any] = [table_id]
        if not self.local_path:
            sql += "AND table_catalog = ? "
            params.append(self.dataset_id)
        rows = self.consultar(sql, params)
        cols = {str(r["column_name"]) for r in rows}
        self._colunas_cache[table_id] = cols
        return cols

    def contar_linhas(self, table_id: str) -> int:
        if not self.tabela_existe(table_id):
            return 0
        rows = self.consultar(f"SELECT COUNT(*) AS n FROM {self.tbl_ref(table_id)}")
        return int(rows[0]["n"]) if rows else 0

    def criar_tabela(
        self,
        table_id: str,
        schema_fields: list[dict[str, str]],
        recriar: bool = False,
    ) -> None:
        if not recriar and self.tabela_existe(table_id):
            return
        cols_ddl = ", ".join(
            f'"{f["name"]}" {_bq_type_to_duckdb(f["type"])}'
            for f in schema_fields
        )
        prefixo = "CREATE OR REPLACE TABLE" if recriar else "CREATE TABLE IF NOT EXISTS"
        self.executar(f"{prefixo} {self.tbl_ref(table_id)} ({cols_ddl})")
        self._colunas_cache[table_id] = {f["name"] for f in schema_fields}

    def _garantir_colunas_extras(self, table_id: str, campos: list[dict[str, str]]) -> None:
        existentes = self.colunas_tabela(table_id, usar_cache=True)
        faltantes = [c for c in campos if c["name"] not in existentes]
        if not faltantes:
            return
        # Recarrega do catalogo antes de alterar
        existentes = self.colunas_tabela(table_id, usar_cache=False)
        for c in campos:
            if c["name"] not in existentes:
                dtype = _bq_type_to_duckdb(c["type"])
                self.executar(
                    f'ALTER TABLE {self.tbl_ref(table_id)} ADD COLUMN IF NOT EXISTS "{c["name"]}" {dtype}'
                )
                existentes.add(c["name"])
        self._colunas_cache[table_id] = existentes

    def carregar_linhas(
        self,
        table_id: str,
        linhas: list[dict[str, Any]],
        *,
        write_disposition: str = "WRITE_APPEND",
        schema_fields: list[dict[str, str]] | None = None,
        permitir_novas_colunas: bool = False,
    ) -> int:
        """Insere (ou substitui) um lote de registros via PyArrow Table -> DuckDB/MotherDuck."""
        schema_base = schema_fields or SCHEMAS_TABELAS[table_id]

        if not linhas:
            if write_disposition == "WRITE_TRUNCATE":
                self.criar_tabela(table_id, schema_base, recriar=True)
            return 0

        sanitizadas, campos_finais = sanitizar_linhas_para_schema(
            linhas, schema_base, incluir_extras=permitir_novas_colunas
        )

        if write_disposition == "WRITE_TRUNCATE":
            self.criar_tabela(table_id, campos_finais, recriar=True)
        else:
            if not self.tabela_existe(table_id):
                self.criar_tabela(table_id, campos_finais, recriar=False)
            elif permitir_novas_colunas:
                self._garantir_colunas_extras(table_id, campos_finais)

        arrow_tbl = _linhas_para_arrow_table(sanitizadas, campos_finais)
        cols_sql = ", ".join(f'"{c["name"]}"' for c in campos_finais)
        tmp_name = f"_tmp_load_{table_id}"

        with self._write_lock:
            cur = self._cursor()
            try:
                cur.register(tmp_name, arrow_tbl)
                cur.execute(
                    f"INSERT INTO {self.tbl_ref(table_id)} ({cols_sql}) "
                    f"SELECT {cols_sql} FROM {tmp_name}"
                )
                cur.unregister(tmp_name)
            finally:
                cur.close()

        return len(sanitizadas)

    # Alias de compatibilidade com BigQueryClient
    carregar_ndjson = carregar_linhas

    # -------------------------------------------------------------------------
    # Inicialização, Seed de Referência e Reset
    # -------------------------------------------------------------------------

    def popular_referencias(self, forcar: bool = False) -> tuple[int, int]:
        ts = agora_brasilia_str()
        n_cont = self.contar_linhas("continentes")
        n_pais = self.contar_linhas("paises")

        if forcar or n_cont == 0:
            linhas_cont = [
                {"id": cid, "nome": nome, "cadastrado_em": ts}
                for cid, nome in CONTINENTES_SEED
            ]
            n_cont = self.carregar_linhas(
                "continentes", linhas_cont, write_disposition="WRITE_TRUNCATE"
            )
            logger.info("Tabela %s.continentes populada com %d registros.", self.dataset_id, n_cont)

        if forcar or n_pais == 0:
            linhas_pais = [
                {
                    "id": pid,
                    "continente_id": cid,
                    "continente": MAPA_CONTINENTES_POR_ID[cid],
                    "nome": nome,
                    "cadastrado_em": ts,
                }
                for pid, cid, nome in PAISES_SEED
            ]
            n_pais = self.carregar_linhas(
                "paises", linhas_pais, write_disposition="WRITE_TRUNCATE"
            )
            logger.info("Tabela %s.paises populada com %d registros.", self.dataset_id, n_pais)

        return n_cont, n_pais

    def garantir_estrutura(self) -> None:
        for tabela in ORDEM_TABELAS:
            self.criar_tabela(tabela, SCHEMAS_TABELAS[tabela], recriar=False)
        self.popular_referencias(forcar=False)

    def limpar_tabelas_dados(self) -> None:
        for tabela in TABELAS_DADOS:
            self.criar_tabela(tabela, SCHEMAS_TABELAS[tabela], recriar=True)
        self.popular_referencias(forcar=False)
        logger.info("Tabelas de dados recriadas vazias em %s.%s.", self.project_id, self.dataset_id)

    def resumo_tabelas(self) -> dict[str, int]:
        return {tabela: self.contar_linhas(tabela) for tabela in ORDEM_TABELAS}

    # -------------------------------------------------------------------------
    # Leitura do Estado Atual para Coleta Incremental sem Duplicatas
    # -------------------------------------------------------------------------

    def carregar_estado_existente(self) -> dict[str, Any]:
        """Lê IDs de jogos e cadastros existentes de campeonatos/clubes/jogadores."""
        self.garantir_estrutura()

        jogos_rows = self.consultar(f"SELECT DISTINCT id_jogo FROM {self.tbl_ref('jogos')}")
        ids_jogos = {int(r["id_jogo"]) for r in jogos_rows if r.get("id_jogo") is not None}

        ids_jogos_por_fato: dict[str, set[int]] = {}
        for tab_fato in ("tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes"):
            rows_f = self.consultar(f"SELECT DISTINCT id_jogo FROM {self.tbl_ref(tab_fato)}")
            ids_jogos_por_fato[tab_fato] = {
                int(r["id_jogo"]) for r in rows_f if r.get("id_jogo") is not None
            }

        camp_rows = self.consultar(
            f"SELECT id_campeonato, campeonato, pais_id, pais, divisao, continente, link_base, "
            f"CAST(cadastrado_em AS VARCHAR) AS cadastrado_em "
            f"FROM {self.tbl_ref('campeonatos')}"
        )
        campeonatos_por_id = {
            int(r["id_campeonato"]): r for r in camp_rows if r.get("id_campeonato") is not None
        }

        clubes_rows = self.consultar(
            f"SELECT id_clube, clube, pais, url_escudo, CAST(cadastrado_em AS VARCHAR) AS cadastrado_em "
            f"FROM {self.tbl_ref('clubes')}"
        )
        clubes_por_id = {
            int(r["id_clube"]): r for r in clubes_rows if r.get("id_clube") is not None
        }

        jogadores_rows = self.consultar(
            f"SELECT id_jogador, nome_jogador, nacionalidade, "
            f"CAST(data_nascimento AS VARCHAR) AS data_nascimento, url_foto, "
            f"CAST(cadastrado_em AS VARCHAR) AS cadastrado_em "
            f"FROM {self.tbl_ref('jogadores')}"
        )
        jogadores_por_id = {
            int(r["id_jogador"]): r for r in jogadores_rows if r.get("id_jogador") is not None
        }

        logger.info(
            "Estado MotherDuck (%s.%s): %d jogo(s) | %d campeonato(s) | %d clube(s) | %d jogador(es).",
            self.project_id,
            self.dataset_id,
            len(ids_jogos),
            len(campeonatos_por_id),
            len(clubes_por_id),
            len(jogadores_por_id),
        )
        return {
            "ids_jogos": ids_jogos,
            "ids_jogos_por_fato": ids_jogos_por_fato,
            "campeonatos": campeonatos_por_id,
            "clubes": clubes_por_id,
            "jogadores": jogadores_por_id,
        }

    def sincronizar_campeonatos(
        self,
        tarefas: list[dict[str, Any]],
        campeonatos_por_id: dict[int, dict[str, Any]],
    ) -> int:
        ts = agora_brasilia_str()
        novos: list[dict[str, Any]] = []
        atualizados: list[dict[str, Any]] = []
        vistos: set[int] = set()

        for t in tarefas:
            cid = int(t["id_campeonato"])
            if cid in vistos:
                continue
            vistos.add(cid)
            pais = (t.get("pais") or "").strip() or None
            divisao = int(t.get("divisao") or 1)
            pais_id, continente = resolver_pais_referencia(pais)
            registro = {
                "id_campeonato": cid,
                "campeonato": (t.get("campeonato") or "").strip(),
                "pais_id": pais_id,
                "pais": pais,
                "divisao": divisao,
                "continente": continente,
                "link_base": (t.get("link_base") or "").strip() or None,
                "cadastrado_em": ts,
            }
            if cid not in campeonatos_por_id:
                campeonatos_por_id[cid] = registro
                novos.append(registro)
            else:
                atual = campeonatos_por_id[cid]
                campos_cmp = ("campeonato", "pais_id", "pais", "divisao", "continente", "link_base")
                if any(atual.get(c) != registro.get(c) for c in campos_cmp):
                    registro["cadastrado_em"] = atual.get("cadastrado_em") or ts
                    campeonatos_por_id[cid] = registro
                    atualizados.append(registro)

        if atualizados:
            with self._write_lock:
                cur = self._cursor()
                try:
                    for r in atualizados:
                        cur.execute(
                            f"UPDATE {self.tbl_ref('campeonatos')} "
                            f"SET campeonato = ?, pais_id = ?, pais = ?, divisao = ?, continente = ?, link_base = ? "
                            f"WHERE id_campeonato = ?",
                            [
                                r["campeonato"],
                                r["pais_id"],
                                r["pais"],
                                r["divisao"],
                                r["continente"],
                                r["link_base"],
                                r["id_campeonato"],
                            ],
                        )
                finally:
                    cur.close()
            logger.info("Tabela campeonatos: %d registro(s) atualizado(s) no MotherDuck.", len(atualizados))

        if novos:
            self.carregar_linhas("campeonatos", novos, write_disposition="WRITE_APPEND")
            logger.info("Tabela campeonatos: +%d novo(s) campeonato(s) no MotherDuck.", len(novos))

        return len(novos)

    def renomear_jogador(self, id_jogador: int, novo_nome: str) -> dict[str, Any] | None:
        nome_limpo = str(novo_nome or "").strip()
        if not nome_limpo:
            raise ValueError("Informe um nome válido para o atleta.")

        rows = self.consultar(
            f"SELECT id_jogador, nome_jogador, nacionalidade, "
            f"CAST(data_nascimento AS VARCHAR) AS data_nascimento, url_foto, "
            f"CAST(cadastrado_em AS VARCHAR) AS cadastrado_em "
            f"FROM {self.tbl_ref('jogadores')} WHERE id_jogador = ? LIMIT 1",
            [int(id_jogador)],
        )
        if not rows:
            return None

        self.executar(
            f"UPDATE {self.tbl_ref('jogadores')} SET nome_jogador = ? WHERE id_jogador = ?",
            [nome_limpo, int(id_jogador)],
        )
        encontrado = dict(rows[0])
        encontrado["nome_jogador"] = nome_limpo
        logger.info("Jogador %d renomeado para '%s' no MotherDuck.", id_jogador, nome_limpo)
        return encontrado

    def renomear_clube(
        self,
        id_clube: int,
        novo_nome: str,
        caminho_clubes_json: Path | None = None,
    ) -> dict[str, Any] | None:
        nome_limpo = str(novo_nome or "").strip()
        if not nome_limpo:
            raise ValueError("Informe um nome válido para o clube.")

        rows = self.consultar(
            f"SELECT id_clube, clube, pais, url_escudo, "
            f"CAST(cadastrado_em AS VARCHAR) AS cadastrado_em "
            f"FROM {self.tbl_ref('clubes')} WHERE id_clube = ? LIMIT 1",
            [int(id_clube)],
        )
        if not rows:
            return None

        self.executar(
            f"UPDATE {self.tbl_ref('clubes')} SET clube = ? WHERE id_clube = ?",
            [nome_limpo, int(id_clube)],
        )
        encontrado = dict(rows[0])
        encontrado["clube"] = nome_limpo

        cj_path = caminho_clubes_json or (DIR / "clubes.json")
        if cj_path.is_file():
            try:
                dados = json.loads(cj_path.read_text(encoding="utf-8-sig"))
                if isinstance(dados, dict):
                    dados[str(int(id_clube))] = nome_limpo
                    tmp = cj_path.with_suffix(".tmp.json")
                    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=4), encoding="utf-8")
                    tmp.replace(cj_path)
            except Exception as exc:
                logger.warning("Não foi possível sincronizar clubes.json: %s", exc)

        logger.info("Clube %d renomeado para '%s' no MotherDuck.", id_clube, nome_limpo)
        return encontrado

    def auditar_duplicatas(self) -> dict[str, int]:
        chaves_sql = {
            "campeonatos": "CAST(id_campeonato AS VARCHAR)",
            "clubes": "CAST(id_clube AS VARCHAR)",
            "jogadores": "CAST(id_jogador AS VARCHAR)",
            "jogos": "CAST(id_jogo AS VARCHAR)",
            "tecnicos": "CONCAT(CAST(id_jogo AS VARCHAR), '|', CAST(COALESCE(id_clube, -1) AS VARCHAR), '|', CAST(COALESCE(id_tecnico, -1) AS VARCHAR))",
            "estatisticas_coletivas": "CONCAT(CAST(id_jogo AS VARCHAR), '|', CAST(COALESCE(id_clube, -1) AS VARCHAR), '|', COALESCE(periodo, ''))",
            "estatisticas_jogadores": "CONCAT(CAST(id_jogo AS VARCHAR), '|', CAST(COALESCE(id_jogador, -1) AS VARCHAR))",
            "finalizacoes": "CONCAT(CAST(id_jogo AS VARCHAR), '|', CAST(COALESCE(id_finalizacao, -1) AS VARCHAR))",
        }
        partes = [
            f"SELECT '{tab}' AS tabela, COUNT(*) - COUNT(DISTINCT {expr}) AS duplicatas FROM {self.tbl_ref(tab)}"
            for tab, expr in chaves_sql.items()
        ]
        rows = self.consultar("\nUNION ALL\n".join(partes))
        return {r["tabela"]: int(r["duplicatas"] or 0) for r in rows}

    def persistir_lote_coletado(
        self,
        estado: dict[str, Any],
        novos_registros: list[dict[str, Any]],
        *,
        validar_remoto: bool = True,
    ) -> tuple[int, int, int]:
        """Grava incrementalmente no MotherDuck sem duplicidade (trava dupla + UPDATE real em dimensões)."""
        ids_jogos: set[int] = estado["ids_jogos"]
        ids_por_fato: dict[str, set[int]] = estado.setdefault(
            "ids_jogos_por_fato",
            {t: set() for t in ("tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes")},
        )
        if validar_remoto and novos_registros:
            candidatos = sorted({int(r["id_jogo"]) for r in novos_registros if r.get("id_jogo") is not None})
            if candidatos:
                lista_ids = ",".join(str(x) for x in candidatos)
                unioes = [
                    f"SELECT '{tab}' AS tab, id_jogo FROM {self.tbl_ref(tab)} WHERE id_jogo IN ({lista_ids})"
                    for tab in ("jogos", "tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes")
                ]
                ja_remoto = self.consultar("\nUNION\n".join(unioes))
                for r in ja_remoto:
                    if r.get("id_jogo") is None:
                        continue
                    jid_r = int(r["id_jogo"])
                    tab_r = r.get("tab")
                    if tab_r == "jogos":
                        ids_jogos.add(jid_r)
                    elif tab_r in ids_por_fato:
                        ids_por_fato[tab_r].add(jid_r)

        clubes_por_id: dict[int, dict[str, Any]] = estado["clubes"]
        jogadores_por_id: dict[int, dict[str, Any]] = estado["jogadores"]

        jogos_novos: list[dict[str, Any]] = []
        tecnicos_novos: list[dict[str, Any]] = []
        coletivas_novas: list[dict[str, Any]] = []
        jogadores_stats_novos: list[dict[str, Any]] = []
        finalizacoes_novas: list[dict[str, Any]] = []

        clubes_novos: list[dict[str, Any]] = []
        clubes_alterados: dict[int, dict[str, Any]] = {}
        jogadores_novos: list[dict[str, Any]] = []
        jogadores_alterados: dict[int, dict[str, Any]] = {}

        chaves_tec: set[tuple] = set()
        chaves_col: set[tuple] = set()
        chaves_ind: set[tuple] = set()
        chaves_fin: set[tuple] = set()
        ids_neste_lote: set[int] = set()

        for reg in novos_registros:
            id_jogo = reg.get("id_jogo")
            if id_jogo is None:
                continue
            id_jogo = int(id_jogo)
            if id_jogo in ids_jogos or id_jogo in ids_neste_lote:
                continue
            ids_neste_lote.add(id_jogo)

            jogos_novos.append(reg["partida"])

            if id_jogo not in ids_por_fato["tecnicos"]:
                for item in reg.get("tecnicos") or []:
                    k = (id_jogo, item.get("id_clube"), item.get("id_tecnico"))
                    if k not in chaves_tec:
                        chaves_tec.add(k)
                        tecnicos_novos.append(item)

            if id_jogo not in ids_por_fato["estatisticas_coletivas"]:
                for item in reg.get("coletivas") or []:
                    k = (id_jogo, item.get("id_clube"), str(item.get("periodo") or ""))
                    if k not in chaves_col:
                        chaves_col.add(k)
                        coletivas_novas.append(item)

            if id_jogo not in ids_por_fato["estatisticas_jogadores"]:
                for item in reg.get("estatisticas_jogadores") or []:
                    k = (id_jogo, item.get("id_jogador"))
                    if k not in chaves_ind:
                        chaves_ind.add(k)
                        jogadores_stats_novos.append(item)

            if id_jogo not in ids_por_fato["finalizacoes"]:
                for item in reg.get("finalizacoes") or []:
                    k = (id_jogo, item.get("id_finalizacao"))
                    if k not in chaves_fin:
                        chaves_fin.add(k)
                        finalizacoes_novas.append(item)

            for cl in reg.get("dim_clubes") or []:
                cid = cl.get("id_clube")
                if cid is None:
                    continue
                cid = int(cid)
                if cid not in clubes_por_id:
                    clubes_por_id[cid] = dict(cl)
                    clubes_novos.append(clubes_por_id[cid])
                else:
                    atual = clubes_por_id[cid]
                    alterou = False
                    if not atual.get("pais") and cl.get("pais"):
                        atual["pais"] = cl["pais"]
                        alterou = True
                    if not atual.get("url_escudo") and cl.get("url_escudo"):
                        atual["url_escudo"] = cl["url_escudo"]
                        alterou = True
                    if alterou:
                        clubes_alterados[cid] = atual

            for jg in reg.get("dim_jogadores") or []:
                jid = jg.get("id_jogador")
                if jid is None:
                    continue
                jid = int(jid)
                if jid not in jogadores_por_id:
                    jogadores_por_id[jid] = dict(jg)
                    jogadores_novos.append(jogadores_por_id[jid])
                else:
                    atual = jogadores_por_id[jid]
                    alterou = False
                    if not atual.get("nacionalidade") and jg.get("nacionalidade"):
                        atual["nacionalidade"] = jg["nacionalidade"]
                        alterou = True
                    if not atual.get("data_nascimento") and jg.get("data_nascimento"):
                        atual["data_nascimento"] = jg["data_nascimento"]
                        alterou = True
                    if not atual.get("url_foto") and jg.get("url_foto"):
                        atual["url_foto"] = jg["url_foto"]
                        alterou = True
                    if alterou:
                        jogadores_alterados[jid] = atual

        if not jogos_novos:
            return 0, 0, 0

        def _nome_clube_oficial(cid, fallback):
            if cid is not None and int(cid) in clubes_por_id and clubes_por_id[int(cid)].get("clube"):
                return clubes_por_id[int(cid)]["clube"]
            return fallback

        def _nome_jogador_oficial(jid, fallback):
            if jid is not None and int(jid) in jogadores_por_id and jogadores_por_id[int(jid)].get("nome_jogador"):
                return jogadores_por_id[int(jid)]["nome_jogador"]
            return fallback

        for row in jogos_novos:
            row["mandante"] = _nome_clube_oficial(row.get("id_mandante"), row.get("mandante"))
            row["visitante"] = _nome_clube_oficial(row.get("id_visitante"), row.get("visitante"))
        for row in tecnicos_novos:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
        for row in coletivas_novas:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
        for row in jogadores_stats_novos:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
            row["nome_jogador"] = _nome_jogador_oficial(row.get("id_jogador"), row.get("nome_jogador"))
        for row in finalizacoes_novas:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
            row["nome_jogador"] = _nome_jogador_oficial(row.get("id_jogador"), row.get("nome_jogador"))

        # 1. Dimensões: INSERT de novos + UPDATE pontual apenas nos campos preenchidos
        if clubes_novos:
            self.carregar_linhas("clubes", clubes_novos, write_disposition="WRITE_APPEND")
        if clubes_alterados:
            ids_novos_cl = {int(c["id_clube"]) for c in clubes_novos}
            upd_cl = [v for cid, v in clubes_alterados.items() if cid not in ids_novos_cl]
            if upd_cl:
                tbl_upd = _linhas_para_arrow_table(
                    [{"id_clube": int(r["id_clube"]), "pais": r.get("pais"), "url_escudo": r.get("url_escudo")} for r in upd_cl],
                    [
                        {"name": "id_clube", "type": "INT64"},
                        {"name": "pais", "type": "STRING"},
                        {"name": "url_escudo", "type": "STRING"},
                    ],
                )
                with self._write_lock:
                    cur = self._cursor()
                    try:
                        cur.register("_tmp_upd_clubes", tbl_upd)
                        cur.execute(
                            f"UPDATE {self.tbl_ref('clubes')} AS dst "
                            f"SET pais = COALESCE(dst.pais, src.pais), "
                            f"    url_escudo = COALESCE(dst.url_escudo, src.url_escudo) "
                            f"FROM _tmp_upd_clubes AS src "
                            f"WHERE dst.id_clube = src.id_clube"
                        )
                        cur.unregister("_tmp_upd_clubes")
                    finally:
                        cur.close()

        if jogadores_novos:
            self.carregar_linhas("jogadores", jogadores_novos, write_disposition="WRITE_APPEND")
        if jogadores_alterados:
            ids_novos_jg = {int(j["id_jogador"]) for j in jogadores_novos}
            upd_jg = [v for jid, v in jogadores_alterados.items() if jid not in ids_novos_jg]
            if upd_jg:
                tbl_upd = _linhas_para_arrow_table(
                    [
                        {
                            "id_jogador": int(r["id_jogador"]),
                            "nacionalidade": r.get("nacionalidade"),
                            "data_nascimento": r.get("data_nascimento"),
                            "url_foto": r.get("url_foto"),
                        }
                        for r in upd_jg
                    ],
                    [
                        {"name": "id_jogador", "type": "INT64"},
                        {"name": "nacionalidade", "type": "STRING"},
                        {"name": "data_nascimento", "type": "DATE"},
                        {"name": "url_foto", "type": "STRING"},
                    ],
                )
                with self._write_lock:
                    cur = self._cursor()
                    try:
                        cur.register("_tmp_upd_jogadores", tbl_upd)
                        cur.execute(
                            f"UPDATE {self.tbl_ref('jogadores')} AS dst "
                            f"SET nacionalidade = COALESCE(dst.nacionalidade, src.nacionalidade), "
                            f"    data_nascimento = COALESCE(dst.data_nascimento, src.data_nascimento), "
                            f"    url_foto = COALESCE(dst.url_foto, src.url_foto) "
                            f"FROM _tmp_upd_jogadores AS src "
                            f"WHERE dst.id_jogador = src.id_jogador"
                        )
                        cur.unregister("_tmp_upd_jogadores")
                    finally:
                        cur.close()

        # 2. Tabelas de fatos
        if tecnicos_novos:
            self.carregar_linhas("tecnicos", tecnicos_novos, write_disposition="WRITE_APPEND")
            ids_por_fato["tecnicos"].update(int(r["id_jogo"]) for r in tecnicos_novos)
        if coletivas_novas:
            self.carregar_linhas(
                "estatisticas_coletivas",
                coletivas_novas,
                write_disposition="WRITE_APPEND",
                permitir_novas_colunas=True,
            )
            ids_por_fato["estatisticas_coletivas"].update(int(r["id_jogo"]) for r in coletivas_novas)
        if jogadores_stats_novos:
            self.carregar_linhas(
                "estatisticas_jogadores",
                jogadores_stats_novos,
                write_disposition="WRITE_APPEND",
                permitir_novas_colunas=True,
            )
            ids_por_fato["estatisticas_jogadores"].update(int(r["id_jogo"]) for r in jogadores_stats_novos)
        if finalizacoes_novas:
            self.carregar_linhas("finalizacoes", finalizacoes_novas, write_disposition="WRITE_APPEND")
            ids_por_fato["finalizacoes"].update(int(r["id_jogo"]) for r in finalizacoes_novas)

        # 3. `jogos` por último (marcador de commit dos jogos completos)
        self.carregar_linhas("jogos", jogos_novos, write_disposition="WRITE_APPEND")
        ids_jogos.update(ids_neste_lote)

        return len(jogos_novos), len(clubes_novos), len(jogadores_novos)

    def backup_para_arquivo_local(self, destino: Path) -> Path:
        """Salva uma cópia completa do banco MotherDuck em um arquivo `.duckdb` local."""
        destino = Path(destino).resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(".tmp.duckdb")
        if tmp.exists():
            tmp.unlink()
        p_sql = str(tmp).replace("\\", "/").replace("'", "''")
        with self._write_lock:
            cur = self._cursor()
            try:
                cur.execute(f"ATTACH '{p_sql}' AS _bkp_local")
                for tabela in ORDEM_TABELAS:
                    if self.tabela_existe(tabela):
                        cur.execute(
                            f'CREATE OR REPLACE TABLE _bkp_local.main."{tabela}" '
                            f"AS SELECT * FROM {self.tbl_ref(tabela)}"
                        )
                cur.execute("DETACH _bkp_local")
            finally:
                cur.close()
        tmp.replace(destino)
        return destino


def _cli() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    parser = argparse.ArgumentParser(description="Utilitário MotherDuck/DuckDB (ScoutMatch)")
    parser.add_argument("--db", default=None, help="Nome do database na MotherDuck (padrão: .env / futebol)")
    parser.add_argument("--local", default=None, help="Opcional: caminho de arquivo .duckdb local")
    parser.add_argument("--limpar-dados", action="store_true", help="Recria vazias apenas as tabelas de dados")
    parser.add_argument("--auditar-duplicatas", action="store_true", help="Audita duplicatas em todas as 8 tabelas")
    parser.add_argument("--backup-local", default=None, help="Exporta cópia completa para arquivo .duckdb local")
    parser.add_argument("--status", action="store_true", help="Exibe contagem atual das tabelas")
    args = parser.parse_args()

    cli = MotherDuckClient(dataset_id=args.db, local_path=args.local)
    try:
        if args.limpar_dados:
            cli.limpar_tabelas_dados()
            logger.info("Resumo após limpeza: %s", cli.resumo_tabelas())
        elif args.auditar_duplicatas:
            dup = cli.auditar_duplicatas()
            total_dup = sum(dup.values())
            logger.info("Auditoria de duplicatas (%s.%s): %s | TOTAL=%d", cli.project_id, cli.dataset_id, dup, total_dup)
            return 1 if total_dup > 0 else 0
        elif args.backup_local:
            p = cli.backup_para_arquivo_local(Path(args.backup_local))
            logger.info("Backup local salvo em %s (%.1f MB).", p, p.stat().st_size / (1024 * 1024))
        else:
            cli.garantir_estrutura()
            logger.info("Resumo das tabelas em %s.%s: %s", cli.project_id, cli.dataset_id, cli.resumo_tabelas())
        return 0
    finally:
        cli.close()


if __name__ == "__main__":
    raise SystemExit(_cli())
