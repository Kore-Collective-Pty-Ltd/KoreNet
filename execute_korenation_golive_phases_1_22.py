#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Execute KoreNation GoLive orchestrator phases 1-22 (excludes eternal seal)."""

from __future__ import annotations

import importlib.util
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict

_master_prompt_path = os.path.join(os.path.dirname(__file__), "execute_master_prompt_rev_7.7.7.py")
_spec = importlib.util.spec_from_file_location("execute_master_prompt_rev_777", _master_prompt_path)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"Cannot load master prompt helper: {_master_prompt_path}")
_master = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_master)

API_BASE_URL = _master.API_BASE_URL
CURRENT_REVISION = _master.CURRENT_REVISION
SOVEREIGN_PRINCIPAL = _master.SOVEREIGN_PRINCIPAL
api_call = _master.api_call
log_operation = _master.log_operation

FROM_PHASE = int(os.getenv("GOLIVE_FROM_PHASE", "1"))
TO_PHASE = int(os.getenv("GOLIVE_TO_PHASE", "22"))
EXECUTE_TIMEOUT = int(os.getenv("GOLIVE_EXECUTE_TIMEOUT", "900"))
INCLUDE_ETERNAL_SEAL = os.getenv("GOLIVE_INCLUDE_ETERNAL_SEAL", "").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
} or TO_PHASE >= 23


def main() -> int:
    print("=" * 80)
    print("KORENATION GOLIVE - PHASES {0}-{1}".format(FROM_PHASE, TO_PHASE))
    print(f"API: {API_BASE_URL}")
    print(f"Range: {FROM_PHASE} -> {TO_PHASE}")
    print(f"Revision: {CURRENT_REVISION}")
    print("=" * 80)

    status = api_call("GET", "/session-orchestrators/korenation-golive/status", timeout=120)
    log_operation("Pre-flight status", status)
    if not status.get("success"):
        print("Aborting: KoreNationGoLive API unavailable.")
        return 1

    payload: Dict[str, Any] = {
        "requestedBy": SOVEREIGN_PRINCIPAL,
        "fromPhase": FROM_PHASE,
        "toPhase": TO_PHASE,
        "includeEternalSeal": INCLUDE_ETERNAL_SEAL,
    }

    started = time.time()
    result = api_call(
        "POST",
        "/session-orchestrators/korenation-golive/phases/execute",
        data=payload,
        timeout=EXECUTE_TIMEOUT,
    )
    elapsed = time.time() - started

    log_operation(
        f"Execute phases {FROM_PHASE}-{TO_PHASE}",
        result,
        {"elapsedSeconds": round(elapsed, 1)},
    )

    report = {
        "executionType": f"KoreNationGoLivePhases{FROM_PHASE}-{TO_PHASE}",
        "requestedBy": SOVEREIGN_PRINCIPAL,
        "fromPhase": FROM_PHASE,
        "toPhase": TO_PHASE,
        "includeEternalSeal": INCLUDE_ETERNAL_SEAL,
        "success": result.get("success"),
        "elapsedSeconds": round(elapsed, 1),
        "completedAt": datetime.now(timezone.utc).isoformat(),
        "response": result.get("data"),
        "error": result.get("error"),
    }

    out_path = os.path.join(
        os.path.dirname(__file__),
        f"korenation_golive_phases_{FROM_PHASE}_{TO_PHASE}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}.json",
    )
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=str)
    print(f"\nReport written: {out_path}")

    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
