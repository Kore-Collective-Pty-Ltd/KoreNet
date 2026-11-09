#!/usr/bin/env python3
"""Annotate canonical_payment rows with recorded dual-approval evidence.

For each of the 6 ZAR/USD batch instructions, merges a `dualApproval` block
into metadata_json linking the row to the approval request created via
/api/v1/approvals/for-payment and the reply-email provenance. Does NOT touch
risk_flags, finality_state, or any posting column — the requirement marker
stays; this records that the requirement is satisfied on record.

Attestation basis: reply emails 2026-10-07 — Zaheer Sheikh (treasury/CFO)
10:57:53Z and Guy Vandal (legal) 11:00:42Z approving all 6 instructions.

Idempotent: skips rows already carrying a matching approvalRequestId.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVIDENCE = REPO / "deployments/sovereign_evidence/signoffs" \
    / "ZAR-7777777-77-BATCH-20261007" / "RB-ZAR-BATCH-DUAL-SIGNOFF-001.json"


def _normalize_dsn(raw: str) -> str:
    if ";" not in raw:
        return raw
    m = {"host": "host", "server": "host", "port": "port",
         "database": "dbname", "username": "user", "user id": "user",
         "userid": "user", "password": "password", "pwd": "password",
         "ssl mode": "sslmode", "sslmode": "sslmode",
         "trust server certificate": "trust_server_certificate"}
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        k = k.strip().lower()
        if k in m and v.strip():
            parts[m[k]] = v.strip()
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()
    q = lambda v: "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return " ".join(f"{k}={q(v)}" for k, v in parts.items())


def main() -> int:
    execute = "--execute" in sys.argv
    dsn = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING") or _sql_connstr_opt("SQL_CONNECTION_STRING")
    if not dsn:
        print("KORENET_SQL_CONNECTION_STRING required", file=sys.stderr)
        return 1
    if not EVIDENCE.exists():
        print(f"evidence file missing: {EVIDENCE}", file=sys.stderr)
        return 1

    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    approvals = {e["uetr"]: e["requestId"] for e in evidence["legs"]
                 if e.get("requestId")}
    print(json.dumps({"evidenceLegs": len(approvals), "execute": execute}))
    if not execute:
        return 0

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

    recorded_at = datetime.now(timezone.utc).isoformat()
    conn = _sql_connect(_normalize_dsn(dsn))
    updated, skipped, missing = 0, 0, []
    try:
        with conn.dict_cursor() as cur:
            for uetr, request_id in approvals.items():
                cur.execute(
                    "SELECT id, kore_id, metadata_json "
                    "FROM railsync.canonical_payment WHERE uetr=?", (uetr,))
                row = cur.fetchone()
                if not row:
                    missing.append(uetr)
                    continue
                meta = row["metadata_json"] or {}
                if isinstance(meta, str):
                    meta = json.loads(meta)
                existing = (meta.get("dualApproval") or {}).get("approvalRequestId")
                if existing == request_id:
                    skipped += 1
                    continue
                meta["dualApproval"] = {
                    "status": "APPROVED_FOR_RELEASE",
                    "approvalRequestId": request_id,
                    "quorum": "2-of-2",
                    "approvers": [
                        {"email": "zaheer@korenet.cloud",
                         "role": "treasury_primary",
                         "channel": "reply-email",
                         "receivedAt": "2026-10-07T10:57:53Z",
                         "messageRef": "AAnm6gVRAAA"},
                        {"email": "guy@korenet.cloud",
                         "role": "legal_primary",
                         "channel": "reply-email",
                         "receivedAt": "2026-10-07T11:00:42Z",
                         "messageRef": "AAnm6gVSAAA"},
                    ],
                    "attestationBasis": evidence["attestationBasis"],
                    "signoffRunbookId": evidence["runbookId"],
                    "recordedAtUtc": recorded_at,
                }
                cur.execute(
                    "UPDATE railsync.canonical_payment "
                    "SET metadata_json=?, updated_at=SYSUTCDATETIME() "
                    "WHERE id=?",
                    (json.dumps(meta), row["id"]))
                updated += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print(json.dumps({"updated": updated, "skipped": skipped,
                      "missing": missing}, indent=2))
    return 0 if not missing else 2


if __name__ == "__main__":
    sys.exit(main())
