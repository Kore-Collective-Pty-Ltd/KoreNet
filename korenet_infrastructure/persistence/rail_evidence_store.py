"""SQL-only monitoring evidence store; schema provisioned by governed migrations.

The adapter does not create schema or tables on a read or write. An unavailable
configured database is an error, not an invitation to use volatile evidence.
Volatile storage is local development only.
"""

from __future__ import annotations

import copy
import json
import os
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

from .sql_database import _is_production
from .sync_ledger_schema import (
    normalize_sql_connection_string,
    parse_sql_connect_kwargs,
    pyodbc_connect,
    resolve_sql_connection_string,
)

_SCHEMA_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")


class RailEvidenceSqlStore:
    """Persist diagnostic evidence, using the shared Azure SQL connection policy."""

    def __init__(self, *, schema: str = "monitoring", database: str = "") -> None:
        if not _SCHEMA_RE.fullmatch(schema):
            raise ValueError("rail evidence SQL schema must be a valid identifier")
        self._table = f"[{schema}].[monitoring_metrics]"
        raw = (
            resolve_sql_connection_string()
            or os.environ.get("AZURE_SQL_CONNECTION_STRING", "").strip()
        )
        self._connection_string = ""
        self._mem: List[Dict[str, Any]] = []
        if raw:
            params = parse_sql_connect_kwargs(raw, database=database or None)
            if not params.get("host"):
                raise ValueError("rail evidence SQL endpoint is not configured")
            if str(params.get("encrypt", "yes")).lower() in ("no", "false", "disable"):
                raise ValueError("rail evidence SQL requires encryption")
            self._connection_string = normalize_sql_connection_string(
                raw, database=database or None
            )
            try:
                import pyodbc  # noqa: F401
            except ImportError as exc:
                raise RuntimeError("rail evidence SQL driver unavailable") from exc
        elif _is_production():
            raise RuntimeError("production rail evidence requires Azure SQL")

    @property
    def backend(self) -> str:
        return "azure_sql" if self._connection_string else "dev_volatile"

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        conn = pyodbc_connect(self._connection_string)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def save_monitoring_metric(self, metric_data: Dict[str, Any]) -> str:
        metric_id = str(uuid.uuid4())
        recorded_at = datetime.now(timezone.utc).isoformat()
        if self._connection_string:
            with self._connect() as conn:
                conn.cursor().execute(
                    f"INSERT INTO {self._table} (metric_id, metric_type, [value], recorded_at, data) VALUES (?, ?, ?, ?, ?)",
                    (
                        metric_id,
                        metric_data.get("metric_type", ""),
                        float(metric_data.get("value", 0)),
                        recorded_at,
                        json.dumps(metric_data, default=str),
                    ),
                )
        else:
            self._mem.insert(
                0,
                {
                    **copy.deepcopy(metric_data),
                    "metric_id": metric_id,
                    "recorded_at": recorded_at,
                },
            )
        return metric_id

    def get_monitoring_metrics(
        self, metric_type: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("rail evidence row limit must be in 1..1000")
        if not self._connection_string:
            rows = (
                [r for r in self._mem if r.get("metric_type") == metric_type]
                if metric_type
                else self._mem
            )
            return copy.deepcopy(rows[:limit])
        with self._connect() as conn:
            cur = conn.cursor()
            fields = "metric_id, metric_type, [value], recorded_at, data"
            if metric_type:
                cur.execute(
                    f"SELECT TOP (?) {fields} FROM {self._table} WHERE metric_type = ? ORDER BY recorded_at DESC, metric_id DESC",
                    (limit, metric_type),
                )
            else:
                cur.execute(
                    f"SELECT TOP (?) {fields} FROM {self._table} ORDER BY recorded_at DESC, metric_id DESC",
                    (limit,),
                )
            columns = [column[0] for column in cur.description]
            rows = [dict(zip(columns, row)) for row in cur.fetchall()]
        for row in rows:
            if isinstance(row.get("data"), str):
                row["data"] = json.loads(row["data"])
        return rows
