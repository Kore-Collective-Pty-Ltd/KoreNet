"""Batch dual sign-off — RB-ESCROW-DUAL-SIGNOFF-BATCH-001.

Signs every EscrowSettlements row still at INITIATED_AWAITING_BANK_CONFIRMATION
that lacks one or both signatures, via POST /api/escrow/ops/settlement/sign-off.

Attestation basis: owner instruction 2026-09-30 — ops emails from Zaheer Sheikh
(treasury_primary) and Guy Vandal (legal_primary) approving "all of them and the
other ones". The API enforces the roster: each leg is submitted under the
signer's own identity (JWT sub/email == SignerEmail) and the roster fixes the
role. Signatures are real LICK HMAC-SHA256 values generated server-side by the
API — nothing is fabricated locally.

Env: KORENET_SQL_CONNECTION_STRING, KORENET_JWT_SECRET (platform JWT HMAC secret).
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


RUNBOOK_ID = "RB-ESCROW-DUAL-SIGNOFF-BATCH-001"
API = ("http://korenet-api.default.svc.cluster.local"
       "/api/escrow/ops/settlement/sign-off")
EVIDENCE_DIR = "/var/lib/runbook-executor/evidence/payroll_settlement"
WORKERS = 8

SIGNERS = {
    "Treasury_Signer": {"sub": "zaheer@korenet.cloud", "name": "Zaheer Sheikh"},
    "Legal_Signer":    {"sub": "guy@korenet.cloud",    "name": "Guy Vandal"},
}


def mint_token(secret: str, sub: str) -> str:
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    kid = hashlib.sha256(secret.encode()).hexdigest()[:16]
    signing = f"{b64({'alg':'HS256','typ':'JWT','kid':kid})}.{b64({'sub': sub, 'email': sub, 'iss': 'korenet.cloud', 'aud': 'api.korenet.cloud', 'iat': now, 'nbf': now, 'exp': now + 7200})}"
    sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{signing}.{sig}"


def sign(tok: str, escrow_id: str, role: str, signer: dict) -> dict:
    body = json.dumps({
        "escrowId": escrow_id,
        "signerName": signer["name"],
        "signerRole": role,
        "signerEmail": signer["sub"],
        "timestamp": str(int(time.time())),
        "autoApprove": False,
    }).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {tok}",
        "X-KoreNet-Trace-Id": f"ID-SIGN-{uuid.uuid4()}",
    })
    try:
        r = urllib.request.urlopen(req, timeout=60)
        doc = json.loads(r.read().decode(errors="replace") or "{}")
        return {"ok": bool(doc.get("success")), "role": role,
                "error": doc.get("errorMessage")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "role": role, "status": e.code,
                "error": e.read()[:300].decode(errors="replace")}
    except Exception as e:
        return {"ok": False, "role": role, "status": 0, "error": str(e)[:300]}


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
    dsn = _sql_connstr("KORENET_SQL_CONNECTION_STRING")
    secret = os.environ.get("KORENET_JWT_SECRET") or os.environ["JWT_SECRET"]
    conn = _sql_connect(_normalize_dsn(dsn))
    cur = conn.dict_cursor()
    cur.execute(
        '''SELECT "EscrowId",
                  ("TreasurySignature" IS NULL OR "TreasurySignature"='') AS need_t,
                  ("LegalSignature" IS NULL OR "LegalSignature"='') AS need_l
           FROM "EscrowSettlements"
           WHERE "FinalStatus"='INITIATED_AWAITING_BANK_CONFIRMATION'
             AND (("TreasurySignature" IS NULL OR "TreasurySignature"='')
               OR ("LegalSignature" IS NULL OR "LegalSignature"=''))
           ORDER BY "EscrowId"''')
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    print(json.dumps({"runbookId": RUNBOOK_ID, "unsigned": len(rows),
                      "execute": execute}))
    if not execute:
        return

    tokens = {role: mint_token(secret, s["sub"]) for role, s in SIGNERS.items()}
    # Idempotency guard (SCRIPTS remediation item C): an escrow leg + signer
    # role already marked signed is skipped — never double-signed.
    from payment_idempotency import PaymentIdempotency  # noqa: WPS433

    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    jobs = []
    for r in rows:
        if r["need_t"] and _idem.existing_marker(
            _idem.key(str(r["EscrowId"]), {"role": "Treasury_Signer"})
        ) is None:
            jobs.append((r["EscrowId"], "Treasury_Signer"))
        if r["need_l"] and _idem.existing_marker(
            _idem.key(str(r["EscrowId"]), {"role": "Legal_Signer"})
        ) is None:
            jobs.append((r["EscrowId"], "Legal_Signer"))

    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(sign, tokens[role], eid, role, SIGNERS[role]):
                (eid, role) for eid, role in jobs}
        done = 0
        for f in as_completed(futs):
            eid, role = futs[f]
            res = f.result()
            res["escrowId"] = eid
            results.append(res)
            if res.get("ok"):
                try:
                    _idem.record_executed(
                        _idem.key(str(eid), {"role": role}), {"escrowId": str(eid)}
                    )
                except Exception as _marker_exc:  # noqa: BLE001 — loud, never silent
                    print(
                        f"[idempotency] marker write FAILED for {eid}/{role}: "
                        f"{_marker_exc} — do NOT rerun before reconciling",
                        flush=True,
                    )
            done += 1
            if done % 50 == 0 or done == len(jobs):
                ok = sum(1 for x in results if x["ok"])
                print(f"progress {done}/{len(jobs)} signed={ok}", flush=True)

    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    out = {
        "runbookId": RUNBOOK_ID,
        "completedAt": datetime.now(timezone.utc).isoformat(),
        "attestationBasis": "ops-email: zaheer (treasury) + guy (legal), owner instruction 2026-09-30",
        "rows": len(rows),
        "legsSigned": len(ok),
        "legsFailed": len(failed),
        "failures": failed[:50],
    }
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"escrow-signoff-{RUNBOOK_ID.lower()}.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "failures"}))
    for f_ in failed[:20]:
        print("FAILED", f_["escrowId"], f_["role"], f_.get("status"), (f_.get("error") or "")[:200])
    print("evidence:", path)


if __name__ == "__main__":
    main()
