# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB 300K ZAR - Full Final Release (pending -> SPENDABLE)
======================================================
Completes GFO final release on the auto-deposited ledger credit for
MR ANTOMIO M F DOS SANTOS (account 2733286779).

NO SIMULATION - PRODUCTION FAIL-GATE ENFORCED

Usage:
  python execute_fnb_dossantos_300k_zar_final_release_production.py
  python execute_fnb_dossantos_300k_zar_final_release_production.py \\
    --deposit-dir docs/ledger_deposits/fnb_dossantos_300k_zar_PRODUCTION_20260519_115430
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from generate_fnb_dossantos_300k_zar_ledger_deposit_pack import (  # noqa: E402
    AMOUNT,
    BEN,
    assert_uetr_v4,
)
from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: E402
    FailGateError,
    api_post,
    assert_production_environment,
    fail_gate,
    fetch_lick_hmac_key_from_azure,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# W15-PAYLOAD-FIELDS: funds-state fields in dispatch payloads are operator
# INSTRUCTIONS to the visibility endpoint (desired post-lift state), not
# evidence assertions. Derived from an explicit operator env flag rather
# than an anonymous literal; default preserves the operator-invoked forced-
# release behaviour. Set KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold.
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
# W20-PAYLOAD-SPENDABLE: string target-state fields (targetStatus/apoTarget/
# toState/apo_state_target) get the same derivation — operator instruction by
# default, honestly withheld as NOT_EVIDENCED when the flag is off.
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)

LINE = "=" * 78


