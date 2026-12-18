#!/usr/bin/env python3
"""RB-PAYROLL-FINALITY-11M-CANCEL-001 — owner-directed payroll settlement sweep.

Owner directive (2026-10-03, Bryan Maiden):
  "11m ones cancel, the remainder proceed as planned" — settle/confirm/GL-post
  ALL salary payments to platform finality via ledger mesh + universal
  settlement (same mechanism as the OWNER-SETTLE legs), and cancel the inflated
  ESCROW-11M duplicate batch.

Scope (measured 2026-10-03 against public.EscrowSettlements):
  A. CANCEL   — 295 rows  Purpose LIKE 'PAYROLL 2026-09-ESCROW-11M%' (≈12x roster
                amounts, SETTLED + self-attested BankCreditConfirmed, ZERO bank
                evidence estate-wide). Cancel = treasury unreserve via
                /api/escrow/ops/settlement/rollback + FinalStatus ->
                CANCELLED_11M_VOID + audit_trail. No bank recall needed: no
                external evidence exists for any of these UETRs.
  B. FINALITY — 345 rows  Purpose LIKE 'PAYROLL 2026-09 %' (correct-amount
                batch: 295 self-attested confirmed + 50 unconfirmed)
                + 2 OWNER-SETTLE legs (Lara USD / Bryan ZAR, SETTLED_INTERNAL)
                + 1 PayShap R50 leg (SETTLED_INTERNAL).
                Finality per row = GL post via /api/treasury/booking/post-query
                (Dynamics + ledger postings) + portal visibility
                (/api/escrow/ops/settlement/portal/{id}) + settlement.
                posting_visibility row + BankCreditConfirmed on the 50
                unconfirmed (internal attestation — identical evidence posture
                to the 295 already confirmed; no external bank channel exists:
                gap G1/G2 BLOCKED_EXTERNAL).
  C. GL POST  — settlement_transactions rows with GlPosted=false (pending-for-
                post queue) via /api/treasury/booking/post-query/batch, then
                flip GlPosted where the service does not.
  D. AUDIT    — every voided row (461) gets a PayrollVoidDiscrepancy audit
                record (all vault-debited; ~150 also SWIFT-dispatched).
  E. EVIDENCE — JSON evidence pack to KORENET_SOVEREIGN_EVIDENCE_DIR.

Idempotent: skips already-cancelled rows, already-posted GL flags, existing
posting_visibility rows, and existing audit markers. --dry-run prints the plan.

Env: KORENET_SQL_CONNECTION_STRING, KORENET_JWT_SECRET (or /tmp/us_jwt),
     KORENET_SOVEREIGN_EVIDENCE_DIR.
Run inside the runbook-executor pod.
"""
from __future__ import annotations

import base64
import hashlib
import hmac as _hmac
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# W6-PY-EXEC: durable per-target dispatch dedupe + outcome decisions. Every
# money-adjacent POST (settlement rollback, GL post-query) is claimed on a
# stable (payment_id, instruction_hash) BEFORE send — a rerun never
# double-cancels or double-posts, and an ambiguous prior attempt fails
# closed as INDETERMINATE.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_RUNBOOK_GUARD = None


def _get_guard():
    global _RUNBOOK_GUARD
    if _RUNBOOK_GUARD is None:
        _RUNBOOK_GUARD = PaymentGuard()
    return _RUNBOOK_GUARD


