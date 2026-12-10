#!/usr/bin/env python3
"""RB-PAYROLL-UNRESERVE-REVERSE-001 — owner directive 2026-10-03.

"unreserve and reverse and dedup the salaries"

A. UNRESERVE — POST /api/escrow/ops/settlement/rollback on every
   *_PENDING_VOID payroll escrow (461 rows; all vault-debited, ~150
   SWIFT-dispatched). Releases the treasury hold; audit_trail
   PayrollVoidUnreserved records fundsUnreserved + incident id.
B. REVERSE — for the 132 escrows that received a duplicate treasury booking
   post-query (PayrollGlPosted x2+), post a compensating NEGATIVE-amount
   post-query (koreId + '-REVERSAL') so each ledger target nets to one
   posting; audit_trail PayrollGlReversalPosted.

Idempotent via audit_trail markers. --dry-run prints the plan.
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
import uuid
import urllib.error
import urllib.request
from collections import Counter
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# W6-PY-EXEC: durable per-target dispatch dedupe + outcome decisions. Every
# money-adjacent POST (settlement rollback / unreserve, GL reversal
# post-query) is claimed on a stable (payment_id, instruction_hash) BEFORE
# send — a rerun never double-unreserves or double-reverses, and an
# ambiguous prior attempt fails closed as INDETERMINATE.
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
    """Claim-then-dispatch wrapper around ``_post_any`` (fail-closed)."""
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


RUNBOOK_ID = "RB-PAYROLL-UNRESERVE-REVERSE-001"
US_API = "http://universal-settlement.korenet.svc.cluster.local:8080"
API_CANDIDATES = [
    US_API,
    "http://korenet-api.korenet.svc.cluster.local:8080",
    os.environ.get("KORENET_API_INTERNAL_URL", "").strip() or None,
]
API_CANDIDATES = [c for c in API_CANDIDATES if c]
EVIDENCE_DIR = Path(
    (os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR") or "/tmp")
) / "payroll_unreserve_reverse"
WORKERS = 8
GL_WORKERS = 12
MAX_FAILURES = 60

_REASON = ("Owner directive 2026-10-03 (Bryan Maiden): unreserve vault hold on "
           "voided duplicate/overlap payroll row — dedup remediation")

_ADO_MAP = {"host": "host", "server": "host", "port": "port",
            "database": "dbname", "username": "user", "user id": "user",
            "userid": "user", "password": "password", "pwd": "password",
            "ssl mode": "sslmode", "sslmode": "sslmode",
            "trust server certificate": "trust_server_certificate"}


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


def mint_token(secret: str, sub: str = "payroll-unreserve@korenet.cloud") -> str:
    key = hashlib.sha256(secret.encode("utf-8")).digest()
    now = int(time.time())

    def b64(o):
        return base64.urlsafe_b64encode(
            json.dumps(o, separators=(",", ":")).encode()).rstrip(b"=").decode()

    header = b64({"alg": "HS256", "typ": "JWT"})
    payload = b64({"iss": "korenet.cloud", "aud": "api.korenet.cloud",
                   "iat": now, "exp": now + 3600, "sub": sub,
                   "name": "Payroll Unreserve/Reverse", "role": "superadmin",
                   "runbook": RUNBOOK_ID})
    sig = base64.urlsafe_b64encode(
        _hmac.new(key, f"{header}.{payload}".encode(), hashlib.sha256)
        .digest()).rstrip(b"=").decode()
    return f"{header}.{payload}.{sig}"


def _post(url: str, body: dict, token: str | None, timeout: int = 120) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"httpStatus": resp.status,
                    "body": json.loads(resp.read().decode("utf-8") or "null")}
    except urllib.error.HTTPError as exc:
        return {"httpStatus": exc.code, "body": None,
                "errorBody": exc.read().decode("utf-8", "replace")[:1500]}
    except Exception as exc:
        return {"httpStatus": None, "body": None, "errorBody": str(exc)}


def _post_any(path: str, body: dict, token: str | None, timeout: int = 120) -> dict:
    last = None
    for base in API_CANDIDATES:
        r = _post(f"{base}{path}", body, token, timeout)
        last = r
        if r.get("httpStatus") is not None:
            return r
    return last or {"httpStatus": None, "errorBody": "no api candidates"}


def audit(cur, action: str, entity_id: str, details: dict) -> None:
    cur.execute(
        '''INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
           VALUES (?,?,?,?,?,?)''',
        (str(uuid.uuid4()), action, entity_id, json.dumps(details),
         "payroll-unreserve", datetime.now(timezone.utc).isoformat()))


def audited_ids(cur, action: str) -> set:
    cur.execute("SELECT entity_id FROM audit_trail WHERE action=?", (action,))
    return {r["entity_id"] for r in cur.fetchall()}


# ---------------------------------------------------------------------------

def fetch_voided(cur):
    cur.execute(
        '''SELECT "EscrowId","Uetr","Purpose","FinalStatus","Amount","Currency",
                  "VaultDebitSucceeded","SwiftDispatchSucceeded"
           FROM "EscrowSettlements"
           WHERE "Purpose" LIKE 'PAYROLL%'
             AND "FinalStatus" LIKE '%_PENDING_VOID'
           ORDER BY "InitiatedAt"''')
    return cur.fetchall()


def fetch_double_posted(cur):
    """escrowIds with >1 successful PayrollGlPosted + their row for amounts."""
    cur.execute(
        "SELECT entity_id, details FROM audit_trail WHERE action='PayrollGlPosted'")
    ok = Counter()
    for r in cur.fetchall():
        try:
            if json.loads(r["details"]).get("postQueryHttp") == 200:
                ok[r["entity_id"]] += 1
        except (ValueError, TypeError):
            pass
    dup_ids = [eid for eid, n in ok.items() if n > 1]
    if not dup_ids:
        return []
    cur.execute(
        '''SELECT "EscrowId","Uetr","Amount","Currency","Purpose",
                  "BeneficiaryAccountName","BeneficiaryAccountNumber"
           FROM "EscrowSettlements" WHERE "EscrowId" = ANY(?)''',
        (dup_ids,))
    rows = {r["EscrowId"]: r for r in cur.fetchall()}
    return [rows[e] for e in dup_ids if e in rows]


def _period_kore_id(purpose: str) -> str:
    parts = (purpose or "").split()
    emp = next((p for p in parts if p.startswith("EMP-")), "UNKNOWN")
    period = next((p for p in parts if p.startswith("2026-")), "2026-09")
    if "OWNER-SETTLE" in (purpose or ""):
        return "KORE-OWNER"
    if (purpose or "").startswith("PayShap"):
        return "KORE-OWNER-PAYSHAP-R50-BRYAN"
    return f"KORE-PAYROLL-{period}-{emp}"


def unreserve_one(row, token) -> dict:
    eid = row["EscrowId"]
    resp = _guarded_post(
        f"{RUNBOOK_ID}:unreserve:{eid}",
        {"runbook": RUNBOOK_ID, "escrowId": eid, "action": "unreserve-rollback"},
        "/api/escrow/ops/settlement/rollback",
        {"escrowId": eid, "reason": _REASON,
         "initiatedBy": "bryan-maiden (owner directive)",
         "initiatedAt": datetime.now(timezone.utc).isoformat()},
        token, timeout=90)
    b = resp.get("body") or {}
    ok = (resp.get("httpStatus") == 200 and b.get("success", True)) \
        or bool(resp.get("dedupe_skipped"))
    return {"escrowId": eid, "httpStatus": resp.get("httpStatus"), "ok": ok,
            "dedupeSkipped": bool(resp.get("dedupe_skipped")),
            "idempotencyBlocked": resp.get("idempotency_blocked"),
            "fundsUnreserved": b.get("fundsUnreserved"),
            "incidentRecordId": b.get("incidentRecordId"),
            "error": (resp.get("errorBody") or b.get("errorMessage") or "")[:300]}


def reverse_one(row, token) -> dict:
    """Compensating negative-amount post-query."""
    kore = _period_kore_id(row["Purpose"]) + "-REVERSAL"
    body = {"koreId": kore,
            "uetr": row["Uetr"] or row["EscrowId"],
            "amount": -float(row["Amount"]),
            "currency": row["Currency"],
            "beneficiaryName": row["BeneficiaryAccountName"] or "Payroll",
            "beneficiaryAccount": row["BeneficiaryAccountNumber"] or ""}
    resp = _guarded_post(
        f"{RUNBOOK_ID}:reverse:{kore}",
        dict(body),
        "/api/treasury/booking/post-query", body, token, timeout=120)
    b = resp.get("body") or {}
    ok = (resp.get("httpStatus") == 200 and b.get("success", True)) \
        or bool(resp.get("dedupe_skipped"))
    return {"escrowId": row["EscrowId"], "koreId": kore,
            "httpStatus": resp.get("httpStatus"), "ok": ok,
            "dedupeSkipped": bool(resp.get("dedupe_skipped")),
            "idempotencyBlocked": resp.get("idempotency_blocked"),
            "status": b.get("status"),
            "error": (resp.get("errorBody") or b.get("error") or "")[:300]}


def main() -> int:
    execute = "--execute" in sys.argv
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

    voided = fetch_voided(cur)
    dups = fetch_double_posted(cur)
    done_unres = audited_ids(cur, "PayrollVoidUnreserved")
    done_rev = audited_ids(cur, "PayrollGlReversalPosted")
    unres_todo = [r for r in voided if r["EscrowId"] not in done_unres]
    rev_todo = [r for r in dups if r["EscrowId"] not in done_rev]

    plan = {"runbookId": RUNBOOK_ID, "execute": execute,
            "at": datetime.now(timezone.utc).isoformat(),
            "voidedTotal": len(voided), "unreserveTodo": len(unres_todo),
            "doublePosted": len(dups), "reverseTodo": len(rev_todo)}
    print(json.dumps(plan, indent=2), flush=True)
    if not execute:
        conn.close()
        return 0

    results = {"unreserve": {"ok": 0, "fail": 0, "items": []},
               "reverse": {"ok": 0, "fail": 0, "items": []}}

    # A: unreserve
    print(f"[A] unreserve {len(unres_todo)} rows", flush=True)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futs = {pool.submit(unreserve_one, r, token): r for r in unres_todo}
        n = 0
        for fut in as_completed(futs):
            row = futs[fut]
            res = fut.result()
            eid = row["EscrowId"]
            if res["ok"]:
                audit(cur, "PayrollVoidUnreserved", eid,
                      {"escrowId": eid, "uetr": row["Uetr"],
                       "purpose": row["Purpose"], "finalStatus": row["FinalStatus"],
                       "amount": str(row["Amount"]), "currency": row["Currency"],
                       "vaultDebitSucceeded": row["VaultDebitSucceeded"],
                       "swiftDispatchSucceeded": row["SwiftDispatchSucceeded"],
                       "fundsUnreserved": res.get("fundsUnreserved"),
                       "incidentRecordId": res.get("incidentRecordId"),
                       "reason": _REASON, "runbookId": RUNBOOK_ID})
                conn.commit()
                results["unreserve"]["ok"] += 1
            else:
                conn.rollback()
                results["unreserve"]["fail"] += 1
                results["unreserve"]["items"].append(
                    {"escrowId": eid, "status": res["httpStatus"],
                     "error": res["error"]})
            n += 1
            if n % 25 == 0:
                print(f"[A] {n}/{len(unres_todo)} ok={results['unreserve']['ok']} "
                      f"fail={results['unreserve']['fail']}", flush=True)
            if results["unreserve"]["fail"] > MAX_FAILURES:
                print("[A] FAIL-BOUND exceeded", flush=True)
                break

    # B: reversal posts
    print(f"[B] reversal posts for {len(rev_todo)} double-posted escrows",
          flush=True)
    with ThreadPoolExecutor(max_workers=GL_WORKERS) as pool:
        futs = {pool.submit(reverse_one, r, token): r for r in rev_todo}
        n = 0
        for fut in as_completed(futs):
            res = fut.result()
            eid = res["escrowId"]
            audit(cur, "PayrollGlReversalPosted", eid,
                  {"escrowId": eid, "koreId": res["koreId"],
                   "postQueryHttp": res["httpStatus"],
                   "postQueryStatus": res.get("status"),
                   "postQueryError": res.get("error"),
                   "basis": "compensating negative post — reverses the duplicate "
                            "treasury booking created before audited_ok fix",
                   "runbookId": RUNBOOK_ID})
            conn.commit()
            if res["ok"]:
                results["reverse"]["ok"] += 1
            else:
                results["reverse"]["fail"] += 1
                results["reverse"]["items"].append(
                    {"escrowId": eid, "status": res["httpStatus"],
                     "error": res["error"]})
            n += 1
            if n % 10 == 0:
                print(f"[B] {n}/{len(rev_todo)} ok={results['reverse']['ok']} "
                      f"fail={results['reverse']['fail']}", flush=True)

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    pack = EVIDENCE_DIR / f"unreserve-reverse-{int(time.time())}.json"
    pack.write_text(json.dumps({"plan": plan, "results": results},
                               indent=2, default=str))
    # W6-PY-EXEC: durable internal outcome decision for this remediation run.
    # Unreserve/reversal postings are ledger-internal/API attestations —
    # never beneficiary-credit evidence.
    _total_fail = sum(int(v.get("fail") or 0) for v in results.values()
                      if isinstance(v, dict))
    record_script_decision(
        scope=f"{RUNBOOK_ID}:dedup-remediation",
        decision="fail_closed" if _total_fail else "accept_for_purpose",
        rule_id="payroll_unreserve_reverse.run",
        evidence_ref=str(int(time.time())) if not _total_fail else "",
        next_authorised_action=(
            "unreserve/reversal operations recorded; ledger positions are "
            "internal — verify bank/credit evidence independently"
            if not _total_fail
            else "do not resubmit; reconcile failed operations and "
            "remediate before retry"
        ),
        service="rb_payroll_unreserve_reverse_001",
    )

    summary = {k: {kk: vv for kk, vv in v.items() if kk != "items"}
               for k, v in results.items()}
    print(json.dumps({"evidencePack": str(pack), "summary": summary,
                      "canonicalEvidenceClass": None,
                      "truthNote": (
                          "unreserve/reversal results are ledger-internal "
                          "and API attestations only; not "
                          "beneficiary-credit evidence"
                      )},
                     indent=2, default=str), flush=True)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
