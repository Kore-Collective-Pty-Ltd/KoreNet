"""Provider-selection shim for the evidence source adapters.

WO-2026-1004 / KN-107: owner decision is MSSQL-only. This dispatcher makes the
switch config-only:

    PCF_DB_PROVIDER=mssql      (default: mssql)

Deployment requires MSSQL cutover evidence (dataestate.CutoverStateMachine /
migration_reconciliation PASS). Unsupported providers fail closed rather
than silently reading from a legacy estate.

Consumers (app.py, watch.py) call adapter()/connect()/collect() here instead
of importing pg_source directly; neither consumer needs dialect knowledge.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

_PROVIDER_ENV = "PCF_DB_PROVIDER"
_PROVIDERS = ("mssql",)


def provider() -> str:
    """Active provider. Fail closed on an unrecognised value."""
    p = os.environ.get(_PROVIDER_ENV, "mssql").strip().lower()
    if p not in _PROVIDERS:
        raise RuntimeError(
            f"{_PROVIDER_ENV}={p!r} is invalid — expected one of "
            f"{_PROVIDERS} (fail closed)"
        )
    return p


def adapter():
    """The approved MSSQL source adapter module."""
    provider()
    from . import mssql_source

    return mssql_source


def has_dsn() -> bool:
    """True when a connection string is resolvable for the active provider."""
    return bool(adapter().resolve_dsn())


def connect(timeout_s: int = 15):
    """Open a read-only connection for the active provider. Fail closed."""
    return adapter().connect(timeout_s=timeout_s)


def collect(
    key: str, conn=None
) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    """Provider-agnostic collect — delegates to the active adapter."""
    return adapter().collect(key, conn=conn)
