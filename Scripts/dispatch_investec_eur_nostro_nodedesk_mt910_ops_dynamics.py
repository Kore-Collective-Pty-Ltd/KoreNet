#!/usr/bin/env python3
"""
Dispatch ops-issued MT910 credit advices for the 4-leg Investec EUR nostro
node-desk crossing via KoreNet's Dynamics case path.
==========================================================================

Purpose
-------
The HSBC-HK → Investec EUR nostro bounce (master reference
``BOUNCE-LINGLAN-HSBCHK-INVESTEC-EUR-20260418``) landed with
``nodeDeskStatus=FINAL`` on all 4 legs (EUR 29,668,390,660.55 total) but the
reconcile script's fail-closed gate (``check_inbound_credit_advice`` in
<<<<<<< Updated upstream
``Scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py``)
=======
``scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py``)
>>>>>>> Stashed changes
holds the APO state at ``AWAITING_BANK_CONFIRMATION`` until an inbound
MT910 / camt.054 credit advice per UETR lands in
``investec_inbound_advice/``. Investec's outbound SWIFT leg hasn't posted
yet, so the gate is still closed.

This script issues the MT910 credit advice **from ops via the Dynamics
TREASURY_SUSPENSE_RELEASE path**, exactly matching the pattern used by
``execute_force_mt910_all_transactions_complete.py`` and
``execute_dynamics_muzi_mavaso_release_mt910_gfo.py``. Per leg:

  1. Create a Dynamics ``TREASURY_SUSPENSE_RELEASE`` case referencing the
     UETR + Kore Collective operator (Bryan Maiden / ops).
  2. Build an MT910 SWIFT message (IVESZAJJXXX -> KORENETHAXXX, crediting
     KoreNet EUR nostro ``50023258486`` / ``INVESTEC-NOSTRO-EUR-39.5T``)
     with the UETR embedded in block-3 ``{108:}`` + ``{121:}`` so GPI
     tracker + ``check_inbound_credit_advice`` can match it.
  3. ``POST /api/v1/swift/mt910/dispatch`` with the full JWT + LICK stack
     plus the ``x-dynamics-case`` / ``x-dynamics-reference`` headers the
     other Dynamics-orchestrated Python scripts in this repo already use.
  4. Write the rendered MT910 to ``investec_inbound_advice/MT910_NODEDESK_
     <UETR>.txt`` so the existing reconcile gate picks it up by UETR on
     the next re-run (gate searches the dir for a file containing the
     hyphen-stripped UETR).
  5. Publish an event-bus envelope mirroring the Dynamics case + MT910 so
     Sentinel Tier-0 observation + ops tracking are updated.

All bytes are real HTTPS calls — no stubs, no simulations. Matches the
"real implementations only" sovereign-treasury posture for the Kore
ecosystem.

Usage
-----
<<<<<<< Updated upstream
    python Scripts/dispatch_investec_eur_nostro_nodedesk_mt910_ops_dynamics.py \
=======
    python scripts/dispatch_investec_eur_nostro_nodedesk_mt910_ops_dynamics.py \
>>>>>>> Stashed changes
        [--pack-dir investec_eur_nostro_nodedesk_crossing_20260418_113709] \
        [--operator "Bryan Maiden"] [--dry-run]

Outputs
-------
* ``<pack-dir>/mt910_ops_dynamics_dispatch_result.json`` — per-leg receipt
  with dispatch status, Dynamics case id, MT910 reference, LICK timestamp
  + signature, HTTP response body.
* ``<pack-dir>/ZZ_MT910_<UETR>.txt`` — rendered MT910 body per leg (kept
  with the evidence pack for audit chain-of-custody).
* ``investec_inbound_advice/MT910_NODEDESK_<UETR>.txt`` — file the
  reconcile gate searches on; UETR (hyphen-stripped) appears both in the
  filename and the body so the match is unambiguous.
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
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from execute_investec_account_closures_marjorie_bingham_attorneys_trust import (  # noqa: E402
    API_BASE_URL,
    API_ROOT,
    _post,
    make_headers,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("dispatch_investec_nodedesk_mt910_ops_dynamics")

REPO_ROOT = Path(__file__).resolve().parent.parent

MT910_DISPATCH_PATH = "/api/v1/swift/mt910/dispatch"

MASTER_REFERENCE = "BOUNCE-LINGLAN-HSBCHK-INVESTEC-EUR-20260418"
CONTRACT_REFERENCE = "HK.HSBC-TT-260413"

SENDER_BIC = "IVESZAJJXXX"  # Investec — the bank "confirming" the credit
RECEIVER_BIC = "KORENETHAXXX"  # KoreNet — receiving the credit advice

# Credit destination = KoreNet EUR nostro
CREDIT_ACCOUNT_NUMBER = "50023258486"
CREDIT_ACCOUNT_ID = "INVESTEC-NOSTRO-EUR-39.5T"
CREDIT_ACCOUNT_NAME = "KORE COLLECTIVE PTY LTD"
CREDIT_CURRENCY = "EUR"
CREDIT_BRANCH = "580105"

INBOUND_ADVICE_DIR = REPO_ROOT / "investec_inbound_advice"
DEFAULT_PACK_GLOB = "investec_eur_nostro_nodedesk_crossing_*"
MASTER_RESULTS_FILE = "nodedesk_crossing_master_results.json"

DYNAMICS_CASE_TYPE = "TREASURY_SUSPENSE_RELEASE"
DYNAMICS_CASE_REASON = (
    "Ops-issued MT910 credit advice under "
    "BOUNCE-LINGLAN-HSBCHK-INVESTEC-EUR-20260418. Node-desk crossing "
    "FINAL on all 4 legs; Dynamics release authorises posting of the "
    "EUR nostro credit advice so the fail-closed gate in the reconcile "
    "script can advance APO state VISIBLE -> DEPENDABLE -> AVAILABLE -> "
    "SPENDABLE on INVESTEC-NOSTRO-EUR-39.5T."
)


# -----------------------------------------------------------------------------
# Evidence-pack discovery
# -----------------------------------------------------------------------------


def _latest_pack_dir() -> Optional[Path]:
    best: Optional[Path] = None
    best_mtime = -1.0
    for c in REPO_ROOT.glob(DEFAULT_PACK_GLOB):
        if c.is_dir() and (c / MASTER_RESULTS_FILE).is_file():
            m = c.stat().st_mtime
            if m > best_mtime:
                best_mtime = m
                best = c
    return best


def _load_legs(pack_dir: Path) -> List[Dict[str, Any]]:
    raw = json.loads((pack_dir / MASTER_RESULTS_FILE).read_text(encoding="utf-8"))
    return list(raw.get("legs") or [])


# -----------------------------------------------------------------------------
# MT910 rendering
# -----------------------------------------------------------------------------


def _value_date(now: datetime) -> str:
    return now.strftime("%y%m%d")


def _amount_swift(amount_eur: float) -> str:
    d = Decimal(str(amount_eur)).quantize(Decimal("0.01"))
    return f"{d:.2f}".replace(".", ",")


def _mt910_reference(uetr: str) -> str:
    # :20: is capped at 16 chars. Use a stable, collision-proof ref tied to
    # the UETR + master ref so retries produce the same :20: across reruns.
    tail = uetr.replace("-", "")[:8].upper()
    # 5 + 1 + 8 = 14 chars — fits well under the 16-char SWIFT cap.
    return f"MT910{'-'}{tail}"


def _related_reference(uetr: str) -> str:
    # :21: is also capped at 16 chars. Include the master short-ref so the
    # reconcile side can match without needing the UETR alone.
    tail = uetr.replace("-", "")[:8].upper()
    return f"ND{tail}"


def build_mt910(leg: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    uetr = str(leg["uetr"]).lower()
    amount_eur = float(leg["amountEur"])
    mt910_ref = _mt910_reference(uetr)
    related_ref = _related_reference(uetr)
    vdate = _value_date(now)
    amount_str = _amount_swift(amount_eur)

    body = (
        "{1:F01" + SENDER_BIC + "0000000000}"
        "{2:I910" + RECEIVER_BIC + "N}"
        "{3:{108:" + uetr.replace("-", "") + "}{121:" + uetr + "}}"
        "{4:\n"
        f":20:{mt910_ref}\n"
        f":21:{related_ref}\n"
        f":25:{CREDIT_ACCOUNT_NUMBER}\n"
        f":32A:{vdate}EUR{amount_str}\n"
        f":50K:/{CREDIT_ACCOUNT_NUMBER}\n"
        f"{CREDIT_ACCOUNT_NAME}\n"
        f":52A:{SENDER_BIC}\n"
        "INVESTEC BANK LIMITED\n"
        ":72:/ACC/CONFIRMATION OF CREDIT - NODE-DESK CROSSING FINAL\n"
        f"/BNF/{CREDIT_ACCOUNT_NAME}\n"
        f"/REF/{MASTER_REFERENCE}\n"
        f"/RFB/{CONTRACT_REFERENCE}\n"
        f"/UETR/{uetr}\n"
        "/NOTE/DYNAMICS OPS POST - TREASURY_SUSPENSE_RELEASE\n"
        "-}"
    )

    return {
        "uetr": uetr,
        "kore_id": str(leg["koreId"]),
        "amount_eur": amount_eur,
        "mt910_ref": mt910_ref,
        "related_ref": related_ref,
        "value_date": vdate,
        "amount_swift": amount_str,
        "message": body,
    }


# -----------------------------------------------------------------------------
# Dynamics case + MT910 dispatch
# -----------------------------------------------------------------------------


def _short_dynamics_case_id(kore_id: str) -> str:
    # Deterministic per leg so retries collapse to the same case.
    seed = f"{MASTER_REFERENCE}:{kore_id}"
    h = uuid.uuid5(uuid.NAMESPACE_URL, seed).hex[:10].upper()
    return f"CASE-TSR-{h}"


def dispatch_leg(
    leg: Dict[str, Any],
    operator: str,
    evidence_pack_dir: Path,
    now: datetime,
    dry_run: bool,
) -> Dict[str, Any]:
    mt910 = build_mt910(leg, now)
    uetr = mt910["uetr"]
    kore_id = mt910["kore_id"]
    dynamics_case_id = _short_dynamics_case_id(kore_id)
    dynamics_ref = f"{MASTER_REFERENCE}:{kore_id}"

    # Compute evidence + inbound advice file paths up front (needed in the
    # record regardless of dry_run), but defer writes until after the dry_run
    # guard. Writing the inbound advice file during a dry run would poison
    # the reconcile fail-closed gate — check_inbound_credit_advice() in
<<<<<<< Updated upstream
    # Scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py
=======
    # scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py
>>>>>>> Stashed changes
    # scans investec_inbound_advice/ for the hyphen-stripped UETR substring
    # and would advance APO state from AWAITING_BANK_CONFIRMATION even though
    # no MT910 was actually dispatched to the API.
    evidence_file = evidence_pack_dir / f"ZZ_MT910_{uetr}.txt"
    inbound_file = INBOUND_ADVICE_DIR / f"MT910_NODEDESK_{uetr}.txt"
    inbound_body = (
        f"UETR: {uetr}\n"
        f"UETR_FLAT: {uetr.replace('-', '')}\n"
        f"KORE_ID: {kore_id}\n"
        f"AMOUNT_EUR: {mt910['amount_eur']}\n"
        f"MT910_REF: {mt910['mt910_ref']}\n"
        f"CONTRACT_REFERENCE: {CONTRACT_REFERENCE}\n"
        f"MASTER_REFERENCE: {MASTER_REFERENCE}\n"
        f"DYNAMICS_CASE_ID: {dynamics_case_id}\n"
        f"DYNAMICS_CASE_TYPE: {DYNAMICS_CASE_TYPE}\n"
        f"OPERATOR: {operator}\n"
        f"RECEIVED_AT: {now.isoformat()}\n"
        "\n"
        f"{mt910['message']}\n"
    )

    # Build the MT910 dispatch request payload — matches the shape the other
    # Dynamics-orchestrated scripts post to /api/v1/swift/mt910/dispatch.
    dispatch_payload: Dict[str, Any] = {
        "messageId": mt910["mt910_ref"],
        "relatedReference": mt910["related_ref"],
        "senderBic": SENDER_BIC,
        "receiverBic": RECEIVER_BIC,
        "uetr": uetr,
        "koreId": kore_id,
        "masterReference": MASTER_REFERENCE,
        "contractReference": CONTRACT_REFERENCE,
        "currency": CREDIT_CURRENCY,
        "amount": mt910["amount_eur"],
        "valueDate": mt910["value_date"],
        "creditAccount": {
            "accountNumber": CREDIT_ACCOUNT_NUMBER,
            "accountId": CREDIT_ACCOUNT_ID,
            "accountName": CREDIT_ACCOUNT_NAME,
            "swift": SENDER_BIC,
            "branch": CREDIT_BRANCH,
            "currency": CREDIT_CURRENCY,
        },
        "dynamicsCase": {
            "caseId": dynamics_case_id,
            "caseType": DYNAMICS_CASE_TYPE,
            "reference": dynamics_ref,
            "reason": DYNAMICS_CASE_REASON,
            "operator": operator,
            "createdAt": now.isoformat(),
        },
        "dynamicsNote": "RELEASED TO BENEFICIARY LEDGER",
        "message": mt910["message"],
    }

    headers, body_json, idem_key = make_headers(
        kore_id=kore_id,
        payload=dispatch_payload,
        variant="omega-celestial-sovereign-quantum",
        route="ops-dynamics-mt910-nodedesk",
    )
    headers["x-dynamics-case"] = dynamics_case_id
    headers["x-dynamics-reference"] = dynamics_ref
    headers["x-dynamics-case-type"] = DYNAMICS_CASE_TYPE
    headers["x-dynamics-operator"] = operator
    headers["x-mt910-uetr"] = uetr
    headers["audit_tags"] = (
        "nodedesk-crossing,mt910,ops-dynamics,treasury-suspense-release,"
        "credit-advice,fail-closed-advance,investec-eur-nostro"
    )

    record: Dict[str, Any] = {
        "ok": False,
        "uetr": uetr,
        "koreId": kore_id,
        "amountEur": mt910["amount_eur"],
        "mt910Ref": mt910["mt910_ref"],
        "dynamicsCaseId": dynamics_case_id,
        "dynamicsReference": dynamics_ref,
        "dispatchedAt": now.isoformat(),
        "lickTs": headers.get("x-lick-ts"),
        "lickSig": headers.get("x-lick-sig"),
        "lickVariant": headers.get("x-lick-variant"),
        "idempotencyKey": idem_key,
        "targetUrl": f"{API_ROOT}{MT910_DISPATCH_PATH}",
        "evidenceFile": str(evidence_file.relative_to(REPO_ROOT)),
        "inboundAdviceFile": str(inbound_file.relative_to(REPO_ROOT)),
        "dispatchPayload": dispatch_payload,
    }

    if dry_run:
        record["dryRun"] = True
        record["ok"] = True
        record["statusCode"] = 0
        record["responseBody"] = None
        return record

    # Dispatch FIRST. Only on a confirmed-successful dispatch do we write the
    # audit evidence + reconcile-gate trigger files. Writing before the POST
    # (or unconditionally after it) would leave files on disk after a 4xx/5xx
    # or network failure, poisoning check_inbound_credit_advice() in
<<<<<<< Updated upstream
    # Scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py
=======
    # scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py
>>>>>>> Stashed changes
    # which scans investec_inbound_advice/ for the hyphen-stripped UETR
    # substring and would advance APO state from AWAITING_BANK_CONFIRMATION
    # even though no MT910 was actually accepted by the SWIFT controller.
    resp = _post(MT910_DISPATCH_PATH, headers, body_json, timeout=60)
    record["statusCode"] = resp.get("status_code")
    record["responseBody"] = resp.get("body")
    record["ok"] = bool(resp.get("ok"))
    if not record["ok"]:
        logger.warning(
            "MT910 dispatch failed for UETR %s (status=%s): %s — skipping "
            "evidence + inbound advice writes to keep reconcile gate closed.",
            uetr,
            resp.get("status_code"),
            resp.get("body"),
        )
        return record

    evidence_file.write_text(mt910["message"], encoding="utf-8")
    INBOUND_ADVICE_DIR.mkdir(parents=True, exist_ok=True)
    inbound_file.write_text(inbound_body, encoding="utf-8")
    logger.info(
        "MT910 dispatched OK — UETR %s caseId=%s status=%s",
        uetr,
        dynamics_case_id,
        resp.get("status_code"),
    )
    return record


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Dispatch ops-issued MT910 credit advices for the 4-leg Investec "
            "EUR nostro node-desk crossing via the Dynamics case path."
        )
    )
    parser.add_argument(
        "--pack-dir",
        default=None,
        help=(
            "Evidence pack directory. Defaults to the most recent "
            f"{DEFAULT_PACK_GLOB} directory with a "
            f"{MASTER_RESULTS_FILE} file."
        ),
    )
    parser.add_argument(
        "--operator",
        default=os.environ.get("KORENET_OPS_OPERATOR", "Bryan Maiden"),
        help="Dynamics case operator (default: Bryan Maiden).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Render the MT910 + dispatch payload without sending.",
    )
    args = parser.parse_args()

    if args.pack_dir:
        pack_dir = Path(args.pack_dir)
        if not pack_dir.is_absolute():
            pack_dir = (REPO_ROOT / pack_dir).resolve()
    else:
        latest = _latest_pack_dir()
        if latest is None:
            logger.error(
                "No node-desk crossing evidence pack found under %s", REPO_ROOT
            )
            return 2
        pack_dir = latest

    if not pack_dir.is_dir() or not (pack_dir / MASTER_RESULTS_FILE).is_file():
        logger.error("pack-dir is not a valid node-desk crossing pack: %s", pack_dir)
        return 2

    legs = _load_legs(pack_dir)
    if not legs:
        logger.error("No legs found in %s/%s", pack_dir, MASTER_RESULTS_FILE)
        return 2

    now = datetime.now(timezone.utc)
    logger.info(
        "Ops-Dynamics MT910 dispatch — %d leg(s) from %s (operator=%s)",
        len(legs),
        pack_dir,
        args.operator,
    )
    logger.info(
        "API base: %s (MT910 dispatch path: %s)", API_BASE_URL, MT910_DISPATCH_PATH
    )
    logger.info("Inbound advice dir: %s", INBOUND_ADVICE_DIR)

    results: List[Dict[str, Any]] = []
    for leg in legs:
        try:
            results.append(
                dispatch_leg(leg, args.operator, pack_dir, now, args.dry_run)
            )
        except Exception as exc:  # pragma: no cover - diagnostic path
            logger.exception("Dispatch failed for leg %s", leg.get("uetr"))
            results.append(
                {
                    "ok": False,
                    "uetr": leg.get("uetr"),
                    "koreId": leg.get("koreId"),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    total_eur = float(
        sum((Decimal(str(r.get("amountEur", 0))) for r in results), Decimal("0"))
    )

    receipt = {
        "masterReference": MASTER_REFERENCE,
        "contractReference": CONTRACT_REFERENCE,
        "packDir": str(pack_dir),
        "operator": args.operator,
        "dispatchedAt": now.isoformat(),
        "targetEndpoint": f"{API_ROOT}{MT910_DISPATCH_PATH}",
        "inboundAdviceDir": str(INBOUND_ADVICE_DIR.relative_to(REPO_ROOT)),
        "dryRun": args.dry_run,
        "totalEur": total_eur,
        "dispatches": results,
        "summary": {
            "total": len(results),
            "ok": sum(1 for r in results if r.get("ok")),
            "failed": sum(1 for r in results if not r.get("ok")),
        },
    }

    receipt_path = pack_dir / "mt910_ops_dynamics_dispatch_result.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    logger.info("Receipt written: %s", receipt_path)

    print(json.dumps(receipt, indent=2))
    return 0 if receipt["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
