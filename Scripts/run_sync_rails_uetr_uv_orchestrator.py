#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run SyncRailsUETRUVOrchestrator: LICK-sealed rail/UETR/UV sync + optional production API.

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521 (default for --gfo36)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator import (  # noqa: E402
    SyncRailsUETRUVOrchestrator,
)
from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402

DEFAULT_CORRELATION = "SOV-GFO36-KORE-COLLECTIVE-20260521"

GFO36_BUNDLES: List[Dict[str, str]] = [
    {
        "key": "pappas_1b_ms",
        "uetr": "9c45120d-50b4-4df3-be7f-b89b72c5d8a1",
        "transactionId": "TXN-GFO36-PAPPAS-MS-1B",
        "koreId": "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d",
    },
    {
        "key": "mlg_wf_10m",
        "uetr": "d5f56491-d9f4-42e5-9cfd-b3957692715b",
        "transactionId": "TXN-GFO36-MLG-WF-4AE601F9B219",
        "koreId": "KOREID-GFO36-WF-8d94238a54c7",
    },
    {
        "key": "mlg_bofa_10m",
        "uetr": "c2055e1f-11b9-48ba-bc0f-60e16fce0000",
        "transactionId": "TXN-10M-MLG-BOFA-IOLTA-20260526115710-D6237461",
        "koreId": "KOREID-RERUN-10-3F645D883891",
    },
    {
        "key": "groth_600m",
        "uetr": "fb5ac38a-f355-4998-a015-22b7507edff6",
        "transactionId": "TXN-GFO36-GROTH-600M-JPM",
        "koreId": "KORE-TXN-26052611-21F0CCA0",
    },
]


def _production_sync(bundles: List[Dict[str, str]]) -> Dict[str, Any]:
    """Push UV chain + PG backfill via production API (RailSync / persistence)."""
    from repair_gfo36_uetr import (  # noqa: WPS433
        PAYMENTS,
        _bootstrap_auth,
        _pg_upsert_transaction,
        _probe_uv,
        _uv_chain_to_spendable,
    )
    from execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 import KoreNetClient  # noqa: WPS433

    load_dotenv()
    try_load_production_lick_key(REPO)
    _bootstrap_auth()
    client = KoreNetClient()
    by_key = {p["key"]: p for p in PAYMENTS}
    results: List[Dict[str, Any]] = []
    for bundle in bundles:
        key = bundle["key"]
        payment = by_key.get(key)
        if not payment:
            continue
        txn_id = bundle["transactionId"]
        before = _probe_uv(client, payment["uetr"])
        entry: Dict[str, Any] = {
            "key": key,
            "uetr": payment["uetr"],
            "before": before,
            "pgBackfill": _pg_upsert_transaction(payment),
            "uvTransition": _uv_chain_to_spendable(
                client,
                payment,
                txn_id,
                already_spendable=before.get("isSpendable") is True,
            ),
            "after": _probe_uv(client, payment["uetr"]),
        }
        results.append(entry)
    return {"production": True, "payments": results}


def main() -> int:
    parser = argparse.ArgumentParser(description="Rail / UETR / UV sync orchestrator")
    parser.add_argument("--gfo36", action="store_true", help="Include GFO-36 four-payment bundles")
    parser.add_argument(
        "--production",
        action="store_true",
        help="Also run production RailSync UV chain + PG backfill",
    )
    parser.add_argument("--correlation-id", default=os.environ.get("CORRELATION_ID", DEFAULT_CORRELATION))
    parser.add_argument(
        "--output-dir",
        default=str(
            REPO
            / "deployments"
            / "sovereign_evidence"
            / "sync_rails_uetr_uv_orchestrator"
        ),
    )
    args = parser.parse_args()

    load_dotenv()
    try_load_production_lick_key(REPO)

    evidence_root = Path(args.output_dir)
    evidence_root.mkdir(parents=True, exist_ok=True)
    os.environ["SOVEREIGN_EVIDENCE_DIR"] = str(evidence_root)

    bundles = list(GFO36_BUNDLES) if args.gfo36 else []
    orch = SyncRailsUETRUVOrchestrator(evidence_root=evidence_root)
    sealed = orch.run_full_sync(payment_bundles=bundles)

    report: Dict[str, Any] = {
        "correlationId": args.correlation_id,
        "orchestrator": "SyncRailsUETRUVOrchestrator",
        "completedAtUtc": datetime.now(timezone.utc).isoformat(),
        "evidenceRoot": str(evidence_root),
        "lickSealed": sealed,
    }

    if args.production and bundles:
        report["productionSync"] = _production_sync(bundles)

    out = evidence_root / "sync_orchestrator_manifest.json"
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
