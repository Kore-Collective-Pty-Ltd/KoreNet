#!/usr/bin/env python3
"""RB-PAYROLL-DUAL-SIGNOFF-BATCH-001 — batch Treasury+Legal sign-off for payroll escrows.

Submits real dual signatures per pending payroll escrow settlement via
POST /api/escrow/ops/settlement/sign-off (EscrowSettlementController). Each
settlement needs TWO signer submissions — Treasury_Signer then Legal_Signer —
with distinct identities, timestamps, and AutoApprove=false (server rejects
auto-approval outright). Signature is generated server-side via LICK
HMAC-SHA256 and stamped on the row.

This does NOT release funds: sign-off advances the escrow toward release;
the multisig release endpoint remains a separate governed step.

Gates (fail-closed):
  KORENET_RUNBOOK_ID / KORENET_CONFIRMATION_PHRASE (exact)
  KORENET_RUNBOOK_PARAMETERS:
      payPeriod (required, YYYY-MM)
      treasurySigner / legalSigner  objects {name,email} — must differ
      execute      default false -> plan only
      maxSettlements optional bound
      executionIntentObject strict {movesMoney:true, PAYROLL_BATCH_DUAL_SIGNOFF}

Requires KORENET_SQL_CONNECTION_STRING + universal-settlement base + JWT.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-PAYROLL-DUAL-SIGNOFF-BATCH-001"
REQUIRED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

# W6-PY-EXEC: durable per-(escrow, role) sign-off dedupe + outcome decisions.
# A sign-off submission is a governed state change on a payroll escrow —
# claimed BEFORE send so a rerun never double-submits a signature.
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

SETTLEMENT_BASE = (
    os.getenv("UNIVERSAL_SETTLEMENT_BASE")
    or os.getenv("KORENET_API_BASE")
    or "https://universal-settlement.korenet-dev.svc.cluster.local"
)
SIGNOFF_URL = f"{SETTLEMENT_BASE.rstrip('/')}/api/escrow/ops/settlement/sign-off"

EVIDENCE_DIR = Path(
    os.getenv("KORENET_PAYROLL_EVIDENCE_DIR")
    or (
        Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")) / "payroll_settlement"
        if os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
        else REPO / "deployments" / "payroll_settlement"
    )
)
ROLE_RE = re.compile(r"^(Treasury_Signer|Legal_Signer)$")


def _params() -> dict:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "")
    if not raw:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise RuntimeError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parsed


def _mint_jwt() -> str | None:
    import base64
    import hashlib
    import hmac

    secret = os.getenv("KORENET_JWT_SECRET", "")
    if not secret:
        token = os.getenv("KORENET_PAYROLL_DISPATCH_JWT", "").strip()
        return token or None
    if secret.startswith("base64:"):
        key = base64.b64decode(secret[len("base64:"):])
    else:
        key = secret.encode("utf-8")
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": "payroll-batch-signoff",
        "name": "payroll-batch-signoff",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "role": "superadmin",
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "scope": "korenet.fleet.onboard",
    }

    def b64(d: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")

    signing = f"{b64(header)}.{b64(payload)}"
    sig = hmac.new(key, signing.encode(), hashlib.sha256).digest()
    return f"{signing}.{base64.urlsafe_b64encode(sig).decode().rstrip('=')}"


def _post_signoff(escrow_id: str, role: str, name: str, email: str, token: str) -> dict:
    # W6-PY-EXEC: durable claim BEFORE the sign-off POST.
    payment_id = f"{RUNBOOK_ID}:{escrow_id}:{role}"
    instruction = {"runbook": RUNBOOK_ID, "escrowId": escrow_id, "role": role}
    try:
        claim = _get_guard().claim(payment_id, instruction,
                                   channel="escrow-signoff")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        return {"http": None, "idempotency_blocked": type(exc).__name__,
                "body": {"error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"}}
    if claim.status == "duplicate":
        return {"http": None, "dedupe_skipped": True,
                "body": {"success": True, "dedupeSkipped": True,
                         "note": "sign-off already submitted and acknowledged"}}
    if claim.status == "indeterminate":
        return {"http": None, "idempotency_blocked": "IndeterminateSubmission",
                "body": {"error": ("prior sign-off attempt outcome unknown — "
                                   "reconcile, never auto-resubmit")}}

    body = {
        "escrowId": escrow_id,
        "signerName": name,
        "signerRole": role,
        "signerEmail": email,
        "timestamp": str(int(time.time())),
        "autoApprove": False,
    }
    req = urllib.request.Request(
        SIGNOFF_URL,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-KoreNet-Trace-Id": f"ID-SIGNOFF-{uuid.uuid4()}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            result = {
                "http": resp.status,
                "body": json.loads(resp.read().decode() or "{}"),
            }
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode() or "{}")
        except Exception:
            detail = {}
        result = {"http": e.code, "body": detail}
    except Exception as exc:
        result = {"http": None, "error": str(exc)}

    # W6-PY-EXEC: record the sign-off outcome on the durable claim.
    _http = result.get("http")
    if isinstance(_http, int) and 200 <= _http < 300:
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
    return result


def _pending_rows(cur, pay_period: str, limit: int | None):
    cur.execute(
        '''SELECT "EscrowId","Amount","Currency","Purpose","TreasurySignature","LegalSignature"
           FROM "EscrowSettlements"
           WHERE "Purpose" LIKE ?
           ORDER BY "InitiatedAt"''',
        (f"PAYROLL%{pay_period}%",),
    )
    rows = []
    for escrow_id, amount, currency, purpose, tsig, lsig in cur.fetchall():
        rows.append(
            {
                "escrowId": escrow_id,
                "amount": float(amount),
                "currency": currency,
                "purpose": purpose,
                "needsTreasury": not tsig,
                "needsLegal": not lsig,
            }
        )
    return rows[:limit] if limit else rows


def main() -> int:
    params = _params()
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")

    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        print(json.dumps({"status": "FAILED_CLOSED", "reason": "runbook id mismatch"}))
        return 1
    if os.getenv("KORENET_CONFIRMATION_PHRASE", "") != REQUIRED_CONFIRMATION:
        print(
            json.dumps(
                {"status": "FAILED_CLOSED", "reason": "confirmation phrase mismatch"}
            )
        )
        return 1
    intent = params.get("executionIntentObject")
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "PAYROLL_BATCH_DUAL_SIGNOFF"
        or intent.get("verificationOnly") is not False
        or intent.get("movesMoney") is not True
    ):
        print(
            json.dumps(
                {"status": "FAILED_CLOSED", "reason": "executionIntentObject invalid"}
            )
        )
        return 1

    pay_period = str(params.get("payPeriod") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}", pay_period):
        print(
            json.dumps(
                {"status": "FAILED_CLOSED", "reason": "payPeriod must be YYYY-MM"}
            )
        )
        return 1
    treasury = params.get("treasurySigner") or {}
    legal = params.get("legalSigner") or {}
    t_name, t_mail = str(treasury.get("name") or ""), str(treasury.get("email") or "")
    l_name, l_mail = str(legal.get("name") or ""), str(legal.get("email") or "")
    if not (t_name and t_mail and l_name and l_mail):
        print(
            json.dumps(
                {
                    "status": "FAILED_CLOSED",
                    "reason": "treasurySigner/legalSigner name+email required",
                }
            )
        )
        return 1
    if (
        t_mail.lower() == l_mail.lower()
        or t_name.strip().lower() == l_name.strip().lower()
    ):
        print(
            json.dumps(
                {
                    "status": "FAILED_CLOSED",
                    "reason": "signer identities must be distinct",
                }
            )
        )
        return 1
    execute = params.get("execute") is True
    limit = params.get("maxSettlements")
    limit = int(limit) if limit else None

    token = _mint_jwt()
    if execute and not token:
        print(
            json.dumps(
                {
                    "status": "FAILED_CLOSED",
                    "reason": "no bearer credential (KORENET_PAYROLL_DISPATCH_JWT / KORENET_JWT_SECRET)",
                }
            )
        )
        return 1

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    conn = _sql_connect(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))
    cur = conn.cursor()
    rows = _pending_rows(cur, pay_period, limit)
    actionable = [r for r in rows if r["needsTreasury"] or r["needsLegal"]]

    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "payPeriod": pay_period,
        "matched": len(rows),
        "actionable": len(actionable),
        "treasurySigner": t_name,
        "legalSigner": l_name,
        "execute": execute,
        "autoApprove": False,
        "status": "SIGNOFF_PLAN",
    }
    if not execute:
        plan["sample"] = actionable[:10]
        print(json.dumps(plan, indent=2))
        return 0

    marker_dir = EVIDENCE_DIR / pay_period / "signoff"
    marker_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []

    def sign(row: dict) -> dict:
        escrow_id = row["escrowId"]
        marker = marker_dir / f"signed-{escrow_id.replace('/', '_')}.json"
        if marker.exists():
            return {**row, "skipped": "already-signed"}
        out = {"escrowId": escrow_id, "steps": {}}
        if row["needsTreasury"]:
            out["steps"]["treasury"] = _post_signoff(
                escrow_id, "Treasury_Signer", t_name, t_mail, token
            )
        if row["needsLegal"]:
            out["steps"]["legal"] = _post_signoff(
                escrow_id, "Legal_Signer", l_name, l_mail, token
            )
        ok = all(
            (
                s.get("dedupe_skipped")
                or (
                    s.get("http") == 200
                    and s.get("body", {}).get("success")
                    and not s.get("body", {}).get("errorMessage")
                )
            )
            for s in out["steps"].values()
        )
        out["status"] = (
            "DUAL_SIGNED"
            if ok and len(out["steps"]) == 2
            else (
                "PARTIAL"
                if any(s.get("http") == 200 for s in out["steps"].values())
                else "FAILED"
            )
        )
        marker.write_text(json.dumps(out, indent=2, default=str))
        return out

    with ThreadPoolExecutor(max_workers=2) as pool:
        for res in pool.map(sign, actionable):
            results.append(res)
            print(
                f"[{len(results)}/{len(actionable)}] {res['escrowId']} -> {res.get('status')}",
                flush=True,
            )

    summary = {
        **plan,
        "status": "BATCH_SIGNOFF_COMPLETE",
        "dualSigned": sum(1 for r in results if r.get("status") == "DUAL_SIGNED"),
        "partial": sum(1 for r in results if r.get("status") == "PARTIAL"),
        "failed": sum(1 for r in results if r.get("status") == "FAILED"),
        "skipped": sum(1 for r in results if r.get("skipped")),
        "dedupeSkipped": sum(
            1 for r in results
            for s in (r.get("steps") or {}).values()
            if s.get("dedupe_skipped")
        ),
        "idempotencyBlocked": sum(
            1 for r in results
            for s in (r.get("steps") or {}).values()
            if s.get("idempotency_blocked")
        ),
        # Canonical truth label: dual sign-off advances the escrow toward
        # release but moves no funds — internal governance state only.
        "canonicalEvidenceClass": None,
        "truthNote": (
            "sign-off submissions are governance state changes; they are "
            "not settlement, destination-posting, or beneficiary-credit "
            "evidence"
        ),
    }

    # W6-PY-EXEC: durable internal outcome decision for this sign-off batch.
    _blocked = summary["idempotencyBlocked"]
    _bad = summary["failed"] + _blocked
    record_script_decision(
        scope=f"{RUNBOOK_ID}:{pay_period}",
        decision="fail_closed" if _bad else "accept_for_purpose",
        rule_id="payroll_dual_signoff_batch.run",
        evidence_ref=correlation_id if not _bad else "",
        next_authorised_action=(
            "escrows advanced toward release pending the separate governed "
            "release step; no funds moved by this runbook"
            if not _bad
            else "do not resubmit; reconcile blocked/failed sign-offs and "
            "remediate before retry"
        ),
        service="rb_payroll_dual_signoff_batch_001",
    )
    try:
        pack = (
            EVIDENCE_DIR
            / f"payroll-signoff-{pay_period}-{correlation_id or 'manual'}.json"
        )
        pack.write_text(
            json.dumps({**summary, "results": results}, indent=2, default=str)
        )
        summary["evidencePack"] = str(pack)
    except OSError as exc:
        summary["evidenceWriteError"] = str(exc)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
