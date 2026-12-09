"""Recording pyodbc-shaped fakes for the FNB Azure SQL persistence tests.

No database, cluster or network is touched: every statement is captured and
answered from a caller-supplied script of result sets.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"

Responder = Callable[[str], Tuple[Optional[Sequence[str]], List[tuple]]]


def load_script(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FakeCursor:
    def __init__(self, conn: "FakeConnection") -> None:
        self._conn = conn
        self.description: Optional[List[tuple]] = None
        self._rows: List[tuple] = []

    def execute(self, sql: str, params: Any = None) -> "FakeCursor":
        self._conn.executed.append((sql, params))
        cols, rows = self._conn.responder(sql)
        self.description = [(c,) for c in cols] if cols is not None else None
        self._rows = list(rows)
        return self

    def fetchall(self) -> List[tuple]:
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self) -> Optional[tuple]:
        return self._rows.pop(0) if self._rows else None

    def close(self) -> None:
        self._conn.cursors_closed += 1

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *exc: Any) -> bool:
        self.close()
        return False


class FakeConnection:
    def __init__(self, connstr: str, responder: Responder) -> None:
        self.connstr = connstr
        self.responder = responder
        self.executed: List[Tuple[str, Any]] = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.cursors_closed = 0

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True

    def __enter__(self) -> "FakeConnection":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        return False


class FakeConnector:
    """Stand-in for ``_sql_env.connect``; records every connection opened."""

    def __init__(self, responder: Responder) -> None:
        self.responder = responder
        self.connections: List[FakeConnection] = []

    def __call__(self, connstr: str, *args: Any, **kwargs: Any) -> FakeConnection:
        conn = FakeConnection(connstr, self.responder)
        self.connections.append(conn)
        return conn

    @property
    def statements(self) -> List[str]:
        return [sql for c in self.connections for sql, _ in c.executed]


SQL_ENV_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
    "SQL_SERVER",
    "SQL_DATABASE",
)

POSTGRES_DIALECT_MARKERS = (
    "pg_indexes",
    "pg_trigger",
    "SET TRANSACTION READ ONLY",
    "ON CONFLICT",
    "EXCLUDED.",
    "%s",
    "::",
    " LIMIT ",
    "ILIKE",
    "NOW()",
    "RETURNING",
)
