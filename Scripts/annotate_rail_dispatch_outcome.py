#!/usr/bin/env python3
"""Annotate fabric.TreasuryTransfers with the RB-ZAR-BATCH-RAIL-DISPATCH-001
outcome — dispatch attempted via rail dispatcher, all rails failed closed at
the bank boundary. bankInstructionSent stays FALSE; MovementStatus stays
PENDING_APPROVAL. Evidence-only update; no state transition.
"""
import base64
import json
import os
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

NS = "default"
SECRET = "korenet-sql-connection"
KEY = "ConnectionStrings__FabricSqlDb"
RUNBOOK = "RB-ZAR-BATCH-RAIL-DISPATCH-001"

OUTCOMES = {
    "6f382472-a59b-4f0a-8f7d-7a51fced4620": ("IVESZAJJXXX", "IVS-3B872AAE7E7146FB"),
    "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f": ("IVESZAJJXXX", "IVS-BDB3563F665A4276"),
    "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a": ("IVESZAJJXXX", "IVS-50792B754DF94834"),
    "efa7b375-6df1-4940-a131-68883872fb75": ("IVESZAJJXXX", "IVS-C82759DAFEAB4EDF"),
    "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b": ("SBZAZAJJ", None),
    "0837c361-fed7-40bb-b62a-a073765979ac": ("CITIUS33", None),
}

RAIL_FAILURE = {
    "IVESZAJJXXX": "bank rejected POST /za/pb/v1/payments/beneficiary (HTTP 404 — "
    "endpoint does not exist); provisioned creds are personal-profile "
    "(Mr FD Hawman) and cannot see nostro 50023258486",
    "SBZAZAJJ": "configured auth/api host dead in DNS (NXDOMAIN, probed "
    "2026-09-22); no reachable OAuth endpoint on the .com mirror — connector "
    "AUTH_FAILED",
    "CITIUS33": "api.citi.com/oauth2/token Akamai 503 with mTLS presented — "
    "KoreNet cert not Citi-enrolled — connector AUTH_FAILED",
}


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
            "-o",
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
    _tb = tok.encode("utf-16-le")
    attrs = {1256: struct.pack("<i", len(_tb)) + _tb}
    return pyodbc.connect(conn_string(), attrs_before=attrs, timeout=15)


def main() -> int:
    conn = connect()
    now = datetime.now(timezone.utc).isoformat()
    updated = 0
    with conn.cursor() as cur:
        require_autonomy(cur, "annotate_rail_dispatch_outcome", dialect="mssql")
        for uetr, (bic, rail_pid) in OUTCOMES.items():
            cur.execute(
                "SELECT Metadata FROM fabric.TreasuryTransfers WHERE TransferId=?", uetr
            )
            row = cur.fetchone()
            if not row:
                print(f"MISSING {uetr}")
                continue
            meta = json.loads(row[0]) if row[0] else {}
            meta.setdefault("railDispatch", {})
            meta["railDispatch"] = {
                "runbookId": RUNBOOK,
                "attemptedAt": now,
                "executionSurface": "bank-agent pod egress (in-cluster)",
                "senderBic": bic,
                "connectorRailPaymentId": rail_pid,
                "submitted": False,
                "bankInstructionSent": False,
                "failure": RAIL_FAILURE[bic],
            }
            cur.execute(
                "UPDATE fabric.TreasuryTransfers SET Metadata=? " "WHERE TransferId=?",
                json.dumps(meta),
                uetr,
            )
            updated += 1
    conn.commit()
    print(f"annotated {updated} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