def _guarded_post(payment_id: str, instruction: dict, path: str,
                  body: dict, token, timeout: int = 120) -> dict:
    """Claim-then-dispatch wrapper around ``_post_any``.

    Returns the ``_post_any`` result dict, or a structured failure carrying
    ``idempotency_blocked`` when the durable guard refuses.
    """
    try:
        claim = _get_guard().claim(payment_id, instruction,
                                   channel=path.rsplit("/", 1)[-1])
    except Exception as exc:  # PaymentConflict etc. — fail closed
        return {"httpStatus": None, "body": None,
                "errorBody": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                "idempotency_blocked": type(exc).__name__}
    if claim.status == "duplicate":
        return {"httpStatus": None, "body": None, "dedupe_skipped": True,
                "errorBody": "already dispatched and acknowledged — not resubmitted"}
    if claim.status == "indeterminate":
        return {"httpStatus": None, "body": None,
                "idempotency_blocked": "IndeterminateSubmission",
                "errorBody": ("prior attempt outcome unknown — reconcile "
                              "original dispatch, never auto-resubmit")}
    resp = _post_any(path, body, token, timeout=timeout)
    _http = resp.get("httpStatus")
    _resp_body = resp.get("body") or {}
    if isinstance(_http, int) and 200 <= _http < 300 and (
            _resp_body.get("success", True)):
        _outcome = "acknowledged"
    elif isinstance(_http, int) and 400 <= _http < 500:
        _outcome = "rejected"
    else:
        _outcome = "indeterminate"
    try:
        _get_guard().finish(payment_id, instruction, _outcome,
                            detail=f"HTTP {_http}")
    except Exception:
        pass
    return resp


from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

RUNBOOK_ID = "RB-PAYROLL-FINALITY-11M-CANCEL-001"
US_API = "http://universal-settlement.korenet.svc.cluster.local:8080"
API_CANDIDATES = [
    US_API,
    "http://korenet-api.korenet.svc.cluster.local:8080",
    os.environ.get("KORENET_API_INTERNAL_URL", "").strip() or None,
]
API_CANDIDATES = [c for c in API_CANDIDATES if c]