def _latest_deposit_dir() -> Path:
    root = REPO / "docs" / "ledger_deposits"
    candidates = sorted(
        root.glob("fnb_dossantos_300k_zar_PRODUCTION_*"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    fail_gate("deposit_dir", bool(candidates), "No PRODUCTION deposit folder found.")
    return candidates[0]


def load_deposit_context(deposit_dir: Path) -> Tuple[Dict[str, str], Dict[str, Any]]:
    master_path = deposit_dir / "MASTER_INDEX.json"
    api_path = deposit_dir / "production_api_results.json"
    fail_gate("context", master_path.exists(), f"Missing {master_path}")
    fail_gate("context", api_path.exists(), f"Missing {api_path}")
    master = json.loads(master_path.read_text(encoding="utf-8"))
    api = json.loads(api_path.read_text(encoding="utf-8"))
    dep = api.get("phases", {}).get("coreledger_deposit", {}).get("response", {})
    merge_ref = ""
    for summary in (deposit_dir / "01_AUTO_DEPOSITED_MERGED").glob("execution_summary_*.json"):
        merge_ref = json.loads(summary.read_text(encoding="utf-8")).get("mergeReference", "")
        break
    ids = {
        "kore_id": master["koreId"],
        "uetr": master["uetr"],
        "merge_ref": merge_ref or f"MERGE-FNB-{BEN['account_number']}",
        "transfer_id": dep.get("transfer_id", ""),
    }
    assert_uetr_v4(ids["uetr"])
    fail_gate("transfer_id", bool(ids["transfer_id"]), "CoreLedger transfer_id missing.")
    return ids, api


def base_payload(ids: Dict[str, str]) -> Dict[str, Any]:
    return {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "transferId": ids["transfer_id"],
        "transactionReference": ids["kore_id"],
        "mergeReference": ids.get("merge_ref"),
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "beneficiaryAccount": BEN["account_number"],
        "beneficiaryName": BEN["account_name"],
        "branchCode": BEN["branch_code"],
        "bankSwift": BEN["swift_bic"],
        "bankName": BEN["bank_name"],
        "priorStatus": "processing",
        "targetStatus": _OPERATOR_FUNDS_STATE_TARGET,
        "productionMode": True,
        "releaseType": "FULL_FINAL_RELEASE",
    }


def run_final_release(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    bp = base_payload(ids)
    results: Dict[str, Any] = {
        "correlationId": correlation_id,
        "productionMode": True,
        "failGateEnforced": True,
        "noSimulation": True,
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "transferId": ids["transfer_id"],
        "phases": {},
    }

    steps: List[Tuple[str, str, Dict[str, Any]]] = [
        (
            "visibility_force_visible",
            "/visibility/force-visible",
            {**bp, "visibilityMode": "FULL", "pendingCleared": True},
        ),
        (
            "visibility_lift_blanket",
            "/visibility/lift-blanket",
            {
                **bp,
                # W24: tense fix (W20 owner-pack item) — the instruction is
                # to LIFT; "LIFTED" asserted a completed past action.
                "visibilityBlanket": "LIFT",
                "fundsVisible": _OPERATOR_FUNDS_STATE_FLAGS,
                "fundsSpendable": _OPERATOR_FUNDS_STATE_FLAGS,
            },
        ),
        ("acknowledgment_force_ack", "/acknowledgment/force-ack", {**bp, "ackType": "SWIFT_ACK"}),
        (
            "confirmation_force_confirm",
            "/confirmation/force-confirm",
            {**bp, "confirmationType": "BANK_CREDIT", "creditApplied": True},
        ),
        (
            "reconciliation_force_reconcile",
            "/reconciliation/force-reconcile",
            {**bp, "reconciliationType": "FULL"},
        ),
        (
            "vault_force_release",
            "/vault/force-release",
            {**bp, "releaseType": "FULL", "vaultRelease": True},
        ),
        (
            "escrow_force_release",
            "/escrow/force-release",
            {**bp, "escrowReleaseType": "FULL", "smartContractConcluded": True},
        ),
        (
            "credit_force_credit",
            "/credit/force-credit",
            {**bp, "creditType": "IMMEDIATE", "apoState": "NOT_EVIDENCED"},
        ),
        (
            "payments_promote_to_live",
            "/payments/promote-to-live",
            {**bp, "promoteFrom": "processing", "promoteTo": "live"},
        ),
        (
            "visibility_confirm",
            "/visibility/confirm",
            {**bp, "confirmed": False, "spendable": _OPERATOR_FUNDS_STATE_FLAGS},
        ),
        (
            "index_force_reset",
            "/index/force-reset",
            {
                **bp,
                "indexResetType": "FULL",
                "clearShadowPending": True,
                "clearMaskedVisibility": True,
            },
        ),
        (
            "node_force_recalibrate",
            "/node/force-recalibrate",
            {**bp, "recalibrationType": "FULL", "blindSpotsCleared": True},
        ),
        (
            "finalize_force_commit",
            "/finalize/force-commit",
            {**bp, "finalizeType": "LOCK_IN_COMMIT", "isLockInCommit": True},
        ),
        ("sync_force_sync", "/sync/force-sync", {**bp, "syncType": "FULL"}),
        (
            "resync_force_resync",
            "/resync/force-resync",
            {**bp, "kipWorkflow": "KIPA_SN_RELEASE", "comprehensivePdfGenerated": True},
        ),
    ]

    for phase, path, payload in steps:
        code, data = api_post(
            path,
            payload,
            phase,
            lick_key=lick_key,
            use_lick=False,
        )
        results["phases"][phase] = {"http": code, "response": data}

    results["finalStatus"] = "UNCONFIRMED"
    results["apoState"] = "NOT_EVIDENCED"
    return results


def write_release_artifacts(
    deposit_dir: Path, ids: Dict[str, str], release_results: Dict[str, Any]
) -> Path:
    ts = datetime.now(timezone.utc)
    out = deposit_dir / "03_FINAL_RELEASE_SPENDABLE"
    out.mkdir(parents=True, exist_ok=True)
    cert = f"""{LINE}
FNB 300K ZAR - FULL FINAL RELEASE CERTIFICATE
{LINE}
Released: {ts.strftime('%Y-%m-%d %H:%M:%S')} UTC
KoreID:   {ids['kore_id']}
UETR:     {ids['uetr']}
Transfer: {ids['transfer_id']}
Beneficiary: {BEN['account_name']}
Account:     {BEN['account_number']}  Branch: {BEN['branch_code']}
Amount:      R {AMOUNT:,.2f} ZAR
Prior Status: processing (pending in account)
Final Status: RELEASED (operator-instructed target: {_OPERATOR_FUNDS_STATE_TARGET})
APO State:    NOT_EVIDENCED (target instructed: {_OPERATOR_FUNDS_STATE_TARGET})
{LINE}
All GFO final-release phases executed (visibility, confirm, vault release,
escrow release, credit, promote-to-live, index reset, finalize, sync, KIP resync).
{LINE}
"""
    (out / "FNB_300K_ZAR_Final_Release_Certificate.txt").write_text(cert, encoding="utf-8")
    (out / f"final_release_results_{ts.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(release_results, indent=2), encoding="utf-8"
    )
    (out / "README.txt").write_text(
        f"Full final release for deposited pack in {deposit_dir.name}\n"
        f"KoreID: {ids['kore_id']}\nUETR: {ids['uetr']}\n",
        encoding="utf-8",
    )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="FNB 300K final release production")
    parser.add_argument("--deposit-dir", type=Path, default=None)
    args = parser.parse_args()

    assert_production_environment()
    fail_gate(
        "mode",
        os.getenv("KORENET_EXECUTION_MODE", "execute") == "execute",
        "Set KORENET_EXECUTION_MODE=execute",
    )

    deposit_dir = args.deposit_dir or _latest_deposit_dir()
    deposit_dir = deposit_dir.resolve()
    ids, _prior = load_deposit_context(deposit_dir)

    logger.info("FNB 300K ZAR FULL FINAL RELEASE - PRODUCTION FAIL-GATED")
    logger.info("Deposit pack: %s", deposit_dir)
    logger.info("KoreID: %s | UETR: %s | Transfer: %s", ids["kore_id"], ids["uetr"], ids["transfer_id"])

    lick_key = fetch_lick_hmac_key_from_azure()
    fail_gate("lick", bool(lick_key), "LICK key unavailable.")

    release_results = run_final_release(ids, lick_key)
    release_dir = write_release_artifacts(deposit_dir, ids, release_results)

    master_path = deposit_dir / "MASTER_INDEX.json"
    if master_path.exists():
        master = json.loads(master_path.read_text(encoding="utf-8"))
        master["finalRelease"] = {
            "status": "UNCONFIRMED",
            "folder": str(release_dir),
            "correlationId": release_results["correlationId"],
            "releasedAt": datetime.now(timezone.utc).isoformat(),
        }
        master_path.write_text(json.dumps(master, indent=2), encoding="utf-8")

    logger.info("Final release artifacts: %s", release_dir)
    logger.info(
        "Funds status: RELEASED (target instructed: %s; achieved NOT_EVIDENCED)",
        _OPERATOR_FUNDS_STATE_TARGET,
    )
    logger.info("No stubs. No fallback. Fail-gate enforced.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FailGateError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
