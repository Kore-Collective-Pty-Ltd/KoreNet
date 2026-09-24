#!/usr/bin/env python3
"""Sync NCD portal instruments into CRM (Postgres) from API or local registry fallback."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "services" / "crm-portal"))

os.environ.setdefault("KORENET_REPO_ROOT", str(REPO))
os.environ.setdefault("NCD_REGISTRY_FALLBACK", str(REPO / "_full_ncd_registry.json"))
os.environ.setdefault("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")

# Load repo .env when present (CRM PG DSN, NCD portal URL, etc.)
_env_file = REPO / ".env"
if _env_file.is_file():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")


def main() -> int:
    import time

    import app as crm_app  # noqa: WPS433

    crm_app._ensure_pool()
    deadline = time.time() + 90.0
    while not crm_app._pool_initialized and time.time() < deadline:
        time.sleep(1.0)
    if not crm_app._pool_initialized or crm_app._pool is None:
        print(
            "ERROR: CRM PostgreSQL pool unavailable (check KORENET_CRM_PG_CONNECTION_STRING)",
            file=sys.stderr,
        )
        return 2

    result = crm_app._crm_sync_ncd_instruments_blocking()
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
