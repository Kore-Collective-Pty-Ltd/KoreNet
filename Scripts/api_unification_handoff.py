#!/usr/bin/env python3
"""
API UNIFICATION + CROSSINGS REMEDIATION HANDOFF — 2026-12-13
Run server-side: python Scripts/api_unification_handoff.py

MISSION 1 — API UNIFICATION (owner standard: NO STUBS, NO MISSING ENDPOINTS, FULL IMPLEMENTATION):
  The canonical payment pattern (Scripts/execute_investec_500k_zar_bwmaid_stdbank_universal_settlement_qgm.py)
  requires this endpoint surface on api.korenet.cloud — verified 2026-12-13:
    404 MISSING: /api/v1/ledger-sync/sovereignty/assert, /omnivision/activate, /gbcc/launch,
      /gfo/execute, /orchestrator/execute, /api/v1/mx/pacs008/generate, /ledger-sync/sync,
      /ledger-sync/merge, /ledger-sync/broadcast, /ledger-sync/cross-integration/sync,
      /ledger-sync/full-orchestration
    401 AUTH: /api/v1/ull/broadcast/settlement, /ull/broadcast/perpetual (superadmin bearer unresolved)
    200 OK: /api/v1/settlement/execute, /api/v1/kip/resync, /api/v1/transfers/track
  FastAPI (korenet_infrastructure/api/app.py) does NOT implement the ledger-sync canonical
  surface — only payment-omniversal-ledger-sync/* scaffold routes. Check src/ .NET services
  for the real implementation; if absent, implement in full behind APIM gateway.korenet.cloud,
  retire the nginx fanout split-brain (korenet-korenet-api vs korenet-api digest split).
  VERIFY: re-run execute_investec_500k script — all steps must return non-404.

MISSION 2 — CROSSINGS REVISION (owner instruction):
  Revisit ALL current crossings and correct to accurate mechanics:
  - destinations are real bank-side accounts, NEVER internal mirrors
  - settlement at the central bank settlement account (SARB for ZA, BOJ for Japan)
  - FFC embedded in the payment instruction, not a separate leg
  - routing via MERCANTILE except German transactions which stay on Deutsche Bank
  Applies to: convergence corridor configs (config/convergence/), nostro registries,
  runbook leg definitions. Batch-review scripts/world_convergence_* generators too.

MISSION 3 — PENDING EXECUTIONS:
  - Scripts/rb_dbsmbc_boj_marine_finmin_usd291t_hold_001.py — skeleton only, finish and execute
  - RB-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-006 executed clean 2026-12-13 (exit 0)

EVIDENCE RULES: verbatim outcomes, owner-declared labels, no bank confirmation asserted.
"""
import json
import ssl
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://api.korenet.cloud/api/v1"
PROBE = [
    "/ledger-sync/sovereignty/assert",
    "/ledger-sync/omnivision/activate",
    "/ledger-sync/gbcc/launch",
    "/ledger-sync/gfo/execute",
    "/ledger-sync/orchestrator/execute",
    "/mx/pacs008/generate",
    "/ledger-sync/sync",
    "/ledger-sync/merge",
    "/ledger-sync/broadcast",
    "/ull/broadcast/settlement",
    "/ull/broadcast/perpetual",
    "/settlement/execute",
    "/kip/resync",
    "/ledger-sync/full-orchestration",
]


def probe():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    report = {"probedAt": datetime.now(timezone.utc).isoformat(), "endpoints": {}}
    for p in PROBE:
        req = urllib.request.Request(
            API + p,
            data=b"{}",
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                report["endpoints"][p] = r.status
        except urllib.error.HTTPError as e:
            report["endpoints"][p] = e.code
        except Exception as e:
            report["endpoints"][p] = f"error: {str(e)[:80]}"
    missing = [p for p, s in report["endpoints"].items() if s == 404]
    report["unified"] = len(missing) == 0
    report["missingCount"] = len(missing)
    print(json.dumps(report, indent=2))
    print(
        "UNIFIED-API-STATUS:",
        (
            "SERVING"
            if report["unified"]
            else f"NOT_UNIFIED ({len(missing)} endpoints 404)"
        ),
    )
    return 0 if report["unified"] else 1


if __name__ == "__main__":
    sys.exit(probe())