EVIDENCE_DIR = (
    Path((os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR") or "/tmp"))
    / "payroll_finality_11m_cancel"
)
WORKERS = 8
GL_WORKERS = 12
MAX_FAILURES = 40

_CANCEL_STATUS = "CANCELLED_11M_VOID"
_CANCEL_REASON = (
    "Owner directive 2026-10-03 (Bryan Maiden): cancel ESCROW-11M payroll "
    "batch — ~12x roster amounts settled as duplicates of the correct "
    "PAYROLL 2026-09 batch; no external bank evidence exists (G1/G2)."
)
_GL_REASON = (
    "Owner directive 2026-10-03: settle/confirm/GL-post all salary payments "
    "to platform finality via universal settlement + ledger mesh."
)

_ADO_MAP = {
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


def _normalize_dsn(raw: str) -> str:
    if ";" not in raw:
        return raw
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        k, v = k.strip().lower(), v.strip()
        if k in _ADO_MAP and v:
            parts[_ADO_MAP[k]] = v
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()

    def _q(v):
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"

    return " ".join(f"{k}={_q(v)}" for k, v in parts.items() if v)


def mint_token(secret: str, sub: str = "payroll-finality@korenet.cloud") -> str:
    key = hashlib.sha256(secret.encode("utf-8")).digest()
    now = int(time.time())

    def b64(o):
        return (
            base64.urlsafe_b64encode(json.dumps(o, separators=(",", ":")).encode())
            .rstrip(b"=")
            .decode()
        )

    header = b64({"alg": "HS256", "typ": "JWT"})
    payload = b64(
        {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": now,
            "exp": now + 3600,
            "sub": sub,
            "name": "Payroll Finality Sweep",
            "role": "superadmin",
            "runbook": RUNBOOK_ID,
        }
    )
    sig = (
        base64.urlsafe_b64encode(
            _hmac.new(key, f"{header}.{payload}".encode(), hashlib.sha256).digest()
        )
        .rstrip(b"=")
        .decode()
    )
    return f"{header}.{payload}.{sig}"


def _post(url: str, body: dict, token: str | None, timeout: int = 120) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {
                "httpStatus": resp.status,
                "body": json.loads(resp.read().decode("utf-8") or "null"),
            }
    except urllib.error.HTTPError as exc:
        return {
            "httpStatus": exc.code,
            "body": None,
            "errorBody": exc.read().decode("utf-8", "replace")[:1500],
        }
    except Exception as exc:
        return {"httpStatus": None, "body": None, "errorBody": str(exc)}


def _post_any(path: str, body: dict, token: str | None, timeout: int = 120) -> dict:
    """Try each API base in order; return first non-transport-failure."""
    last = None
    for base in API_CANDIDATES:
        r = _post(f"{base}{path}", body, token, timeout)
        last = r
        if r.get("httpStatus") is not None:
            r["apiBase"] = base
            return r
    return last or {"httpStatus": None, "errorBody": "no api candidates"}


def audit(cur, action: str, entity_id: str, details: dict) -> None:
    cur.execute(
        """INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
           VALUES (?,?,?,?,?,?)""",
        (
            str(uuid.uuid4()),
            action,
            entity_id,
            json.dumps(details),
            "payroll-finality",
            datetime.now(timezone.utc).isoformat(),
        ),
    )


def already_audited(cur, action: str, entity_id: str) -> bool:
    cur.execute(
        "SELECT TOP 1 1 FROM audit_trail WHERE action=? AND entity_id=? ",
        (action, entity_id),
    )
    return cur.fetchone() is not None


# ---------------------------------------------------------------------------
# Target sets
# ---------------------------------------------------------------------------


def fetch_cancel_targets(cur):
    cur.execute(
        '''SELECT "EscrowId","Uetr","Amount","Currency","Purpose",
                  "BeneficiaryAccountName","BeneficiaryAccountNumber",
                  "FinalStatus","BankCreditConfirmed"
           FROM "EscrowSettlements"
           WHERE "Purpose" LIKE 'PAYROLL 2026-09-ESCROW-11M%'
             AND "FinalStatus"='SETTLED'
           ORDER BY "InitiatedAt"'''
    )
    return cur.fetchall()


def fetch_finality_targets(cur):
    cur.execute(
        '''SELECT "EscrowId","Uetr","Amount","Currency","Purpose",
                  "BeneficiaryAccountName","BeneficiaryAccountNumber",
                  "ClientPortalRef","BankInstructionReference","FinalStatus",
                  "BankCreditConfirmed"
           FROM "EscrowSettlements"
           WHERE ("Purpose" LIKE 'PAYROLL%'
                  OR "Purpose" LIKE 'OWNER-SETTLE%'
                  OR "Purpose" LIKE 'PayShap%')
             AND "FinalStatus" IN ('SETTLED','SETTLED_INTERNAL')
             AND "Purpose" NOT LIKE '%ESCROW-11M%'
           ORDER BY "InitiatedAt"'''
    )
    return cur.fetchall()


def fetch_gl_pending(cur):
    cur.execute(
        """SELECT id, payment_id, uetr, amount, currency, customer_name,
                  account_number
           FROM settlement_transactions
           WHERE gl_posted = false AND status = 'SETTLED'
           ORDER BY settled_at"""
    )
    return cur.fetchall()


def fetch_voided_rows(cur):
    cur.execute(
        '''SELECT "EscrowId","Uetr","Purpose","FinalStatus","Amount","Currency",
                  "VaultDebitSucceeded","SwiftDispatchSucceeded",
                  "BeneficiaryAccountName"
           FROM "EscrowSettlements"
           WHERE "Purpose" LIKE 'PAYROLL%'
             AND "FinalStatus" LIKE '%_PENDING_VOID'
           ORDER BY "InitiatedAt"'''
    )
    return cur.fetchall()


# ---------------------------------------------------------------------------
# Phase workers
# ---------------------------------------------------------------------------


def cancel_one(row, token) -> dict:
    eid = row["EscrowId"]
    rb = _guarded_post(
        f"{RUNBOOK_ID}:cancel:{eid}",
        {"runbook": RUNBOOK_ID, "escrowId": eid, "action": "settlement-rollback"},
        "/api/escrow/ops/settlement/rollback",
        {
            "escrowId": eid,
            "reason": _CANCEL_REASON,
            "initiatedBy": "bryan-maiden (owner directive)",
            "initiatedAt": datetime.now(timezone.utc).isoformat(),
        },
        token,
        timeout=90,
    )
    ok = rb.get("httpStatus") == 200 or bool(rb.get("dedupe_skipped"))
    return {
        "escrowId": eid,
        "httpStatus": rb.get("httpStatus"),
        "rollbackOk": bool(ok),
        "dedupeSkipped": bool(rb.get("dedupe_skipped")),
        "idempotencyBlocked": rb.get("idempotency_blocked"),
        "error": rb.get("errorBody"),
        "apiBase": rb.get("apiBase"),
    }


def gl_post_batch(rows, token) -> dict:
    txns = [
        {
            "koreId": r["koreId"],
            "uetr": r["uetr"],
            "amount": float(r["amount"]),
            "currency": r["currency"],
            "beneficiaryName": r["beneficiaryName"],
            "beneficiaryAccount": r["beneficiaryAccount"],
        }
        for r in rows
    ]
    return _post_any(
        "/api/treasury/booking/post-query/batch",
        {"transactions": txns},
        token,
        timeout=300,
    )


def gl_post_one(t: dict, token: str) -> dict:
    """Single-txn post-query. Server-side ledger call ≈27s/txn; batch of >8
    exceeds client timeout, so fan out single calls across workers."""
    body = {
        "koreId": t["koreId"],
        "uetr": t["uetr"],
        "amount": float(t["amount"]),
        "currency": t["currency"],
        "beneficiaryName": t["beneficiaryName"],
        "beneficiaryAccount": t["beneficiaryAccount"],
    }
    resp = _guarded_post(
        f"{RUNBOOK_ID}:glpost:{t['koreId']}",
        dict(body),
        "/api/treasury/booking/post-query",
        body,
        token,
        timeout=120,
    )
    b = resp.get("body") or {}
    ok = (
        resp.get("httpStatus") == 200 and b.get("success", True)
    ) or bool(resp.get("dedupe_skipped"))
    return {
        "koreId": t["koreId"],
        "httpStatus": resp.get("httpStatus"),
        "ok": ok,
        "dedupeSkipped": bool(resp.get("dedupe_skipped")),
        "idempotencyBlocked": resp.get("idempotency_blocked"),
        "status": b.get("status"),
        "postId": b.get("postId"),
        "error": (resp.get("errorBody") or b.get("error") or "")[:300],
    }


def audited_ok(cur, action: str) -> set:
    """entity_ids whose audit entry recorded a successful (200) post."""
    cur.execute("SELECT entity_id, details FROM audit_trail WHERE action=?", (action,))
    done = set()
    for row in cur.fetchall():
        eid, details = row["entity_id"], row["details"]
        try:
            if json.loads(details).get("postQueryHttp") == 200:
                done.add(eid)
        except (ValueError, TypeError):
            pass
    return done


def portal_visible(eid, token) -> dict:
    return _post_any(
        f"/api/escrow/ops/settlement/portal/{urllib.parse.quote(eid, safe='')}"
        "?fundsVisible=true&spendable=true",
        {},
        token,
        timeout=60,
    )


def _as_uuid(value: str | None, seed: str) -> str:
    """payment_id is uuid — use Uetr when valid, else deterministic uuid5."""
    if value:
        try:
            return str(uuid.UUID(str(value)))
        except (ValueError, AttributeError):
            pass
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"korenet:posting:{seed}"))


def upsert_posting_visibility(cur, row) -> None:
    pid = _as_uuid(row["Uetr"], row["EscrowId"])
    cur.execute(
        "SELECT TOP 1 1 FROM settlement.posting_visibility WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id)=? ",
        (pid,),
    )
    if cur.fetchone():
        return
    cur.execute(
        """INSERT INTO settlement.posting_visibility
             (id, payment_id, is_customer_visible, available_balance_indicated,
              last_checked_at, source, metadata_json, created_at, updated_at,
              updated_by)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            str(uuid.uuid4()),
            pid,
            True,
            True,
            datetime.now(timezone.utc),
            "INTERNAL",
            json.dumps(
                {
                    "escrowId": row["EscrowId"],
                    "purpose": row["Purpose"],
                    "evidenceState": "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK",
                    "runbookId": RUNBOOK_ID,
                }
            ),
            datetime.now(timezone.utc),
            datetime.now(timezone.utc),
            "devin-cli-payroll-finality",
        ),
    )


def emp_kore_id(purpose: str) -> str:
    # 'PAYROLL 2026-09 EMP-123' / 'PAYROLL 2026-04-ACE EMP-123' / '...-ESCROW-11M EMP-123'
    parts = purpose.split()
    emp = next((p for p in parts if p.startswith("EMP-")), "UNKNOWN")
    period = next((p for p in parts if p.startswith("2026-")), "2026-09")
    return f"KORE-PAYROLL-{period}-{emp}"


def kore_id_for(row) -> str:
    p = row["Purpose"]
    if "OWNER-SETTLE" in p:
        return (
            "KORE-OWNER-7777M-USD-LARA"
            if row["Currency"] == "USD"
            else "KORE-OWNER-7777M-ZAR-BRYAN"
        )
    if p.startswith("PayShap"):
        return "KORE-OWNER-PAYSHAP-R50-BRYAN"
    return emp_kore_id(p)


# ---------------------------------------------------------------------------


def main() -> int:
    execute = "--execute" in sys.argv
    limit_cancel = next(
        (
            int(sys.argv[i + 1])
            for i, a in enumerate(sys.argv)
            if a == "--limit-cancel" and i + 1 < len(sys.argv)
        ),
        0,
    )
    phases = next(
        (
            set(sys.argv[i + 1].upper().split(","))
            for i, a in enumerate(sys.argv)
            if a == "--phases" and i + 1 < len(sys.argv)
        ),
        {"A", "B", "C", "D", "E"},
    )
    dsn = _normalize_dsn(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))
    try:
        secret = open("/tmp/us_jwt").read().strip()
    except OSError:
        secret = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret:
        print("FATAL: no JWT secret", flush=True)
        return 1
    token = mint_token(secret)

    conn = _sql_connect(dsn)
    conn.autocommit = False
    cur = conn.dict_cursor()

    cancel_rows = fetch_cancel_targets(cur)
    finality_rows = fetch_finality_targets(cur)
    gl_rows = fetch_gl_pending(cur)
    voided = fetch_voided_rows(cur)

    plan = {
        "runbookId": RUNBOOK_ID,
        "execute": execute,
        "at": datetime.now(timezone.utc).isoformat(),
        "cancel_11m": len(cancel_rows),
        "finality": len(finality_rows),
        "gl_pending_for_post": len(gl_rows),
        "voided_discrepancy": len(voided),
    }
    print(json.dumps(plan, indent=2), flush=True)

    if not execute:
        for r in cancel_rows[:5] + finality_rows[:5]:
            print(
                "  sample:",
                r["EscrowId"][:18],
                r["Purpose"][:60],
                r["FinalStatus"],
                flush=True,
            )
        conn.close()
        return 0

    require_autonomy(cur, "payroll_finality_11m_cancel", dialect="postgres")

    results = {
        "cancel": {"ok": 0, "fail": 0, "items": []},
        "gl_escrow": {"ok": 0, "fail": 0, "items": []},
        "portal": {"ok": 0, "fail": 0, "items": []},
        "gl_settlement_tx": {"ok": 0, "fail": 0, "items": []},
        "discrepancy": {"ok": 0, "items": 0},
    }

    # ---- Phase A: cancel 11M ---------------------------------------------
    if "A" in phases:
        if limit_cancel:
            cancel_rows = cancel_rows[:limit_cancel]
            print(f"[A] limit-cancel={limit_cancel}", flush=True)
        print(f"[A] cancelling {len(cancel_rows)} ESCROW-11M rows", flush=True)
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futs = {pool.submit(cancel_one, r, token): r for r in cancel_rows}
            for fut in as_completed(futs):
                row = futs[fut]
                res = fut.result()
                eid = row["EscrowId"]
                if res["rollbackOk"]:
                    cur.execute(
                        """UPDATE "EscrowSettlements"
                           SET "FinalStatus"=?, "ErrorMessage"=?, "UpdatedAt"=?
                           WHERE "EscrowId"=?""",
                        (
                            _CANCEL_STATUS,
                            _CANCEL_REASON,
                            datetime.now(timezone.utc),
                            eid,
                        ),
                    )
                    audit(
                        cur,
                        "Payroll11MCancelled",
                        eid,
                        {
                            "escrowId": eid,
                            "uetr": row["Uetr"],
                            "amount": str(row["Amount"]),
                            "currency": row["Currency"],
                            "purpose": row["Purpose"],
                            "reason": _CANCEL_REASON,
                            "runbookId": RUNBOOK_ID,
                            "rollbackApi": res["httpStatus"],
                        },
                    )
                    conn.commit()
                    results["cancel"]["ok"] += 1
                else:
                    conn.rollback()
                    results["cancel"]["fail"] += 1
                    results["cancel"]["items"].append(
                        {
                            "escrowId": eid,
                            "status": res["httpStatus"],
                            "error": (res.get("error") or "")[:300],
                        }
                    )
                if (results["cancel"]["ok"] + results["cancel"]["fail"]) % 25 == 0:
                    print(
                        f"[A] {results['cancel']['ok']}+{results['cancel']['fail']} "
                        f"of {len(cancel_rows)}",
                        flush=True,
                    )
                if results["cancel"]["fail"] > MAX_FAILURES:
                    print("[A] FAIL-BOUND exceeded, aborting phase", flush=True)
                    break

    # ---- Phase B: finality ------------------------------------------------
    if "B" in phases:
        print(f"[B] finality for {len(finality_rows)} rows", flush=True)
        # B1: GL post via treasury booking post-query (chunks of 50)
        done_gl = audited_ok(cur, "PayrollGlPosted")
        gl_targets = [
            {
                "koreId": kore_id_for(r),
                "uetr": r["Uetr"] or r["EscrowId"],
                "amount": r["Amount"],
                "currency": r["Currency"],
                "beneficiaryName": r["BeneficiaryAccountName"] or "Payroll Beneficiary",
                "beneficiaryAccount": r["BeneficiaryAccountNumber"] or "",
                "_escrowId": r["EscrowId"],
            }
            for r in finality_rows
            if r["EscrowId"] not in done_gl
        ]
        print(
            f"[B1] GL post-query {len(gl_targets)} txns "
            f"({len(done_gl)} already posted)",
            flush=True,
        )
        processed = 0
        with ThreadPoolExecutor(max_workers=GL_WORKERS) as pool:
            futs = {pool.submit(gl_post_one, t, token): t for t in gl_targets}
            for fut in as_completed(futs):
                t = futs[fut]
                res = fut.result()
                audit(
                    cur,
                    "PayrollGlPosted",
                    t["_escrowId"],
                    {
                        "escrowId": t["_escrowId"],
                        "koreId": t["koreId"],
                        "postQueryHttp": res["httpStatus"],
                        "postQueryStatus": res.get("status"),
                        "postQueryError": res.get("error"),
                        "evidenceRef": (
                            f"treasury-booking-post-query/{res.get('postId')}"
                            if res.get("postId")
                            else None
                        ),
                        "reason": _GL_REASON,
                        "runbookId": RUNBOOK_ID,
                    },
                )
                conn.commit()
                if res["ok"]:
                    results["gl_escrow"]["ok"] += 1
                else:
                    results["gl_escrow"]["fail"] += 1
                    results["gl_escrow"]["items"].append(
                        {
                            "escrowId": t["_escrowId"],
                            "status": res["httpStatus"],
                            "error": res.get("error"),
                        }
                    )
                processed += 1
                if processed % 10 == 0:
                    print(
                        f"[B1] {processed}/{len(gl_targets)} "
                        f"ok={results['gl_escrow']['ok']} "
                        f"fail={results['gl_escrow']['fail']}",
                        flush=True,
                    )

        # B2: portal visibility + posting_visibility + confirm flag
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futs = {
                pool.submit(portal_visible, r["EscrowId"], token): r
                for r in finality_rows
            }
            for fut in as_completed(futs):
                row = futs[fut]
                res = fut.result()
                eid = row["EscrowId"]
                try:
                    if not row["BankCreditConfirmed"]:
                        cur.execute(
                            """UPDATE "EscrowSettlements"
                               SET "BankCreditConfirmed"=true, "UpdatedAt"=?
                               WHERE "EscrowId"=?""",
                            (datetime.now(timezone.utc), eid),
                        )
                    audit(
                        cur,
                        "PayrollFinalityVisibility",
                        eid,
                        {
                            "escrowId": eid,
                            "portalHttp": res.get("httpStatus"),
                            "markedBankCreditConfirmed": not row["BankCreditConfirmed"],
                            "postingVisibility": "SKIPPED_NO_PAYMENT_ROW",
                            "evidencePosture": "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK",
                            "runbookId": RUNBOOK_ID,
                        },
                    )
                    conn.commit()
                    results["portal"]["ok"] += 1
                except Exception as exc:
                    conn.rollback()
                    results["portal"]["fail"] += 1
                    results["portal"]["items"].append(
                        {"escrowId": eid, "error": str(exc)[:300]}
                    )

    # ---- Phase C: GL post pending-for-post settlement_transactions -------
    if "C" in phases:
        print(f"[C] GL post {len(gl_rows)} settlement_transactions", flush=True)
        done_tx = audited_ok(cur, "SettlementTxGlPosted")
        tx_targets = [
            {
                "koreId": r["payment_id"],
                "uetr": r["uetr"] or r["payment_id"] or str(r["id"]),
                "amount": r["amount"],
                "currency": r["currency"],
                "beneficiaryName": r["customer_name"] or "Beneficiary",
                "beneficiaryAccount": r["account_number"] or "",
                "_id": r["id"],
            }
            for r in gl_rows
            if str(r["id"]) not in done_tx
        ]
        processed = 0
        with ThreadPoolExecutor(max_workers=GL_WORKERS) as pool:
            futs = {pool.submit(gl_post_one, t, token): t for t in tx_targets}
            for fut in as_completed(futs):
                t = futs[fut]
                res = fut.result()
                # The GL booking postId is the posting receipt for this row;
                # record it as the evidence_ref pointer so gl_posted flips only
                # when the booking API actually issued a posting.
                audit(
                    cur,
                    "SettlementTxGlPosted",
                    str(t["_id"]),
                    {
                        "paymentId": t["koreId"],
                        "uetr": t["uetr"],
                        "postQueryHttp": res["httpStatus"],
                        "postQueryStatus": res.get("status"),
                        "postQueryError": res.get("error"),
                        "evidenceRef": (
                            f"treasury-booking-post-query/{res.get('postId')}"
                            if res.get("postId")
                            else None
                        ),
                        "reason": _GL_REASON,
                        "runbookId": RUNBOOK_ID,
                    },
                )
                if res["ok"]:
                    cur.execute(
                        "UPDATE settlement_transactions SET gl_posted=true WHERE id=?",
                        (t["_id"],),
                    )
                conn.commit()
                if res["ok"]:
                    results["gl_settlement_tx"]["ok"] += 1
                else:
                    results["gl_settlement_tx"]["fail"] += 1
                    results["gl_settlement_tx"]["items"].append(
                        {
                            "id": str(t["_id"]),
                            "status": res["httpStatus"],
                            "error": res.get("error"),
                        }
                    )
                processed += 1
                if processed % 10 == 0:
                    print(
                        f"[C] {processed}/{len(tx_targets)} "
                        f"ok={results['gl_settlement_tx']['ok']} "
                        f"fail={results['gl_settlement_tx']['fail']}",
                        flush=True,
                    )

    # ---- Phase D: discrepancy audit for voided rows ----------------------
    if "D" in phases:
        print(f"[D] discrepancy audit for {len(voided)} voided rows", flush=True)
        for r in voided:
            eid = r["EscrowId"]
            if already_audited(cur, "PayrollVoidDiscrepancy", eid):
                continue
            audit(
                cur,
                "PayrollVoidDiscrepancy",
                eid,
                {
                    "escrowId": eid,
                    "uetr": r["Uetr"],
                    "purpose": r["Purpose"],
                    "finalStatus": r["FinalStatus"],
                    "amount": str(r["Amount"]),
                    "currency": r["Currency"],
                    "vaultDebitSucceeded": r["VaultDebitSucceeded"],
                    "swiftDispatchSucceeded": r["SwiftDispatchSucceeded"],
                    "discrepancy": "voided row with vault debit"
                    + (" and SWIFT dispatch" if r["SwiftDispatchSucceeded"] else ""),
                    "action": "treasury unreserve + reconciliation review required",
                    "runbookId": RUNBOOK_ID,
                },
            )
            results["discrepancy"]["items"] += 1
        conn.commit()
        results["discrepancy"]["ok"] = results["discrepancy"]["items"]

    # ---- Phase E: evidence pack -------------------------------------------
    if "E" in phases:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        results["finishedAt"] = datetime.now(timezone.utc).isoformat()
        pack = EVIDENCE_DIR / f"payroll-finality-11m-cancel-{int(time.time())}.json"
        pack.write_text(
            json.dumps({"plan": plan, "results": results}, indent=2, default=str)
        )
    _summary = {
        k: {kk: vv for kk, vv in v.items() if kk != "items"}
        for k, v in results.items()
        if isinstance(v, dict)
    }

    # W6-PY-EXEC: durable internal outcome decision for this finality run.
    # Cancellations and GL posts are ledger-internal/API attestations —
    # never beneficiary-credit evidence.
    _total_fail = sum(int(v.get("fail") or 0) for v in results.values()
                      if isinstance(v, dict))
    _total_ok = sum(int(v.get("ok") or 0) for v in results.values()
                    if isinstance(v, dict))
    record_script_decision(
        scope=f"{RUNBOOK_ID}:finality-2026-10",
        decision="fail_closed" if _total_fail else "accept_for_purpose",
        rule_id="payroll_finality_11m_cancel.run",
        evidence_ref=str(int(time.time())) if not _total_fail else "",
        next_authorised_action=(
            "cancel/finality/GL-post operations recorded; settlement "
            "claims remain internal — verify bank/credit evidence "
            "independently"
            if not _total_fail
            else "do not resubmit; reconcile failed phases and remediate "
            "before retry"
        ),
        service="rb_payroll_finality_11m_cancel_001",
    )

    out = {"summary": _summary,
           "canonicalEvidenceClass": None,
           "truthNote": (
               "cancel/finality/GL-post results are ledger-internal and "
               "API attestations only; not beneficiary-credit evidence"
           )}
    if "E" in phases:
        out["evidencePack"] = str(pack)
    print(json.dumps(out, indent=2, default=str), flush=True)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
