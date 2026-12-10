#!/usr/bin/env python3
"""RB-PAYROLL-BANKLEG-DISPATCH-001 — dispatch settlement legs for dual-signed
PAYROLL 2026-10 escrows via /api/escrow/ops/settlement/dispatch-bank-leg.

Fail-closed on PNR preflight. Idempotent: skips escrows already SETTLED_INTERNAL
(service-side skip + marker files). Each leg = in-process universal-settlement
release + ULL broadcast (no external rail) — settlement stays ledger-internal.
"""
import argparse, base64, hashlib, hmac, json, os, sys, time, urllib.request, urllib.error, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pyodbc

sys.path.insert(0, str(Path(__file__).resolve().parent))

# W6-PY-EXEC: durable per-escrow dispatch dedupe + outcome decisions. Each
# bank-leg dispatch is claimed on the escrowId BEFORE send — a rerun never
# double-dispatches a leg, and an ambiguous prior attempt fails closed.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_RUNBOOK_GUARD: "PaymentGuard | None" = None


def _get_guard():
    global _RUNBOOK_GUARD
    if _RUNBOOK_GUARD is None:
        _RUNBOOK_GUARD = PaymentGuard()
    return _RUNBOOK_GUARD

RUNBOOK_ID = "RB-PAYROLL-BANKLEG-DISPATCH-001"
API_BASES = [
    "http://universal-settlement.korenet.svc.cluster.local:8080",
    "http://korenet-api.korenet.svc.cluster.local:8080",
]
PATH = "/api/escrow/ops/settlement/dispatch-bank-leg"
EVIDENCE_DIR = Path(os.environ.get("EVIDENCE_DIR", "/tmp/payroll_bankleg_2026-10"))
WORKERS = 3
_ADO = {"host": "host", "server": "host", "port": "port", "database": "dbname",
        "username": "user", "user id": "user", "userid": "user",
        "password": "password", "pwd": "password", "ssl mode": "sslmode",
        "sslmode": "sslmode"}


def _sql_conn():
    raw = os.environ["ConnectionStrings__FabricSqlDb"]
    parts = dict(seg.split("=", 1) for seg in raw.split(";") if "=" in seg)
    cs = (f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={parts['Server']};"
          f"DATABASE={parts['Database']};Authentication=ActiveDirectoryServicePrincipal;"
          f"UID={parts['User Id']};PWD={parts['Password']};"
          "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30")
    return pyodbc.connect(cs, timeout=30)


def pnr_preflight():
    url = os.environ.get("PNR_PREFLIGHT_URL", "").strip()
    if not url:
        return {"ok": False, "reason": "PNR_PREFLIGHT_URL unset; fail-closed"}
    try:
        req = urllib.request.Request(url.rstrip("/") + "/api/v1/pnr/go-live/status")
        bearer = (os.environ.get("PNR_PREFLIGHT_TOKEN")
                  or os.environ.get("PNR_BEARER_TOKEN") or "").strip()
        if bearer:
            req.add_header("Authorization", f"Bearer {bearer}")
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read().decode())
    except Exception as e:
        return {"ok": False, "reason": f"PNR unreachable: {e}"}
    state = body.get("state", body.get("State"))
    armed = state == "Armed" or state == 1
    if not armed:
        return {"ok": False, "reason": f"PNR state={state}"}
    if body.get("killSwitchArmed"):
        return {"ok": False, "reason": "kill switch armed"}
    return {"ok": True, "state": body.get("state")}


def mint_jwt():
    secret = os.environ["KORENET_JWT_SECRET"]
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(
        json.dumps(d, separators=(",", ":")).encode()).rstrip(b"=").decode()
    h = b64({"alg": "HS256", "typ": "JWT"})
    p = b64({"iss": "korenet.cloud", "aud": "api.korenet.cloud",
             "sub": "payroll-bankleg-dispatch@korenet.cloud",
             "name": "Payroll Bankleg Dispatch", "role": "superadmin",
             "runbook": RUNBOOK_ID, "iat": now, "exp": now + 3600})
    # key = raw UTF-8 bytes of the secret (JwtValidationOptions.GetKeyBytes)
    s = base64.urlsafe_b64encode(
        hmac.new(secret.encode("utf-8"), f"{h}.{p}".encode(), hashlib.sha256)
        .digest()).rstrip(b"=").decode()
    return f"{h}.{p}.{s}"


