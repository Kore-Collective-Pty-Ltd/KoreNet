#!/usr/bin/env python3
"""Resync/backfill for the 3-leg disbursement pack into the settlement
pipeline: universal-settlement (fabric.TreasuryTransfers) correlation rows
for LEDGER_SYNC -> USETTLE -> RTN -> QGM_ANCHOR evidence flow.

Legs (2026-10-09 owner directive — leg 1 Standard Bank treasury, legs 2+3
Investec nostro):

  leg 1  RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001
         STANDBANK_ZAR_CORRIDOR / 421058796 -> SBSA 10277185279 (SBZAZAJJ)
  leg 2  RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001
         kcsa_vault / 50023258486 -> Capitec 1560706447 (CABLZAJJ)
  leg 3  RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001
         kcsa_vault / 50023258486 -> FNB 63143136273 (FIRNZAJJ)

Leg 3 is already registered by the ZAR batch run
(RB-ZAR-BATCH-DUAL-SIGNOFF-001, TransferId 6f382472-...) — this script treats
it as a resync check: reports the existing row, does not duplicate it.

Legs 1+2 do not have signoff-minted UETRs. Their UETR is the approval
envelope correlationId, which only exists once the sealed-register handler
has run. This script therefore reads the handlers' sealed evidence JSONs
(deployments/sovereign_evidence/{RUNBOOK}-{uetr12}.json) and backfills a
TreasuryTransfers row per recorded instruction. No evidence file -> no row:
fail closed, nothing is invented.

Safety:
  * MovementStatus = PENDING_APPROVAL — orchestrator never claims it; only
    an explicit VectorZulu authorization + runbook gate can release it.
  * Status = PENDING — nothing here marks any leg dispatched or settled.
  * Idempotent: skips legs whose TransferId already exists.
  * ackStage PRE_ACK until a bank-issued ack lands on
    rail_sync_ledger.last_ack_at; ack is never assumed or minted locally.

Modes:
  (default)   dry run — report what would be inserted / already in sync
  --execute   perform the inserts

Requires: kubectl access to akskoreneet (korenet-sql-connection secret) and
a usable Azure AD token (DefaultAzureCredential) for the SQL endpoint.
"""
from __future__ import annotations

import base64
import json
import struct
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = REPO / "deployments" / "sovereign_evidence"

NS = "default"
SECRET = "korenet-sql-connection"
KEY = "KORENET_SQL_CONNECTION_STRING"

LEGS = [
    {
        "runbook": "RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001",
        "kore_id": "MAIDEN-BRYAN",
        "from_vault": "STANDBANK_ZAR_CORRIDOR",
        "to_recipient": "BEN-SBZA-10277185279",
        "method": "SAMOS_RTGS",
        "destination": "SBSA acct 10277185279 (SBZAZAJJ) via SAMOS RTGS",
        "rtn_node": "bank-standard-bank-southafricanorth",
        "mesh_relay": "korenet.bank-rail.standardbank.production.southafricanorth",
        "registered_uetr": None,
    },
    {
        "runbook": "RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001",
        "kore_id": "KORE-ENT-058F062B-0E5A",
        "from_vault": "kcsa_vault",
        "to_recipient": "SOV-CABLZAJJ-1560706447",
        "method": "SAMOS_RTGS",
        "destination": "Capitec acct 1560706447 (CABLZAJJ) via SAMOS RTGS",
        "rtn_node": "bank-capitec-southafricanorth",
        "mesh_relay": "korenet.bank-rail.capitec.production.southafricanorth",
        "registered_uetr": None,
    },
    {
        # Already registered by RB-ZAR-BATCH-DUAL-SIGNOFF-001 — resync check only.
        "runbook": "RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001",
        "kore_id": "MAIDEN-BRYAN",
        "from_vault": "kcsa_vault",
        "to_recipient": "BEN-FNB-63143136273",
        "method": "SAMOS_RTGS",
        "destination": "FNB acct 63143136273 (FIRNZAJJ) via SAMOS RTGS at SARB",
        "rtn_node": "bank-fnb-southafricanorth",
        "mesh_relay": "korenet.bank-rail.fnb.production.southafricanorth",
        "registered_uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
        "registered_payment_id": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
    },
]


