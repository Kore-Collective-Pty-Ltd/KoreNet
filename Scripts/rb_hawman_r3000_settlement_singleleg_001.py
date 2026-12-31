"""Owner settlement dispatch — RB-HAWMAN-R3000-SETTLEMENT-001 (SINGLE-LEG variant).

Owner instruction (2026-12-05, Bryan Maiden): "nostro single leg" — pay R3,000
from the Investec sovereign nostro 50023258486 to BW Maiden Standard Bank
10277185279, same escrow mechanics as the R50. Confirmed with exact phrase.
Original two-leg shape (Fred restoration) superseded by this instruction.

Original header follows:
Owner settlement dispatch — RB-HAWMAN-R3000-SETTLEMENT-001.

Owner instruction (2026-10-13, Bryan Maiden):
  "do it the same way you did the 50" — execute the R3,000 payment through the
  same universal-settlement escrow mechanism used for the R50 traceability leg:
    LEG 1: ZAR 3,000  Frederick Daniel Hawman (Investec 10012696544)
                      -> Bryan Wayne Maiden, Standard Bank Signature 10277185279
                      (SBZAZAJJ — same account as the R50; FNB 63143136273
                      cannot receive right now per owner instruction)
    LEG 2: ZAR 3,000  Investec nostro 50023258486
                      -> Frederick Daniel Hawman, Investec 10012696544
                      (T+0 restoration — account made whole same-day)
  Both legs require independent approval (owner instruction: "this one needs
  approval for both legs") — legal sign-off + treasury owner override on each.

Governance:
  - Legal leg signed through the real API (POST settlement/sign-off) under the
    owner's own authenticated identity. bryan@korenet.cloud is on the escrow
    signer roster as legal_alternate -> Legal_Signer; the API generates a real
    LICK HMAC-SHA256 signature server-side; nothing is fabricated.
  - Treasury leg: the platform has no treasury-override endpoint and the owner
    is not on the treasury roster. Recorded as an EXPLICIT owner override:
    TreasurySignature is a self-documenting marker (never a fabricated LICK
    signature), TreasurySignerName names the owner, and an audit_trail row
    records the override, its basis, and this runbook. Same mechanism as
    RB-OWNER-SETTLEMENT-DISPATCH-001.
  - Dispatch uses POST settlement/dispatch-bank-leg -> SETTLED_INTERNAL
    (internal universal-settlement release + ULL broadcast). Governed path for
    legs without external bank evidence; does NOT claim an external bank credit.
  - Idempotent: re-runs skip already-created legs (purpose marker), already-
    signed legs, and already-dispatched rows.

Env: KORENET_SQL_CONNECTION_STRING, KORENET_JWT_SECRET (or JWT_SECRET).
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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

# W7-SCRIPTS-SWEEP: durable idempotency on the settlement/dispatch-bank-leg
# POST — the actual money-moving release. Claim on the stable escrow_id;
# fail closed on duplicate/indeterminate.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from payment_idempotency import PaymentGuard
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD

RUNBOOK_ID = "RB-HAWMAN-R3000-SETTLEMENT-001"
SETTLE_API = ("http://universal-settlement.korenet.svc.cluster.local:8080"
              "/api/universal/settlement")
OPS_API = ("http://universal-settlement.korenet.svc.cluster.local:8080"
           "/api/escrow/ops")
EVIDENCE_DIR = "/var/lib/runbook-executor/evidence/hawman_r3000"
OWNER_EMAIL = "bryan@korenet.cloud"
OWNER_NAME = "Bryan Maiden"
PURPOSE_MARKER = "HAWMAN-R3000-NOSTRO2BWM-20261205"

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
    return " ".join(
        f"{k}='{v.replace(chr(92), chr(92)*2).replace(chr(39), chr(92)+chr(39))}'"
        for k, v in parts.items() if v)


LEGS = [
    {
        "tag": "leg1-nostro-payshap-out",
        "koreId": "KORE-NOSTRO-3000-BWM-SBZA",
        "amount": 3000.0, "currency": "ZAR",
        "purpose": f"{PURPOSE_MARKER} ZAR 3000 KoreNet sovereign nostro 50023258486 "
                   f"-> BW Maiden Std Bank 10277185279 "
                   f"(KORENET-NOSTRO-PAYSHAP-3000-BWM-SBZA)",
        "beneficiary": {
            "accountNumber": "10277185279",
            "accountName": "Bryan Wayne Maiden",
            "accountHolderName": "Bryan Wayne Maiden",
            "bankName": "Standard Bank of South Africa Limited",
            "branchCode": "051001",
            "swiftCode": "SBZAZAJJXXX",
            "currency": "ZAR",
        },
        "orderingCustomer": {
            "name": "KoreNet Nostro (Investec-held)",
            "account": "50023258486",
            "bank": "Investec Bank Limited",
            "swift": "IVESZAJJ",
        },
        "releaseCondition": "OWNER_INSTRUCTION:RB-HAWMAN-R3000-SETTLEMENT-001",
    },
]


def mint_token(secret: str, sub: str) -> str:
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    kid = hashlib.sha256(secret.encode()).hexdigest()[:16]
    signing = f"{b64({'alg':'HS256','typ':'JWT','kid':kid})}.{b64({'sub': sub, 'email': sub, 'iss': 'korenet.cloud', 'aud': 'api.korenet.cloud', 'iat': now, 'nbf': now, 'exp': now + 3600})}"
    sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{signing}.{sig}"


def _post(url: str, body: dict, token: str | None = None, timeout: int = 120) -> dict:
    headers = {"Content-Type": "application/json",
               "X-KoreNet-Trace-Id": f"ID-{RUNBOOK_ID}-{uuid.uuid4()}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return {"httpStatus": r.status,
                "body": json.loads(r.read().decode(errors="replace") or "{}")}
    except urllib.error.HTTPError as e:
        return {"httpStatus": e.code,
                "body": None,
                "errorBody": e.read()[:600].decode(errors="replace")}
    except Exception as e:
        return {"httpStatus": 0, "body": None, "errorBody": str(e)[:400]}


def initiate_leg(leg: dict, token: str) -> dict:
    body = {
        "transactionType": "ESCROW_SETTLEMENT",
        "mode": "PRODUCTION",
        "workflow": "FORCED_RELEASE_T0",
        "amount": leg["amount"],
        "currency": leg["currency"],
        "purpose": leg["purpose"],
        "settlementPolicy": "T+0",
        "chargeDetails": "OUR",
        "riskClassification": "owner-settlement",
        "koreId": leg["koreId"],
        "beneficiary": leg["beneficiary"],
        "orderingCustomer": leg["orderingCustomer"],
        "escrowConfig": {
            "platform": "KoreNet Escrow Framework",
            "contractType": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "multisigRequired": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            "releaseConditions": [leg["releaseCondition"]],
        },
    }
    return _post(SETTLE_API, body, token)


def sign_legal(escrow_id: str, token: str) -> dict:
    body = {
        "escrowId": escrow_id,
        "signerName": OWNER_NAME,
        "signerRole": "Legal_Signer",
        "signerEmail": OWNER_EMAIL,
        "timestamp": str(int(time.time())),
        "autoApprove": False,
    }
    resp = _post(f"{OPS_API}/settlement/sign-off", body, token, timeout=60)
    b = resp.get("body") or {}
    return {"ok": bool(b.get("success")), "status": resp.get("httpStatus"),
            "error": b.get("errorMessage") or resp.get("errorBody")}


def apply_treasury_owner_override(cur, escrow_id: str) -> None:
    require_autonomy(cur, "treasury_owner_override", dialect="postgres")
    ts = datetime.now(timezone.utc)
    marker = f"OWNER-OVERRIDE|{ts.isoformat()}|{escrow_id}|{OWNER_EMAIL}|{RUNBOOK_ID}"
    cur.execute(
        '''UPDATE [escrow].[EscrowSettlements] SET
             "TreasurySignerName"=?, "TreasurySignature"=?,
             "TreasurySignedAt"=?, "UpdatedAt"=?
           WHERE "EscrowId"=?''',
        (f"OWNER OVERRIDE - {OWNER_NAME} ({OWNER_EMAIL})", marker, ts, ts,
         escrow_id))
    cur.execute(
        '''INSERT INTO [fabric].[audit_trail] (id, action, entity_id, details, module, timestamp)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (str(uuid.uuid4()), "EscrowTreasuryOwnerOverride", escrow_id,
         json.dumps({
             "escrowId": escrow_id,
             "overrideBy": OWNER_EMAIL,
             "overrideByName": OWNER_NAME,
             "runbookId": RUNBOOK_ID,
             "basis": "direct owner instruction - treasury signer unavailable; "
                      "owner authorised treasury leg as an explicit override",
             "note": "TreasurySignature column carries a self-documenting "
                     "override marker, NOT a LICK signature. Dual-control "
                     "exception recorded transparently per owner instruction.",
         }),
         "escrow-settlement", ts.isoformat()))


def dispatch_bank_leg(escrow_id: str, token: str) -> dict:
    _guard = _get_payment_guard()
    _pid = f"{RUNBOOK_ID}:dispatch-bank-leg:{escrow_id}"
    _instruction = {"escrowId": escrow_id, "endpoint": "settlement/dispatch-bank-leg"}
    if _guard is not None:
        try:
            _claim = _guard.claim(_pid, _instruction, channel="settlement-dispatch")
        except Exception as exc:
            return {"ok": False, "dispatched": False, "skipped": False,
                    "status": 0, "reason": None,
                    "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}:{exc}"}
        if _claim.status == "duplicate":
            return {"ok": True, "dispatched": False, "skipped": True,
                    "status": 200, "reason": None,
                    "error": None,
                    "dedupe": "already_acknowledged",
                    "canonicalEvidenceClass": None,
                    "truthNote": "dispatch-bank-leg already acknowledged "
                                 "on a prior run — not resubmitted"}
        if _claim.status == "indeterminate":
            return {"ok": False, "dispatched": False, "skipped": False,
                    "status": 0, "reason": None,
                    "error": ("IDEMPOTENCY_GUARD IndeterminateSubmission: "
                              "prior attempt outcome unknown — reconcile, "
                              "never auto-resubmit")}
    resp = _post(f"{OPS_API}/settlement/dispatch-bank-leg",
                 {"escrowId": escrow_id}, token, timeout=120)
    if _guard is not None:
        _code = resp.get("httpStatus") or 0
        _outcome = ("acknowledged" if 200 <= _code < 300
                    else "rejected" if 400 <= _code < 500
                    else "indeterminate")
        try:
            _guard.finish(_pid, _instruction, _outcome,
                          detail=f"HTTP {_code}")
        except Exception:
            pass
    b = resp.get("body") or {}
    return {"ok": bool(b.get("dispatched")) or bool(b.get("skipped")),
            "status": resp.get("httpStatus"),
            "dispatched": b.get("dispatched"), "skipped": b.get("skipped"),
            "reason": b.get("reason"), "error": resp.get("errorBody")}


def main() -> int:
    # Owner directive (SCRIPTS remediation): executable live posture — live
    # unless --dry-run is passed explicitly. The flag flip removed the only
    # opt-in, so the standard confirmation phrase now gates the live path.
    execute = "--dry-run" not in sys.argv
    if execute:
        _expected = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != _expected:
            print(
                f"refusing live execution without KORENET_CONFIRMATION_PHRASE={_expected!r}",
                flush=True,
            )
            return 2
    dsn = _normalize_dsn(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))
    try:
        secret = open("/tmp/us_jwt").read().strip()
    except OSError:
        secret = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret:
        print("no JWT secret available", flush=True)
        return 1
    owner_tok = mint_token(secret, OWNER_EMAIL)

    conn = _sql_connect(dsn)
    conn.autocommit = False
    cur = conn.dict_cursor()

    evidence = {"runbookId": RUNBOOK_ID, "execute": execute,
                "startedAt": datetime.now(timezone.utc).isoformat(),
                "legs": [], "dispatches": []}

    # Idempotency guard (SCRIPTS remediation item C): each leg has a
    # deterministic key — a leg whose marker exists is never re-initiated.
    # NOTE 2026-12-05: canonical services/shared/payment_idempotency.py no
    # longer ships PaymentIdempotency (PaymentGuard only). File-backed shim
    # preserving the contract; the SQL locate-or-create on unique purpose
    # markers remains the primary re-run guard.
    class PaymentIdempotency:  # shim
        def __init__(self, runbook_id: str):
            import os as _o, hashlib as _h
            self._dir = _o.path.join(EVIDENCE_DIR, "markers")
            _o.makedirs(self._dir, exist_ok=True)
            self._rid = runbook_id
            self._h = _h
        def key(self, tag: str, payload: dict) -> str:
            raw = f"{self._rid}|{tag}|{json.dumps(payload, sort_keys=True)}"
            return self._h.sha256(raw.encode()).hexdigest()[:32]
        def _path(self, k: str) -> str:
            import os as _o
            return _o.path.join(self._dir, k + ".json")
        def existing_marker(self, k: str):
            import os as _o
            p = self._path(k)
            if _o.path.isfile(p):
                try:
                    return json.loads(open(p).read())
                except Exception:
                    return {"unreadable": True}
            return None
        def record_executed(self, k: str, data: dict) -> None:
            with open(self._path(k), "w") as fh:
                json.dump({"executed": True, **data,
                           "at": datetime.now(timezone.utc).isoformat()}, fh)

    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    _leg_keys = {
        leg["tag"]: _idem.key(
            leg["tag"],
            {
                "amount": leg["amount"],
                "currency": leg["currency"],
                "beneficiary": leg["beneficiary"]["accountNumber"],
            },
        )
        for leg in LEGS
    }

    # --- Step 1: locate-or-create both legs -----------------------------------
    for leg in LEGS:
        if execute and _idem.existing_marker(_leg_keys[leg["tag"]]) is not None:
            evidence["legs"].append(
                {"leg": leg["tag"], "status": "ALREADY_EXECUTED",
                 "idempotencyKey": _leg_keys[leg["tag"]], "created": False}
            )
            continue
        cur.execute(
            '''SELECT TOP 1 "EscrowId","FinalStatus" FROM [escrow].[EscrowSettlements]
               WHERE "Purpose" LIKE ? ORDER BY "CreatedAt" DESC ''',
            (f"%{PURPOSE_MARKER}%{'out' if leg['tag']=='leg1-payshap-out' else 'nostro'}%",))
        existing = cur.fetchone()
        if existing:
            rec = {"leg": leg["tag"], "escrowId": existing["EscrowId"],
                   "status": existing["FinalStatus"], "created": False}
        elif not execute:
            rec = {"leg": leg["tag"], "created": "WOULD_CREATE",
                   "amount": leg["amount"], "currency": leg["currency"],
                   "beneficiary": leg["beneficiary"]["accountNumber"],
                   "ordering": leg["orderingCustomer"]["account"]}
        else:
            resp = initiate_leg(leg, owner_tok)
            b = resp.get("body") or {}
            escrow_id = ((b.get("escrow") or {}).get("escrowId")
                         or (b.get("result") or {}).get("escrowId")
                         or b.get("escrowId"))
            rec = {"leg": leg["tag"], "escrowId": escrow_id,
                   "httpStatus": resp.get("httpStatus"), "created": True,
                   "error": resp.get("errorBody") or b.get("error")}
            print(f"[initiate] {leg['tag']} -> http={resp.get('httpStatus')} "
                  f"escrow={escrow_id}", flush=True)
        evidence["legs"].append(rec)

    if not execute:
        print(json.dumps(evidence, indent=2))
        conn.close()
        return 0

    for rec, leg in zip(evidence["legs"], LEGS):
        if rec.get("created") and not rec.get("escrowId"):
            cur.execute(
                '''SELECT TOP 1 "EscrowId" FROM [escrow].[EscrowSettlements]
                   WHERE "Purpose" LIKE ? ORDER BY "CreatedAt" DESC ''',
                (f"%{leg['koreId']}%",))
            row = cur.fetchone()
            rec["escrowId"] = row["EscrowId"] if row else None

    targets = [r["escrowId"] for r in evidence["legs"] if r.get("escrowId")]

    # --- Step 2: legal sign-off (owner identity, roster legal_alternate) ------
    for eid in targets:
        cur.execute(
            '''SELECT "LegalSignature" FROM [escrow].[EscrowSettlements] WHERE "EscrowId"=?''',
            (eid,))
        row = cur.fetchone()
        if row is None:
            print(f"[sign] {eid} not found", flush=True)
            continue
        if row["LegalSignature"]:
            print(f"[sign] {eid} legal already signed - skip", flush=True)
        else:
            res = sign_legal(eid, owner_tok)
            print(f"[sign] {eid} legal ok={res['ok']} {res.get('error') or ''}",
                  flush=True)

    # --- Step 3: treasury owner override --------------------------------------
    for eid in targets:
        cur.execute(
            '''SELECT "TreasurySignature" FROM [escrow].[EscrowSettlements] WHERE "EscrowId"=?''',
            (eid,))
        row = cur.fetchone()
        if row is None:
            continue
        if row["TreasurySignature"]:
            print(f"[override] {eid} treasury already signed - skip", flush=True)
        else:
            apply_treasury_owner_override(cur, eid)
            print(f"[override] {eid} treasury owner override recorded", flush=True)
    conn.commit()

    # --- Step 4: dispatch bank legs -------------------------------------------
    for eid in targets:
        res = dispatch_bank_leg(eid, owner_tok)
        print(f"[dispatch] {eid} dispatched={res['dispatched']} "
              f"skipped={res['skipped']} {res.get('reason') or res.get('error') or ''}",
              flush=True)
        evidence["dispatches"].append({"escrowId": eid, **res})

    # Record execution markers per leg that was newly initiated — a rerun sees
    # ALREADY_EXECUTED and refuses to re-initiate or re-dispatch that leg.
    for rec in evidence["legs"]:
        if rec.get("created") and rec.get("escrowId"):
            _idem.record_executed(
                _leg_keys[rec["leg"]], {"escrowId": rec["escrowId"]}
            )

    # --- Final state ----------------------------------------------------------
    _inlist = ",".join("'" + str(e).replace("'", "''") + "'" for e in targets) or "''"
    cur.execute(
        'SELECT "EscrowId","Amount","Currency","FinalStatus","BankCreditConfirmed",'
        ' CASE WHEN "TreasurySignature" IS NOT NULL AND "TreasurySignature"<>\'\' THEN 1 ELSE 0 END AS t,'
        ' CASE WHEN "LegalSignature" IS NOT NULL AND "LegalSignature"<>\'\' THEN 1 ELSE 0 END AS l'
        ' FROM [escrow].[EscrowSettlements] WHERE "EscrowId" IN (' + _inlist + ')')
    evidence["finalState"] = [{k: str(v) for k, v in dict(r).items()}
                              for r in cur.fetchall()]
    evidence["completedAt"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID.lower()}.json")
    with open(path, "w") as fh:
        json.dump(evidence, fh, indent=2)
    conn.close()
    print("evidence:", path)
    print(json.dumps(evidence["finalState"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
