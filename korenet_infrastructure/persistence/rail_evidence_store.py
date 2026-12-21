"""Azure SQL evidence store for rail-health proof bundles.

This store is deliberately independent of the legacy persistence factory. The
production fleet is in a PostgreSQL-to-Azure-SQL cutover and some deployments
still expose the SQL connection through compatibility variable names. Rail
evidence must nevertheless persist to the real configured SQL surface without
importing or replacing the broader persistence layer.
"""

from __future__ import annotations

import json
import logging
import os
import re
import struct
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.RailEvidenceStore")

_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
_SQL_CONNECT_TIMEOUT = 15
_SQL_TOKEN_REFRESH_MARGIN_SECONDS = 300
_SCHEMA_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")


def _parse_connection_string(conn_str: str) -> Dict[str, str]:
    params: Dict[str, str] = {}
    for pair in (conn_str or "").split(";"):
        pair = pair.strip()
        if pair and "=" in pair:
            key, _, value = pair.partition("=")
            params[key.strip().lower()] = value.strip()
    return params


def _sql_connection_string() -> str:
    sql = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if sql:
        return sql
    compat = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    lowered = compat.lower()
    if "database.windows.net" in lowered or "authentication=" in lowered:
        return compat
    return ""


class _SqlTokenProvider:
    def __init__(self) -> None:
        self._credential = None
        self._token_struct: bytes = b""
        self._expires_on: float = 0.0

    def token_struct(self) -> bytes:
        now = time.time()
        if (
            self._token_struct
            and now < self._expires_on - _SQL_TOKEN_REFRESH_MARGIN_SECONDS
        ):
            return self._token_struct
        if self._credential is None:
            from azure.identity import DefaultAzureCredential

            kwargs = (
                {"exclude_environment_credential": True}
                if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
                else {}
            )
            self._credential = DefaultAzureCredential(**kwargs)
        token = self._credential.get_token(_SQL_TOKEN_SCOPE)
        raw = token.token.encode("utf-16-le")
        self._token_struct = struct.pack(f"<I{len(raw)}s", len(raw), raw)
        self._expires_on = float(token.expires_on)
        return self._token_struct


class RailEvidenceSqlStore:
    """Persist rail evidence in Azure SQL with a small, stable contract."""

    def __init__(self, *, schema: str = "monitoring", database: str = "") -> None:
        if not _SCHEMA_RE.fullmatch(schema):
            raise ValueError("rail evidence SQL schema must be a valid identifier")
        self._schema = schema
        self._connection_string = _sql_connection_string()
        self._params = _parse_connection_string(self._connection_string)
        self._database = (
            database
            or os.environ.get("KORENET_SQL_DATABASE", "").strip()
            or self._params.get("database", "")
            or "KoreNetProd"
        )
        self._mem: List[Dict[str, Any]] = []
        self._token_provider = _SqlTokenProvider()
        self._sql_available = bool(self._connection_string)
        if self._sql_available:
            try:
                import pyodbc  # noqa: F401
            except ImportError as exc:
                raise RuntimeError(
                    "RailEvidenceSqlStore: SQL connection configured but pyodbc is unavailable"
                ) from exc

    @property
    def backend(self) -> str:
        return "azure_sql" if self._sql_available else "dev_volatile"

    def _has_sql_auth(self) -> bool:
        return bool(self._params.get("user id") or self._params.get("uid")) and bool(
            self._params.get("password") or self._params.get("pwd")
        )

    def _odbc_string(self) -> str:
        server = self._params.get("server", "")
        if server and not server.startswith("tcp:"):
            server = f"tcp:{server}"
        driver = os.environ.get(
            "KORENET_SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server"
        )
        parts = [
            f"DRIVER={{{driver}}}",
            f"Server={server}",
            f"Database={self._database}",
            "Encrypt=yes",
            "TrustServerCertificate=no",
            f"Connection Timeout={_SQL_CONNECT_TIMEOUT}",
        ]
        if self._has_sql_auth():
            parts.append(
                f"UID={self._params.get('user id') or self._params.get('uid')}"
            )
            parts.append(
                f"PWD={self._params.get('password') or self._params.get('pwd')}"
            )
        return ";".join(parts)

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        import pyodbc

        attrs: Dict[int, bytes] = {}
        if not self._has_sql_auth():
            attrs[_SQL_COPT_SS_ACCESS_TOKEN] = self._token_provider.token_struct()
        conn = pyodbc.connect(self._odbc_string(), attrs_before=attrs or None)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _ensure_schema(self) -> None:
        statements = [
            f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{self._schema}') EXEC(N'CREATE SCHEMA [{self._schema}] AUTHORIZATION [dbo]')",
            f"""IF OBJECT_ID(N'{self._schema}.monitoring_metrics', N'U') IS NULL CREATE TABLE {self._schema}.monitoring_metrics (
                metric_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                metric_type NVARCHAR(128) NULL,
                value FLOAT NULL,
                recorded_at NVARCHAR(64) NOT NULL,
                data NVARCHAR(MAX) NULL)""",
            f"""IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_{self._schema}_monitoring_metrics_type_time' AND object_id = OBJECT_ID(N'{self._schema}.monitoring_metrics'))
                CREATE INDEX ix_{self._schema}_monitoring_metrics_type_time
                ON {self._schema}.monitoring_metrics (metric_type, recorded_at DESC)""",
        ]
        with self._connect() as conn:
            cur = conn.cursor()
            for statement in statements:
                cur.execute(statement)

    def save_monitoring_metric(self, metric_data: Dict[str, Any]) -> str:
        metric_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            self._ensure_schema()
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"INSERT INTO {self._schema}.monitoring_metrics (metric_id, metric_type, value, recorded_at, data) VALUES (?, ?, ?, ?, ?)",
                    (
                        metric_id,
                        metric_data.get("metric_type", ""),
                        float(metric_data.get("value", 0)),
                        ts,
                        json.dumps(metric_data, default=str),
                    ),
                )
        else:
            self._mem.insert(
                0,
                {"metric_id": metric_id, "recorded_at": ts, **metric_data},
            )
        return metric_id

    def get_monitoring_metrics(
        self,
        metric_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        if self._sql_available:
            self._ensure_schema()
            with self._connect() as conn:
                cur = conn.cursor()
                if metric_type:
                    cur.execute(
                        f"SELECT TOP (?) * FROM {self._schema}.monitoring_metrics WHERE metric_type = ? ORDER BY recorded_at DESC",
                        (limit, metric_type),
                    )
                else:
                    cur.execute(
                        f"SELECT TOP (?) * FROM {self._schema}.monitoring_metrics ORDER BY recorded_at DESC",
                        (limit,),
                    )
                columns = [desc[0] for desc in cur.description]
                rows = [dict(zip(columns, row)) for row in cur.fetchall()]
        else:
            rows = list(self._mem)
            if metric_type:
                rows = [row for row in rows if row.get("metric_type") == metric_type]
            rows = rows[:limit]
        decoded: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            data = item.get("data")
            if isinstance(data, str):
                try:
                    item["data"] = json.loads(data)
                except (TypeError, ValueError):
                    pass
            decoded.append(item)
        return decoded
