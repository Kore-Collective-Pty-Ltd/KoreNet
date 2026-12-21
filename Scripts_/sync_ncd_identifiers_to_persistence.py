#!/usr/bin/env python3
"""Bulk-sync NCD registry instruments into identifier_sync_ledger (korenet_persistence)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    NCD_PORTAL_SERVICE,
    upsert_instrument_identifiers,
)

DEFAULT_REGISTRY = Path(os.environ.get("NCD_REGISTRY_FILE", "/data/ncd_registry.json"))


def sync_registry(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    instruments = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(instruments, list):
        raise ValueError("registry must be a JSON array")

    synced = 0
    errors: list[dict] = []
    for inst in instruments:
        if not isinstance(inst, dict):
            continue
        if (inst.get("status") or "").upper() == "CANCELLED":
            continue
        try:
            result = upsert_instrument_identifiers(inst, service_name=NCD_PORTAL_SERVICE)
            if result.get("persisted"):
                synced += 1
            else:
                errors.append({"ncd_id": inst.get("ncd_id"), **result})
        except Exception as ex:
            errors.append({"ncd_id": inst.get("ncd_id"), "error": str(ex)})

    return {
        "registry": str(path),
        "serviceName": NCD_PORTAL_SERVICE,
        "instrumentCount": len(instruments),
        "synced": synced,
        "errors": errors[:20],
        "errorCount": len(errors),
    }


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_REGISTRY
    print(json.dumps(sync_registry(path), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
