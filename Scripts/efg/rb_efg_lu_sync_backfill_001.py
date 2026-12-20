#!/usr/bin/env python3
"""EFG LU vault/beneficiary ledger registration, mesh resync and backfill.

RB-EFG-LU-SYNC-BACKFILL-001 — registers the EFG LU vault shell and the
beneficiary linkage account in the canonical MSSQL ledger model
(ledger.accounts), then emits the ledger-mesh resync plan so the
INSTRUCTION_RECORDED state for this instruction can propagate to all sync
targets once RB-EFG-LU-SWIFT-SUBMIT-001 produces it.

ZERO_BALANCE_INVARIANT: this unit registers accounts with balance 0 only.
It never posts a balance — a backfilled balance would be a fabricated claim
of bank-side funds. Registration is bookkeeping, not funding evidence.

Fail-closed:
- execute=false (default) reads and emits the plan only — no writes
- execute=true requires the exact confirmation phrase via
  EFG_LU_CONFIRM_PHRASE plus --execute
- all writes are idempotent (NOT EXISTS dedupe)
- a non-zero balance attempt aborts and reports a policy violation
- KIP resync (optional, --kip-resync) POSTs /api/v1/kip/resync and requires
  JWT + LICK env credentials; absence fails closed
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RUNBOOK_ID = "RB-EFG-LU-SYNC-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

VAULT_ID = "VAULT-EFGBLULL"
VAULT_ACCOUNT_CODE = "VAULT-EFGBLULL"
VAULT_ACCOUNT_NAME = "EFG Bank (Luxembourg) S.A. — beneficiary vault"
VAULT_CURRENCY = "EUR"
BENEFICIARY_ID = "BEN-EFG-902441002004"
BENEFICIARY_LINK_CODE = "BEN-EFG-902441002004"
BENEFICIARY_LINK_NAME = "BHIVARE DIPAK JAYSING — EFG LU linkage (UNVERIFIED)"

SYNC_TARGETS = [
    "ULL",
    "UBL",
    "CoreLedger",
    "KoreLedger",
    "BeneficiaryLedger",
    "ComplianceLedger",
]

INSERT_ACCOUNT_SQL = r"""
INSERT INTO [ledger].[accounts] (
    [account_code], [account_name], [purpose], [currency],
    [kore_id], [beneficial_owner], [is_active], [opened_at]
) SELECT ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[accounts] a
                    WHERE a.[account_code] = ?)
