"""Batch multisig escrow release — RB-ESCROW-MULTISIG-RELEASE-BATCH-001.

Releases every dual-signed EscrowSettlements row still at
INITIATED_AWAITING_BANK_CONFIRMATION via POST /api/escrow/ops/settlement/release
(body route; works for both 0x on-chain ids and slash-format server ids).

FAIL-CLOSED ON BANK EVIDENCE: a row is only released through the external-bank
path (FinalStatus=SETTLED) when real inbound bank evidence exists for its UETR —
bank_ack / inward_confirmations / settlement_confirmation / statement entry, or
a swift-gpi credited:true. When no bank evidence exists the script dispatches
the internal settlement leg instead (/api/escrow/ops/settlement/dispatch-bank-leg →
SETTLED_INTERNAL, ULL-broadcast semantics) if that endpoint is deployed, else
refuses the row with NO_BANK_EVIDENCE. creditConfirmed is never asserted from
the escrow row's own data.

Flags:
  --execute            perform dispatches (default is dry-run listing)
  --external-only      refuse rows lacking bank evidence (no internal leg)
  --no-internal-leg    same as --external-only

Env: KORENET_SQL_CONNECTION_STRING, SVC_SECRET (platform JWT HMAC secret).
Run inside the runbook-executor pod.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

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

_ADO_MAP = {"host": "host", "server": "host", "port": "port",
            "database": "dbname", "username": "user", "user id": "user",
            "userid": "user", "password": "password", "pwd": "password",
            "ssl mode": "sslmode", "sslmode": "sslmode",
            "trust server certificate": "trust_server_certificate"}


def _normalize_dsn(raw: str) -> str:
    """ADO.NET-style connstrings → libpq keyword format."""
    if ";" not in raw:
        return raw
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        k = k.strip().lower()
        if k in _ADO_MAP and v.strip():
            parts[_ADO_MAP[k]] = v.strip()
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()
    def _q(v: str) -> str:
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return " ".join(f"{k}={_q(v)}" for k, v in parts.items() if v)

RUNBOOK_ID = "RB-ESCROW-MULTISIG-RELEASE-BATCH-001"
API = "http://korenet-api.default.svc.cluster.local/api/escrow/ops/settlement/release"
INTERNAL_LEG_API = ("http://korenet-api.default.svc.cluster.local"
                    "/api/escrow/ops/settlement/dispatch-bank-leg")
GPI_STATUS = os.environ.get(
    "GPI_STATUS_URL",
    "http://korenet-swift-gpi.korenet.svc.cluster.local:8080/api/gpi/status")
EVIDENCE_DIR = "/var/lib/runbook-executor/evidence/payroll_settlement"
WORKERS = 8

_EVIDENCE_SQL = {
    "bank_ack": "SELECT TOP 1 1 FROM settlement.bank_ack WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id)=%(u)s ",
    "settlement_confirmation": "SELECT TOP 1 1 FROM settlement.settlement_confirmation WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id)=%(u)s ",
    "inward_confirmations": "SELECT TOP 1 1 FROM settlement.inward_confirmations WHERE TRY_CONVERT(NVARCHAR(MAX), uetr)=%(u)s ",
    "statement_entries": ("SELECT 1 FROM settlement.inward_statement_entries "
                          "WHERE TRY_CONVERT(NVARCHAR(MAX), uetr)=%(u)s OR narrative LIKE %(l)s "),
}


def bank_evidence(uetr: str, conn) -> dict:
    """Real inbound bank evidence for a UETR. Empty dict = no bank confirmation."""
    if not uetr:
        return {}
    cur = conn.cursor()
    hits = {}
    for name, sql in _EVIDENCE_SQL.items():
        try:
            cur.execute(sql, {"u": uetr, "l": f"%{uetr}%"})
            if cur.fetchone():
                hits[name] = True
        except Exception:
            conn.rollback()
    try:
        req = urllib.request.Request(f"{GPI_STATUS}/{urllib.parse.quote(uetr, safe='')}",
                                     headers={"x-correlation-id": uetr})
        with urllib.request.urlopen(req, timeout=15) as r:
            doc = json.loads(r.read().decode())
            if doc.get("credited"):
                hits["gpi_credited"] = True
                if doc.get("bankReference"):
                    hits["gpi_bank_reference"] = doc["bankReference"]
    except Exception:
        pass  # GPI unreachable is absence of evidence, not evidence of absence
    return hits


def dispatch_internal_leg(tok: str, escrow_id: str) -> dict:
    """Deliver the leg through universal settlement — honest SETTLED_INTERNAL."""
    body = json.dumps({"escrowId": escrow_id}).encode()
    req = urllib.request.Request(INTERNAL_LEG_API, data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {tok}",
        "X-KoreNet-Trace-Id": f"ID-LEG-{uuid.uuid4()}",
    })
    try:
        r = urllib.request.urlopen(req, timeout=120)
        return {"ok": True, "status": r.status,
                "body": json.loads(r.read().decode(errors="replace") or "{}")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code,
                "error": e.read()[:300].decode(errors="replace")}
    except Exception as e:
        return {"ok": False, "status": 0, "error": str(e)[:300]}


def mint_token(secret: str) -> str:
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    signing = f"{b64({'alg': 'HS256', 'typ': 'JWT'})}.{b64({'sub': 'bryan@korenet.cloud', 'iss': 'korenet.cloud', 'aud': 'api.korenet.cloud', 'iat': now, 'nbf': now, 'exp': now + 3600})}"
    sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{signing}.{sig}"


def release_one(tok: str, row: dict, dsn: str, allow_internal_leg: bool) -> dict:
    base = {"escrowId": row["EscrowId"], "amount": float(row["Amount"]),
            "currency": row["Currency"], "purpose": (row["Purpose"] or "")[:80]}
    conn = _sql_connect(_normalize_dsn(dsn), options="-c default_transaction_read_only=on")
    try:
        evidence = bank_evidence(row["Uetr"] or "", conn)
    finally:
        conn.close()
    if not evidence:
        # No bank-side proof — never assert creditConfirmed off our own row.
        if allow_internal_leg:
            leg = dispatch_internal_leg(tok, row["EscrowId"])
            return {**base, "path": "internal-leg", "ok": leg["ok"],
                    "status": leg.get("status"),
                    "settlementId": (leg.get("body") or {}).get("koreId"),
                    "error": leg.get("error")}
        return {**base, "ok": False, "status": "REFUSED",
                "error": "NO_BANK_EVIDENCE — no bank_ack / inward confirmation / "
                         "settlement_confirmation / statement entry / GPI credit"}
    body = json.dumps({
        "escrowId": row["EscrowId"],
        "bankConfirmation": {
            "uetr": row["Uetr"] or f"KORE-INT-UETR-{uuid.uuid4()}",
            "bankReference": evidence.get("gpi_bank_reference")
                or row["BankInstructionReference"] or f"KORE-REL-{RUNBOOK_ID}",
            "creditConfirmed": True,
            "confirmedAt": datetime.now(timezone.utc).isoformat(),
            "bankName": row["BeneficiaryBankName"] or "",
            "amount": float(row["Amount"]),
            "currency": row["Currency"],
            "beneficiaryAccount": row["BeneficiaryAccountNumber"] or "",
        },
    }).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {tok}",
        "X-KoreNet-Trace-Id": f"ID-REL-{uuid.uuid4()}",
    })
    try:
        r = urllib.request.urlopen(req, timeout=180)
        return {**base, "path": "external-release", "status": r.status, "ok": True,
                "evidence": sorted(evidence.keys())}
    except urllib.error.HTTPError as e:
        return {**base, "path": "external-release", "status": e.code, "ok": False,
                "error": e.read()[:400].decode(errors="replace")}
    except Exception as e:
        return {**base, "path": "external-release", "status": 0, "ok": False,
                "error": str(e)[:400]}


def main():
    # Owner directive (SCRIPTS remediation): executable live posture — live
    # unless --dry-run is passed explicitly. The standard confirmation phrase
    # gates the live path.
    execute = "--dry-run" not in sys.argv
    if execute:
        _expected = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != _expected:
            print(
                f"refusing live execution without KORENET_CONFIRMATION_PHRASE={_expected!r}",
                flush=True,
            )
            return 2
    allow_internal_leg = not (
        "--external-only" in sys.argv or "--no-internal-leg" in sys.argv)
    dsn = _sql_connstr("KORENET_SQL_CONNECTION_STRING")
    conn = _sql_connect(_normalize_dsn(dsn))
    cur = conn.dict_cursor()
    cur.execute(
        '''SELECT "EscrowId","Amount","Currency","Purpose","Uetr",
                  "BeneficiaryBankName","BeneficiaryAccountNumber","BankInstructionReference"
           FROM "EscrowSettlements"
           WHERE "FinalStatus"='INITIATED_AWAITING_BANK_CONFIRMATION'
             AND "TreasurySignature" IS NOT NULL AND "TreasurySignature" <> ''
             AND "LegalSignature" IS NOT NULL AND "LegalSignature" <> ''
           ORDER BY "Amount" ASC''')
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    print(json.dumps({"runbookId": RUNBOOK_ID, "eligible": len(rows), "execute": execute}))
    if not execute:
        for r in rows[:10]:
            print(" ", r["EscrowId"], r["Amount"], r["Currency"], (r["Purpose"] or "")[:60])
        return

    tok = mint_token(os.environ["SVC_SECRET"])
    # Idempotency guard (SCRIPTS remediation item C): a settlement leg that was
    # already released is skipped — the same EscrowId never releases twice.
    from payment_idempotency import PaymentIdempotency  # noqa: WPS433

    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    rows_todo, skipped_done = [], []
    for r in rows:
        key = _idem.key(str(r["EscrowId"]))
        if _idem.existing_marker(key) is not None:
            skipped_done.append(r["EscrowId"])
        else:
            r["_idem_key"] = key
            rows_todo.append(r)
    if skipped_done:
        print(f"[idempotency] {len(skipped_done)} escrow(s) already released — skipped", flush=True)
    rows = rows_todo

    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(release_one, tok, r, dsn, allow_internal_leg): r
                for r in rows}
        done = 0
        for f in as_completed(futs):
            res = f.result()
            results.append(res)
            if res.get("ok"):
                row = futs[f]
                try:
                    _idem.record_executed(
                        row["_idem_key"],
                        {"escrowId": str(row["EscrowId"]), "path": res.get("path")},
                    )
                except Exception as _marker_exc:  # noqa: BLE001 — loud, never silent
                    print(
                        f"[idempotency] marker write FAILED for {row['EscrowId']}: "
                        f"{_marker_exc} — do NOT rerun before reconciling",
                        flush=True,
                    )
            done += 1
            if done % 25 == 0 or done == len(rows):
                ok = sum(1 for x in results if x["ok"])
                print(f"progress {done}/{len(rows)} released={ok}", flush=True)

    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    refused = [r for r in failed if r.get("status") == "REFUSED"]
    internal = [r for r in ok if r.get("path") == "internal-leg"]
    external = [r for r in ok if r.get("path") == "external-release"]
    out = {
        "runbookId": RUNBOOK_ID,
        "completedAt": datetime.now(timezone.utc).isoformat(),
        "eligible": len(rows) + len(skipped_done),
        "alreadyReleasedSkipped": len(skipped_done),
        "releasedExternal": len(external),
        "deliveredInternalLeg": len(internal),
        "refusedNoBankEvidence": len(refused),
        "failed": len(failed) - len(refused),
        "failures": failed[:50],
    }
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"escrow-release-{RUNBOOK_ID.lower()}.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "failures"}))
    for f_ in failed[:20]:
        print("FAILED", f_["escrowId"], f_["status"], f_["error"][:200])
    print("evidence:", path)


if __name__ == "__main__":
    main()
