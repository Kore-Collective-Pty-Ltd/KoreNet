#!/usr/bin/env python3
"""Annotate railsync.canonical_payment with the RB-ZAR-BATCH-RAIL-DISPATCH-001
outcome — mirrors the fabric.TreasuryTransfers annotation so both ledgers
carry the same honest dispatch state. bankInstructionSent stays FALSE;
finality_state stays INSTRUCTION_RECORDED. Evidence-only.
"""
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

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


def _normalize_dsn(raw: str) -> str:
    if ";" not in raw:
        return raw
    m = {
        "host": "host",
        "server": "host",
        "port": "port",
        "database": "dbname",
        "username": "user",
        "user id": "user",
        "userid": "user",
        "password": "password",
        "pwd": "password",
        "ssl mode": "sslmode",
        "sslmode": "sslmode",
        "trust server certificate": "trust_server_certificate",
    }
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        if k.strip().lower() in m and v.strip():
            parts[m[k.strip().lower()]] = v.strip()
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()
    q = lambda v: "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return " ".join(f"{k}={q(v)}" for k, v in parts.items())


def main() -> int:
    dsn = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
    if not dsn:
        b64 = subprocess.run(
            [
                "kubectl",
                "--context",
                "akskoreneet",
                "-n",
                "default",
                "get",
                "secret",
                "korenet-secrets",
                "-o",
                "jsonpath={.data.KORENET_SQL_CONNECTION_STRING}",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        dsn = base64.b64decode(b64).decode()
    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    conn = _sql_connect(_normalize_dsn(dsn))
    now = datetime.now(timezone.utc).isoformat()
    updated = 0
    with conn:
        with conn.dict_cursor() as cur:
            for uetr, (bic, rail_pid) in OUTCOMES.items():
                cur.execute(
                    "SELECT metadata_json FROM railsync.canonical_payment "
                    "WHERE uetr=?",
                    (uetr,),
                )
                row = cur.fetchone()
                if not row:
                    print(f"MISSING {uetr}")
                    continue
                meta = row["metadata_json"] or {}
                if isinstance(meta, str):
                    meta = json.loads(meta)
                meta["bankInstructionSent"] = False
                meta["railDispatch"] = {
                    "runbookId": RUNBOOK,
                    "attemptedAt": now,
                    "executionSurface": "bank-agent pod egress (in-cluster)",
                    "senderBic": bic,
                    "connectorRailPaymentId": rail_pid,
                    "submitted": False,
                    "failure": RAIL_FAILURE[bic],
                }
                cur.execute(
                    "UPDATE railsync.canonical_payment "
                    "SET metadata_json=?, updated_at=SYSUTCDATETIME() WHERE uetr=?",
                    (json.dumps(meta), uetr),
                )
                updated += 1
    print(f"annotated {updated} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