def dispatch(escrow_id, token):
    # W6-PY-EXEC: durable claim BEFORE any bank-leg dispatch.
    payment_id = f"{RUNBOOK_ID}:{escrow_id}"
    instruction = {"runbook": RUNBOOK_ID, "escrowId": escrow_id, "path": PATH}
    try:
        claim = _get_guard().claim(payment_id, instruction,
                                   channel="dispatch-bank-leg")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        return {"http": None, "base": None,
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                "idempotency_blocked": type(exc).__name__}
    if claim.status == "duplicate":
        return {"http": None, "base": None, "skipped_dedupe": True,
                "error": "already dispatched and acknowledged — not resubmitted"}
    if claim.status == "indeterminate":
        return {"http": None, "base": None,
                "idempotency_blocked": "IndeterminateSubmission",
                "error": ("prior attempt outcome unknown — reconcile original "
                          "dispatch, never auto-resubmit")}

    last = None
    for base in API_BASES:
        req = urllib.request.Request(
            base + PATH, data=json.dumps({"escrowId": escrow_id}).encode(),
            method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {token}",
                     "X-KoreNet-Trace-Id": f"ID-BANKLEG-{uuid.uuid4()}"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                result = {"http": r.status,
                          "body": json.loads(r.read().decode() or "{}"),
                          "base": base}
                break
        except urllib.error.HTTPError as e:
            last = {"http": e.code, "base": base,
                    "error": e.read().decode("utf-8", "replace")[:800]}
            if e.code in (400, 401, 403):
                result = last  # deterministic refusal — don't retry other base
                break
        except Exception as e:
            last = {"http": None, "base": base, "error": str(e)}
    else:
        result = last or {"http": None, "error": "no api bases"}

    # W6-PY-EXEC: record the dispatch outcome on the durable claim.
    _http = result.get("http")
    _body = result.get("body") or {}
    if isinstance(_http, int) and 200 <= _http < 300 and (
            _body.get("dispatched") or _body.get("skipped")):
        _outcome = "acknowledged"
    elif isinstance(_http, int) and 400 <= _http < 500:
        _outcome = "rejected"
    elif _http is None:
        _outcome = "indeterminate"
    else:
        _outcome = "indeterminate"
    try:
        _get_guard().finish(payment_id, instruction, _outcome,
                            detail=f"HTTP {_http}")
    except Exception:
        pass
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    pnr = pnr_preflight()
    print(json.dumps({"pnr": pnr}), flush=True)
    if not pnr["ok"]:
        print(json.dumps({"status": "FAILED_CLOSED", "reason": pnr["reason"]}))
        return 1
    if args.dry_run:
        print(json.dumps({"status": "DRY_RUN_OK"}))
        return 0

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    conn = _sql_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT EscrowId, Amount, Currency FROM escrow.EscrowSettlements
           WHERE Purpose LIKE 'PAYROLL 2026-10%'
             AND FinalStatus = 'INITIATED_AWAITING_BANK_CONFIRMATION'
             AND TreasurySignature IS NOT NULL
             AND LegalSignature IS NOT NULL
           ORDER BY EscrowId""")
    rows = cur.fetchall()
    if args.limit:
        rows = rows[: args.limit]
    print(json.dumps({"candidates": len(rows)}), flush=True)

    token = mint_jwt()
    results, done, failed = [], 0, 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(dispatch, eid, token): (eid, amt, ccy)
                for eid, amt, ccy in rows}
        for fut in as_completed(futs):
            eid, amt, ccy = futs[fut]
            r = fut.result()
            body = r.get("body") or {}
            dedupe_skipped = bool(r.get("skipped_dedupe"))
            ok = dedupe_skipped or (
                r.get("http") == 200
                and (body.get("dispatched") or body.get("skipped"))
            )
            results.append({"escrowId": eid, "amount": float(amt or 0),
                            "currency": ccy, "http": r.get("http"),
                            "dispatched": body.get("dispatched"),
                            "skipped": body.get("skipped"),
                            "dedupeSkipped": dedupe_skipped or None,
                            "idempotencyBlocked": r.get("idempotency_blocked"),
                            "koreId": body.get("koreId"),
                            "reason": body.get("reason"),
                            "error": r.get("error")})
            done += 1
            failed += 0 if ok else 1
            (EVIDENCE_DIR / f"{eid.replace('/', '_')}.json").write_text(
                json.dumps(results[-1]))
            if done % 20 == 0 or done == len(rows):
                print(json.dumps({"progress": f"{done}/{len(rows)}",
                                  "failed": failed,
                                  "elapsed_s": round(time.time() - t0)}),
                      flush=True)

    summary = {"runbook": RUNBOOK_ID, "total": len(rows), "dispatched": done - failed,
               "failed": failed,
               "finishedAt": datetime.now(timezone.utc).isoformat(),
               "correlationId": str(uuid.uuid4()),
               "dedupeSkipped": sum(
                   1 for r in results if r.get("dedupeSkipped")
               ),
               "canonicalEvidenceClass": None,
               "truthNote": (
                   "bank-leg dispatches are ledger-internal/API attestations "
                   "only; not beneficiary-credit evidence"
               )}

    # W6-PY-EXEC: durable internal outcome decision for this dispatch run.
    # Ledger-internal settlement legs only — never bank credit evidence.
    _idem_blocked = sum(
        1 for r in results if r.get("idempotencyBlocked")
    )
    record_script_decision(
        scope=f"{RUNBOOK_ID}:payroll-2026-10",
        decision=(
            "fail_closed" if (failed or _idem_blocked) else "accept_for_purpose"
        ),
        rule_id="payroll_bankleg_dispatch.run",
        evidence_ref=summary.get("correlationId")
        if not (failed or _idem_blocked) else "",
        next_authorised_action=(
            "legs dispatched ledger-internally; settlement stays "
            "ledger-internal pending bank confirmation — verify evidence "
            "independently"
            if not (failed or _idem_blocked)
            else "do not resubmit; reconcile blocked/failed legs and "
            "remediate before retry"
        ),
        service="rb_payroll_bankleg_dispatch_001",
    )
    (EVIDENCE_DIR / "summary.json").write_text(json.dumps(
        {"summary": summary, "results": results}, indent=1))
    print(json.dumps({"status": "COMPLETE", **summary}), flush=True)
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