"""

CHECK_ACCOUNT_SQL = (
    "SELECT [account_code], [currency], [is_active]"
    " FROM [ledger].[accounts] WHERE [account_code] = ?"
)


def correlation_id() -> str:
    return os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())


def emit(status: str, cid: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "efg.lu.sync.backfill",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": cid,
                "causationId": cid,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "mutatesLedger": True,
                "dataAuthority": "mssql-azure-sql",
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(cid: str, reason: str, **extra: Any) -> None:
    emit("FAILED", cid, reason, **extra)
    raise SystemExit(1)


def registration_plan(kore_id: str, uetr: str, fingerprint: str) -> List[Dict]:
    """The rows this unit intends to register. All balances are zero."""
    return [
        {
            "account_code": VAULT_ACCOUNT_CODE,
            "account_name": VAULT_ACCOUNT_NAME,
            "purpose": "VAULT",
            "currency": VAULT_CURRENCY,
            "kore_id": kore_id,
            "beneficial_owner": BENEFICIARY_ID,
            "is_active": 1,
            "balance": "0",
        },
        {
            "account_code": BENEFICIARY_LINK_CODE,
            "account_name": BENEFICIARY_LINK_NAME,
            "purpose": "BEN_LINK",
            "currency": VAULT_CURRENCY,
            "kore_id": kore_id,
            "beneficial_owner": BENEFICIARY_ID,
            # Inactive until bank-side verification completes — registration
            # records the relationship; activation follows evidence.
            "is_active": 0,
            "balance": "0",
        },
    ]


def assert_zero_invariant(plan: List[Dict], cid: str) -> None:
    for row in plan:
        if row.get("balance") not in ("0", 0, None):
            fail(
                cid,
                "ZERO_BALANCE_INVARIANT violated",
                offendingRow=row["account_code"],
                attemptedBalance=row.get("balance"),
            )


def kip_resync(kore_id: str, uetr: str, cid: str) -> Dict:
    """POST /api/v1/kip/resync for the registration koreId. Credential-gated."""
    api = os.environ.get("KORENET_API_URL", "").rstrip("/")
    token = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER")
    if not api or not token:
        fail(
            cid,
            "KIP resync refused: KORENET_API_URL and a bearer token are "
            "required; neither is set",
        )
    import requests

    resp = requests.post(
        f"{api}/api/v1/kip/resync",
        json={"koreId": kore_id, "uetr": uetr, "scope": "registration"},
        headers={"Authorization": f"Bearer {token}", "X-Correlation-Id": cid},
        timeout=30,
    )
    return {
        "httpStatus": resp.status_code,
        "endpoint": f"{api}/api/v1/kip/resync",
        "responsePreview": resp.text[:300],
    }


def main() -> int:
    # Executor dispatch supplies KORENET_* env rather than argv; synthesize
    # argv from KORENET_RUNBOOK_PARAMETERS so the same script serves both
    # the operator CLI and the governed executor path.
    env_args: List[str] = []
    try:
        env_params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        env_params = {}
    if env_params:
        if env_params.get("koreId"):
            env_args += ["--kore-id", str(env_params["koreId"])]
        if env_params.get("uetr"):
            env_args += ["--uetr", str(env_params["uetr"])]
        if env_params.get("instructionFingerprint"):
            env_args += [
                "--instruction-fingerprint",
                str(env_params["instructionFingerprint"]),
            ]
        if env_params.get("execute") is True:
            env_args.append("--execute")
        if env_params.get("kipResync") is True:
            env_args.append("--kip-resync")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kore-id", required=True)
    parser.add_argument("--uetr", required=True)
    parser.add_argument("--instruction-fingerprint", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--kip-resync", action="store_true")
    args = parser.parse_args(env_args + sys.argv[1:])

    cid = correlation_id()
    plan = registration_plan(args.kore_id, args.uetr, args.instruction_fingerprint)
    assert_zero_invariant(plan, cid)

    sync_plan = [
        {
            "target": t,
            "state": "REGISTRATION_RECORDED",
            "koreId": args.kore_id,
            "uetr": args.uetr,
            "instructionFingerprint": args.instruction_fingerprint,
        }
        for t in SYNC_TARGETS
    ]

    if not args.execute:
        emit(
            "PLAN",
            cid,
            "execute=false — registration plan only, no writes",
            accountsToRegister=[r["account_code"] for r in plan],
            syncTargets=sync_plan,
            evidenceDir=str(EVIDENCE_DIR),
        )
        return 0

    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE") or os.environ.get(
        "EFG_LU_CONFIRM_PHRASE", ""
    )
    if phrase != EXPECTED_PHRASE:
        fail(
            cid,
            "confirmation phrase absent or incorrect — writes refused",
            expectedFormat=EXPECTED_PHRASE,
        )

    sys.path.insert(
        0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "")
    )
    try:
        import korenet_mssql
    except ImportError:
        fail(cid, "Scripts/korenet_mssql.py not resolvable")

    written: List[str] = []
    skipped: List[str] = []
    try:
        conn = korenet_mssql.connect(autocommit=False)
    except SystemExit as exc:
        fail(cid, "no MSSQL connection resolvable", detail=str(exc))

    with conn:
        cur = conn.cursor()
        for row in plan:
            existing = cur.execute(CHECK_ACCOUNT_SQL, row["account_code"]).fetchone()
            if existing:
                skipped.append(row["account_code"])
                continue
            cur.execute(
                INSERT_ACCOUNT_SQL,
                row["account_code"],
                row["account_name"],
                row["purpose"],
                row["currency"],
                row["kore_id"],
                row["beneficial_owner"],
                row["is_active"],
                row["account_code"],
            )
            written.append(row["account_code"])
        conn.commit()

    emit(
        "EXECUTED",
        cid,
        "zero-balance registration complete",
        rowsWritten=written,
        rowsSkippedIdempotent=skipped,
        syncTargetsEmitted=[t["target"] for t in sync_plan],
    )

    if args.kip_resync:
        result = kip_resync(args.kore_id, args.uetr, cid)
        emit("RESYNC_RESULT", cid, "kip resync submitted", **result)

    return 0


if __name__ == "__main__":
    sys.exit(main())
