#!/usr/bin/env python3
"""Register the 6 approved ZAR/USD batch instructions into the settlement
pipeline: universal-settlement (fabric.TreasuryTransfers) correlation rows
for LEDGER_SYNC -> USETTLE -> RTN -> QGM_ANCHOR evidence flow.

Each row is keyed TransferId = UETR — the strongest identifier the RTN
callback resolves (InstructionId -> KoreId -> EndToEndId -> Uetr, all via
primary-key lookup).

Safety:
  * MovementStatus = PENDING_APPROVAL — orchestrator never claims it; only
    an explicit VectorZulu authorization + runbook gate can release it.
    The approval itself is on record (APPROVED_FOR_RELEASE, 2-of-2 quorum);
    ProviderReference carries the approval request id.
  * Status = PENDING — nothing here marks any leg dispatched or settled.
  * Idempotent: skips legs whose TransferId already exists.
  * The MLG/Fedwire leg keeps its bank-side blocker in metadata
    (beneficiaryCollisionUnresolved / placementBlockedUntil) — this
    registration does NOT clear that blocker.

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

REPO = Path(__file__).resolve().parent.parent
EVIDENCE = (
    REPO
    / "deployments/sovereign_evidence/signoffs"
    / "ZAR-7777777-77-BATCH-20261007"
    / "RB-ZAR-BATCH-DUAL-SIGNOFF-001.json"
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

NS = "default"
SECRET = "korenet-sql-connection"
KEY = "KORENET_SQL_CONNECTION_STRING"

LEGS = [
    {
        "uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
        "kore_id": "MAIDEN-BRYAN",
        "payment_id": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
        "amount": 7777777.77,
        "currency": "ZAR",
        "from_vault": "kcsa_vault",
        "to_recipient": "BEN-FNB-63143136273",
        "method": "SAMOS_RTGS",
        "destination": "FNB acct 63143136273 (FIRNZAJJ) via SAMOS RTGS at SARB",
        "rtn_node": "bank-fnb-southafricanorth",
        "runbook": "RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001",
    },
    {
        "uetr": "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
        "kore_id": "KORE-CHAIN-PTY-LTD",
        "payment_id": "0bd6dc27-03b4-45f0-8236-e55757a8a5f8",
        "amount": 7777777.77,
        "currency": "ZAR",
        "from_vault": "kcsa_vault",
        "to_recipient": "BEN-FNB-63193784006",
        "method": "SAMOS_RTGS",
        "destination": "FNB acct 63193784006 (FIRNZAJJ) via SAMOS RTGS at SARB",
        "rtn_node": "bank-fnb-southafricanorth",
        "runbook": "RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001",
    },
    {
        "uetr": "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b",
        "kore_id": "BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001",
        "payment_id": "20fcca0b-3b4a-4c8f-925a-0252586febb9",
        "amount": 7777777.77,
        "currency": "ZAR",
        "from_vault": "kcsa_vault",
        "to_recipient": "BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001",
        "method": "SWIFT_MT103_MT202COV",
        "destination": "DELTA RESORTS Bank of Ceylon Male acct 6320339633 (BCEYMVMV)",
        "rtn_node": None,
        "rtn_gap": "no RTN exists for BCEYMVMV — evidence via camt.054/MT910 or "
        "manual bank ack (stack: LEDGER_SYNC->USETTLE->QGM_ANCHOR)",
        "runbook": "RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001",
    },
    {
        "uetr": "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
        "kore_id": "RANA-BHAVIR",
        "payment_id": "204a1716-673e-4c64-aaa8-41053560e4f8",
        "amount": 7777777.77,
        "currency": "ZAR",
        "from_vault": "kcsa_vault",
        "to_recipient": "BEN-FNB-62517810546",
        "method": "SAMOS_RTGS",
        "destination": "RMB Private Bank acct 62517810546 (FIRNZAJJ) via SAMOS",
        "rtn_node": "bank-fnb-southafricanorth",
        "runbook": "RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001",
    },
    {
        "uetr": "efa7b375-6df1-4940-a131-68883872fb75",
        "kore_id": "KORE-COLLECTIVE-PTY-LTD",
        "payment_id": "c59e1e47-05a6-4ae9-b241-e92ae222ecd7",
        "amount": 7777777.77,
        "currency": "ZAR",
        "from_vault": "kcsa_vault",
        "to_recipient": "LINK-FNB-KORE-COLLECTIVE-63193789155",
        "method": "SAMOS_RTGS",
        "destination": "FNB acct 63193789155 (FIRNZAJJ) via SAMOS RTGS",
        "rtn_node": "bank-fnb-southafricanorth",
        "runbook": "RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001",
    },
    {
        "uetr": "0837c361-fed7-40bb-b62a-a073765979ac",
        "kore_id": "BEN-BOFA-138135116634",
        "payment_id": "f60f7314-6a15-4b00-9d5c-769b43a9f718",
        "amount": 7777777.77,
        "currency": "USD",
        "from_vault": "SOV-CITIUS33-USD-TREASURY",
        "to_recipient": "BEN-BOFA-138135116634",
        "method": "FEDWIRE",
        "destination": "Media Law Group IOLTA acct 138135116634 via Citi wire desk",
        "rtn_node": None,
        "rtn_gap": "Fedwire leg — evidence via IMAD reference + debit/credit "
        "advice; no RTN node registered",
        "blockers": [
            "beneficiaryCollisionUnresolved",
            "placementBlockedUntil: bank-confirms-holder-of-138135116634",
        ],
        "runbook": "RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001",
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


def main() -> int:
    execute = "--execute" in sys.argv
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    approvals = {e["uetr"]: e["requestId"] for e in evidence["legs"]}
    print(json.dumps({"legs": len(LEGS), "execute": execute}))
    if not execute:
        return 0

    corr = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    conn = connect()
    inserted, skipped = [], []
    try:
        cur = conn.cursor()
        # The INSERT below writes a financial table; the write may only proceed
        # while the autonomy latch is ARMED, read on the same connection.
        require_autonomy(cur, "register_zar_batch_usetrtn_pipeline", dialect="mssql")
        for leg in LEGS:
            cur.execute(
                "SELECT 1 FROM fabric.TreasuryTransfers WHERE TransferId=?", leg["uetr"]
            )
            if cur.fetchone():
                skipped.append(leg["kore_id"])
                continue
            meta = {
                "canonicalPaymentId": leg["payment_id"],
                "koreId": leg["kore_id"],
                "uetr": leg["uetr"],
                "runbookId": leg["runbook"],
                "signoffRunbookId": "RB-ZAR-BATCH-DUAL-SIGNOFF-001",
                "approvalRequestId": approvals.get(leg["uetr"]),
                "dualApproval": "APPROVED_FOR_RELEASE (2-of-2, reply-email "
                "2026-10-07 — see approval store)",
                "placementMode": "manual-operator-at-bank",
                "settlementStack": (
                    "LEDGER_SYNC->USETTLE->QGM_ANCHOR"
                    if not leg["rtn_node"]
                    else "LEDGER_SYNC->USETTLE->RTN->QGM_ANCHOR"
                ),
                "rtnNode": leg["rtn_node"],
                "registrationCorrelationId": corr,
            }
            if leg.get("rtn_gap"):
                meta["rtnGap"] = leg["rtn_gap"]
            if leg.get("blockers"):
                meta["blockers"] = leg["blockers"]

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
                leg["amount"],
                leg["currency"],
                "MANUAL_BANK_PLACEMENT",
                "PENDING",
                "MANUAL_OPERATOR",
                leg["method"],
                leg["destination"],
                json.dumps(meta),
                approvals.get(leg["uetr"]),
                leg["uetr"],
                now,
                "RB-ZAR-BATCH-DUAL-SIGNOFF-001",
                0,
                "PENDING_APPROVAL",
            )
            inserted.append(leg["kore_id"])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print(
        json.dumps(
            {"inserted": inserted, "skipped": skipped, "correlationId": corr}, indent=2
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