def conn_string() -> str:
    b64 = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            NS,
            "get",
            "secret",
            SECRET,
            f"-o",
            f"jsonpath={{.data.{KEY}}}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    raw = base64.b64decode(b64).decode()
    out = []
    for seg in raw.split(";"):
        if not seg.strip():
            continue
        k = seg.split("=", 1)[0].strip().lower()
        if k == "authentication":
            continue
        if k == "encrypt":
            seg = "Encrypt=yes"
        if k == "trustservercertificate":
            seg = "TrustServerCertificate=no"
        out.append(seg)
    return "DRIVER={ODBC Driver 17 for SQL Server};" + ";".join(out).replace(
        "Server=tcp:", "Server="
    )


def connect():
    import pyodbc
    from azure.identity import DefaultAzureCredential

    tok = (
        DefaultAzureCredential()
        .get_token("https://database.windows.net/.default")
        .token
    )
    attrs = {1256: struct.pack("=i", len(tok) * 2) + tok.encode("utf-16-le")}
    return pyodbc.connect(conn_string(), attrs_before=attrs, timeout=15)


def find_evidence(runbook: str) -> dict | None:
    """Locate the sealed evidence JSON for a runbook's recorded instruction."""
    for f in sorted(EVIDENCE_DIR.glob(f"{runbook}-*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("runbookId") == runbook and doc.get("uetr"):
            return doc
    return None


def main() -> int:
    execute = "--execute" in sys.argv
    corr = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    plan = []
    for leg in LEGS:
        uetr = leg["registered_uetr"]
        payment_id = leg.get("registered_payment_id")
        ev = None
        if not uetr:
            ev = find_evidence(leg["runbook"])
            if ev:
                uetr = ev["uetr"]
                payment_id = ev.get("canonicalPaymentId")
        plan.append(
            {**leg, "uetr": uetr, "payment_id": payment_id, "evidence": bool(ev)}
        )

    print(
        json.dumps(
            {
                "dryRun": not execute,
                "correlationId": corr,
                "legs": [
                    {
                        "runbook": p["runbook"],
                        "uetr": p["uetr"],
                        "evidenceSealed": p["evidence"],
                    }
                    for p in plan
                ],
            },
            indent=2,
        )
    )
    if not execute:
        return 0

    conn = connect()
    inserted, skipped, missing = [], [], []
    try:
        cur = conn.cursor()
        require_autonomy(cur, "register_trio_usetrtn_backfill", dialect="mssql")
        for leg in plan:
            if not leg["uetr"]:
                missing.append(leg["runbook"])
                continue
            cur.execute(
                "SELECT 1 FROM fabric.TreasuryTransfers WHERE TransferId=?", leg["uetr"]
            )
            if cur.fetchone():
                skipped.append(leg["runbook"])
                continue
            meta = {
                "canonicalPaymentId": leg["payment_id"],
                "koreId": leg["kore_id"],
                "uetr": leg["uetr"],
                "runbookId": leg["runbook"],
                "placementMode": "manual-operator-at-bank",
                "ackStage": "PRE_ACK",
                "ackRecordedAt": "rail_sync_ledger.last_ack_at",
                "settlementStack": "LEDGER_SYNC->USETTLE->RTN->QGM_ANCHOR",
                "rtnNode": leg["rtn_node"],
                "meshRelay": leg["mesh_relay"],
                "registrationCorrelationId": corr,
                "backfilled": True,
            }
            cur.execute(
                """INSERT INTO fabric.TreasuryTransfers
                   (TransferId, FromVaultId, ToRecipientCode, Amount, Currency,
                    TransferType, Status, Provider, Method, DestinationDetails,
                    Metadata, ProviderReference, Uetr, CreatedAt, InitiatedBy,
                    AttemptCount, MovementStatus)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                leg["uetr"],
                leg["from_vault"],
                leg["to_recipient"],
                7777777.77,
                "ZAR",
                "MANUAL_BANK_PLACEMENT",
                "PENDING",
                "MANUAL_OPERATOR",
                leg["method"],
                leg["destination"],
                json.dumps(meta),
                leg["runbook"],
                leg["uetr"],
                now,
                leg["runbook"],
                0,
                "PENDING_APPROVAL",
            )
            inserted.append(leg["runbook"])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print(
        json.dumps(
            {
                "inserted": inserted,
                "alreadyRegistered": skipped,
                "awaitingInstructionRecord": missing,
                "correlationId": corr,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
