"""Provider-selection shim for the evidence source adapters.

WO-2026-1004 / KN-107: owner decision is MSSQL-only. This dispatcher makes the
switch config-only:

    PCF_DB_PROVIDER=postgres|mssql      (default: postgres)

Parity-first gate: postgres remains the default until MSSQL cutover evidence
exists (dataestate.CutoverStateMachine / migration_reconciliation PASS). An
unrecognised provider value fails closed — a mistyped flag must never make
the service silently read from the wrong estate.

Consumers (app.py, watch.py) call adapter()/connect()/collect() here instead
of importing pg_source directly; neither consumer needs dialect knowledge.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from . import pg_source

_PROVIDER_ENV = "PCF_DB_PROVIDER"
_PROVIDERS = ("postgres", "mssql")


def provider() -> str:
    """Active provider. Fail closed on an unrecognised value."""
    p = os.environ.get(_PROVIDER_ENV, "postgres").strip().lower()
    if p not in _PROVIDERS:
        raise RuntimeError(
            f"{_PROVIDER_ENV}={p!r} is invalid — expected one of "
            f"{_PROVIDERS} (fail closed)"
        )
    return p


def adapter():
    """The active source adapter module (pg_source | mssql_source)."""
    if provider() == "mssql":
        from . import mssql_source

        return mssql_source
    return pg_source


def has_dsn() -> bool:
    """True when a connection string is resolvable for the active provider."""
    if provider() == "mssql":
        from . import mssql_source

        return bool(mssql_source.resolve_dsn())
    return any(
        os.environ.get(e)
        for e in ("KORENET_PG_CONNECTION_STRING", "POSTGRES_CONNECTION_STRING")
    )


def connect(timeout_s: int = 15):
    """Open a read-only connection for the active provider. Fail closed."""
    if provider() == "mssql":
        from . import mssql_source

        return mssql_source.connect(timeout_s=timeout_s)
    raw = next(
        (
            os.environ.get(e)
            for e in ("KORENET_PG_CONNECTION_STRING", "POSTGRES_CONNECTION_STRING")
            if os.environ.get(e)
        ),
        None,
    )
    if not raw:
        raise RuntimeError("no PG connection string in env — fail closed")
    import psycopg2

    return psycopg2.connect(
        pg_source._normalize_dsn(raw),
        options="-c default_transaction_read_only=on "
        f"-c statement_timeout={int(timeout_s * 1000)}",
    )


def collect(
    key: str, conn=None
) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    """Provider-agnostic collect — delegates to the active adapter."""
    return adapter().collect(key, conn=conn)
