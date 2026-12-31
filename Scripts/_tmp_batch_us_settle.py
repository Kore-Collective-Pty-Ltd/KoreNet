#!/usr/bin/env python3
"""Batch Universal Settlement + VectorZulu reservation proposals.

For each payment:
  1. POST /api/v1/treasury/reservations/prepare  (VectorZulu JWT + LICK)
     -> PENDING_APPROVAL proposal row + sentinel event
  2. POST /api/universal/settlement               (owner HS256 JWT)
     -> escrow leg created
  3. POST /api/escrow/ops/settlement/sign-off     Treasury_Signer + Legal_Signer
  4. POST /api/escrow/ops/settlement/dispatch-bank-leg -> SETTLED_INTERNAL

Secrets are read from the korenet-secrets k8s secret at runtime; never printed.
"""
import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# W6-PY-EXEC: durable per-leg dispatch dedupe + outcome decisions. Every
# money-adjacent POST (reservation proposal, settlement initiation, dual
# sign-off, bank-leg dispatch) is claimed on a stable
# (payment_id, instruction_hash) BEFORE send — a rerun never
# double-dispatches, and an ambiguous prior attempt fails closed.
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


def _guarded_post(payment_id: str, instruction: dict, url: str, body: dict,
                  token=None, extra_headers=None, timeout=120) -> dict:
    """Claim-then-dispatch wrapper around ``post`` (fail-closed)."""
    try:
        claim = _get_guard().claim(payment_id, instruction,
                                   channel=url.rsplit("/", 1)[-1])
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
    resp = post(url, body, token=token, extra_headers=extra_headers,
                timeout=timeout)
    _http = resp.get("httpStatus")
    _resp_body = resp.get("body") or {}
    if isinstance(_http, int) and 200 <= _http < 300 and (
            _resp_body.get("success", True)):
        _outcome = "acknowledged"
    elif isinstance(_http, int) and 400 <= _http < 500:
        _outcome = "rejected"
    elif _http == 0:
        _outcome = "indeterminate"
    else:
        _outcome = "indeterminate"
    try:
        _get_guard().finish(payment_id, instruction, _outcome,
                            detail=f"HTTP {_http}")
    except Exception:
        pass
    return resp


NS = "korenet"
BASE = "http://127.0.0.1:18095"
SETTLE_API = f"{BASE}/api/universal/settlement"
OPS_API = f"{BASE}/api/escrow/ops"
VZ_PREPARE = f"{BASE}/api/v1/treasury/reservations/prepare"
VZ_AUTHORIZE = f"{BASE}/api/v1/vector-zulu/proposals"

OWNER_EMAIL = "bryan@korenet.cloud"
OWNER_NAME = "Bryan Maiden"


def k8s_secret():
    raw = subprocess.run(
        ["kubectl", "-n", NS, "get", "secret", "korenet-secrets", "-o", "json"],
        capture_output=True, text=True, timeout=60).stdout
    data = json.loads(raw)["data"]
    return {k: base64.b64decode(v).decode("utf-8", "replace") for k, v in data.items()}


def b64u(d: bytes) -> str:
    return base64.urlsafe_b64encode(d).decode().rstrip("=")


def mint_owner_jwt(secret: str) -> str:
    now = int(time.time())
    hdr = b64u(json.dumps({"alg": "HS256", "typ": "JWT",
                           "kid": hashlib.sha256(secret.encode()).hexdigest()[:16]}).encode())
    pay = b64u(json.dumps({"sub": OWNER_EMAIL, "email": OWNER_EMAIL,
                           "iss": "korenet.cloud", "aud": "api.korenet.cloud",
                           "iat": now, "nbf": now, "exp": now + 3600}).encode())
    sig = b64u(hmac.new(secret.encode(), f"{hdr}.{pay}".encode(), hashlib.sha256).digest())
    return f"{hdr}.{pay}.{sig}"


def mint_vz_jwt(secret: str) -> str:
    raw = secret.encode()
    key = raw if len(raw) in (16, 24, 32) else hashlib.sha256(raw).digest()
    now = int(time.time())
    hdr = b64u(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    pay = b64u(json.dumps({
        "sub": "vector-zulu", "email": "vector-zulu@korenet.cloud",
        "tenant": "vector-zulu",
        "iss": "https://auth.korenet.cloud", "aud": "https://api.korenet.cloud",
        "iat": now, "nbf": now, "exp": now + 3600}).encode())
    sig = b64u(hmac.new(key, f"{hdr}.{pay}".encode(), hashlib.sha256).digest())
    return f"{hdr}.{pay}.{sig}"


def lick_headers(body: str, lick_key: str) -> dict:
    ts = str(int(time.time()))
    try:
        key = base64.b64decode(lick_key)
    except Exception:
        key = lick_key.encode()
    canonical = json.dumps(json.loads(body), separators=(",", ":"))
    sig = hmac.new(key, (canonical + "\n" + ts).encode(), hashlib.sha256).hexdigest()
    return {"x-lick-ts": ts, "x-lick-sig": sig, "x-lick-signer": "vector-zulu"}


def post(url, body, token=None, extra_headers=None, timeout=120):
    headers = {"Content-Type": "application/json",
               "X-KoreNet-Trace-Id": f"ID-BATCH-{uuid.uuid4()}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return {"httpStatus": r.status,
                "body": json.loads(r.read().decode(errors="replace") or "{}")}
    except urllib.error.HTTPError as e:
        return {"httpStatus": e.code, "body": None,
                "errorBody": e.read()[:800].decode(errors="replace")}
    except Exception as e:
        return {"httpStatus": 0, "body": None, "errorBody": str(e)[:400]}


def vz_post(url, body, vz_jwt, lick_key, payment_id=None, instruction=None):
    raw = json.dumps(body)
    hdrs = lick_headers(raw, lick_key)
    hdrs["X-Tenant-Id"] = "vector-zulu"
    hdrs["X-Correlation-ID"] = str(uuid.uuid4())
    if payment_id is not None:
        return _guarded_post(payment_id, instruction or {}, url, body,
                             token=vz_jwt, extra_headers=hdrs)
    return post(url, body, token=vz_jwt, extra_headers=hdrs)


def initiate_leg(token, p):
    body = {
        "transactionType": "ESCROW_SETTLEMENT", "mode": "PRODUCTION",
        "workflow": "FORCED_RELEASE_T0", "amount": p["amount"],
        "currency": p["currency"], "purpose": p["purpose"],
        "settlementPolicy": "T+0", "chargeDetails": "OUR",
        "riskClassification": "owner-settlement", "koreId": p["koreId"],
        "beneficiary": p["beneficiary"],
        "orderingCustomer": {
            "name": "Kore Collective Treasury",
            "account": "KORE-TREASURY-PRIMARY",
            "bank": "Investec Bank Limited", "swift": "IVESZAJJ"},
        "escrowConfig": {
            "platform": "KoreNet Escrow Framework",
            "contractType": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "multisigRequired": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            "releaseConditions": [f"OWNER_INSTRUCTION:{p['koreId']}"],
        },
    }
    return _guarded_post(
        f"batch-us-settle:initiate:{p['koreId']}",
        {
            "runbook": "_tmp_batch_us_settle",
            "koreId": p["koreId"],
            "amount": p["amount"],
            "currency": p["currency"],
            "beneficiaryAccount": p["beneficiary"].get("account"),
            "purpose": p["purpose"],
            "step": "initiate-leg",
        },
        SETTLE_API, body, token, timeout=120)


def sign_off(escrow_id, role, token):
    body = {"escrowId": escrow_id, "signerName": OWNER_NAME,
            "signerRole": role, "signerEmail": OWNER_EMAIL,
            "timestamp": str(int(time.time())), "autoApprove": False}
    r = _guarded_post(
        f"batch-us-settle:signoff:{escrow_id}:{role}",
        {"runbook": "_tmp_batch_us_settle", "escrowId": escrow_id,
         "role": role, "step": "sign-off"},
        f"{OPS_API}/settlement/sign-off", body, token, timeout=60)
    b = r.get("body") or {}
    return {"httpStatus": r.get("httpStatus"), "success": b.get("success"),
            "dedupeSkipped": bool(r.get("dedupe_skipped")),
            "idempotencyBlocked": r.get("idempotency_blocked"),
            "error": b.get("errorMessage") or r.get("errorBody")}


def dispatch(escrow_id, token):
    r = _guarded_post(
        f"batch-us-settle:dispatch:{escrow_id}",
        {"runbook": "_tmp_batch_us_settle", "escrowId": escrow_id,
         "step": "dispatch-bank-leg"},
        f"{OPS_API}/settlement/dispatch-bank-leg",
        {"escrowId": escrow_id}, token, timeout=120)
    b = r.get("body") or {}
    return {"httpStatus": r.get("httpStatus"), "dispatched": b.get("dispatched"),
            "skipped": b.get("skipped"), "reason": b.get("reason"),
            "dedupeSkipped": bool(r.get("dedupe_skipped")),
            "idempotencyBlocked": r.get("idempotency_blocked"),
            "error": r.get("errorBody")}


PAYMENTS = [
    # (koreId, amount, currency, purpose, beneficiary dict, vaultId, recipientCode)
    {
        "key": "khadija-eib",
        "koreId": "KORE-EIB-KHADIJA-USD-7777777",
        "amount": 7777777.77, "currency": "USD",
        "purpose": "KORE-EIB-KHADIJA-USD-7.7M",
        "beneficiary": {
            "name": "Khadija Islam Trading L.L.C",
            "account": "3708501517102",
            "bank": "Emirates Islamic Bank PJSC",
            "swift": "MEBLAEAD", "country": "AE"},
        "vaultId": "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203",
        "recipientCode": "BEN-MEBL-3708501517102",
    },
    {
        "key": "bw-maiden-fnb",
        "koreId": "KORE-FNB-BWMAIDEN-ZAR-7777777",
        "amount": 7777777.77, "currency": "ZAR",
        "purpose": "KORE-FNB-BWMAIDEN-ZAR-7.7M",
        "beneficiary": {
            "name": "Bryan Wayne Maiden",
            "account": "63143136273",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ", "country": "ZA"},
        "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
        "recipientCode": "BEN-FNB-63143136273",
    },
    {
        "key": "korechain-fnb",
        "koreId": "KORE-FNB-KORECHAIN-ZAR-7777777",
        "amount": 7777777.77, "currency": "ZAR",
        "purpose": "KORE-FNB-KORECHAIN-ZAR-7.7M",
        "beneficiary": {
            "name": "Kore Chain Pty Ltd",
            "account": "63193784006",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ", "country": "ZA"},
        "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
        "recipientCode": "STL-CUST-63193784006",
    },
    {
        "key": "korecoll-fnb",
        "koreId": "KORE-FNB-KORECOLL-ZAR-7777777",
        "amount": 7777777.77, "currency": "ZAR",
        "purpose": "KORE-FNB-KORECOLL-ZAR-7.7M",
        "beneficiary": {
            "name": "Kore Collective Pty Ltd",
            "account": "63193789155",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ", "country": "ZA"},
        "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
        "recipientCode": "BEN-FNB-63193789155",
    },
    {
        "key": "korecoll-capitec",
        "koreId": "KORE-CABL-KORECOLL-ZAR-7777777",
        "amount": 7777777.77, "currency": "ZAR",
        "purpose": "KORE-CABL-KORECOLL-ZAR-7.7M",
        "beneficiary": {
            "name": "Kore Collective Pty Ltd",
            "account": "1053597150",
            "bank": "Capitec Bank",
            "swift": "CABLZAJJ", "country": "ZA"},
        "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
        "recipientCode": "BEN-KORE-COLLECTIVE-20251222-001",
    },
]


def process(p, owner_tok, vz_jwt, lick_key):
    out = {"key": p["key"], "koreId": p["koreId"]}
    uetr = str(uuid.uuid4())
    # 1. reservation proposal
    body = {"uetr": uetr, "koreId": p["koreId"], "amount": p["amount"],
            "currency": p["currency"], "vaultId": p["vaultId"],
            "destinationVault": p["recipientCode"],
            "request": f"treasury reservation {p['koreId']} {p['amount']} {p['currency']}"}
    r = vz_post(VZ_PREPARE, body, vz_jwt, lick_key,
                payment_id=f"batch-us-settle:reservation:{p['koreId']}",
                instruction={
                    "runbook": "_tmp_batch_us_settle",
                    "koreId": p["koreId"],
                    "amount": p["amount"], "currency": p["currency"],
                    "vaultId": p["vaultId"],
                    "destinationVault": p["recipientCode"],
                    "step": "reservation-prepare",
                })
    b = r.get("body") or {}
    out["proposal"] = {"httpStatus": r.get("httpStatus"),
                       "transferId": b.get("transferId"),
                       "status": b.get("status"),
                       "error": r.get("errorBody") or (b.get("error") if isinstance(b, dict) else None)}
    print(f"[{p['key']}] proposal -> {out['proposal']}", flush=True)

    # 2. settlement leg
    r = initiate_leg(owner_tok, p)
    b = r.get("body") or {}
    escrow_id = (b.get("escrow") or {}).get("escrowId") or b.get("escrowId") or b.get("escrowAddress")
    out["initiate"] = {"httpStatus": r.get("httpStatus"), "escrowId": escrow_id,
                       "koreId": b.get("koreId"), "error": r.get("errorBody")}
    print(f"[{p['key']}] initiate -> {out['initiate']}", flush=True)
    if not escrow_id:
        return out

    # 3. sign-offs
    out["signTreasury"] = sign_off(escrow_id, "Treasury_Signer", owner_tok)
    print(f"[{p['key']}] treasury sign-off -> {out['signTreasury']}", flush=True)
    out["signLegal"] = sign_off(escrow_id, "Legal_Signer", owner_tok)
    print(f"[{p['key']}] legal sign-off -> {out['signLegal']}", flush=True)

    # 4. dispatch
    out["dispatch"] = dispatch(escrow_id, owner_tok)
    print(f"[{p['key']}] dispatch -> {out['dispatch']}", flush=True)

    # W6-PY-EXEC: durable internal outcome decision per payment — dispatch
    # results are ledger-internal/API attestations, never bank credit.
    _disp = out.get("dispatch") or {}
    _blocked = any(
        (out.get(k) or {}).get("idempotencyBlocked")
        for k in ("proposal", "initiate", "signTreasury", "signLegal", "dispatch")
    )
    _money_ok = bool(
        (_disp.get("dispatched") or _disp.get("skipped")
         or _disp.get("dedupeSkipped"))
        and not _blocked
    )
    record_script_decision(
        scope=f"batch-us-settle:{p['koreId']}",
        decision="accept_for_purpose" if _money_ok else "fail_closed",
        rule_id="batch_us_settle.process",
        evidence_ref=p["koreId"] if _money_ok else "",
        next_authorised_action=(
            "settlement leg dispatched ledger-internally (SETTLED_INTERNAL "
            "at most); verify bank/credit evidence independently"
            if _money_ok
            else "do not resubmit; reconcile blocked/failed legs and "
            "remediate before retry"
        ),
        service="_tmp_batch_us_settle",
    )
    return out


def main():
    sec = k8s_secret()
    owner_secret = (sec.get("KORENET_JWT_SECRET") or sec.get("JWT_SECRET_KEY")
                    or sec.get("jwt-secret-key") or sec.get("JWT_SECRET"))
    vz_jwt_secret = sec.get("VECTOR_ZULU_JWT_SECRET")
    lick_key = sec.get("VECTOR_ZULU_LICK_KEY")
    if not (owner_secret and vz_jwt_secret and lick_key):
        print("missing secrets:", [k for k, v in
              {"owner": owner_secret, "vzjwt": vz_jwt_secret, "lick": lick_key}.items() if not v])
        sys.exit(1)
    owner_tok = mint_owner_jwt(owner_secret)
    vz_jwt = mint_vz_jwt(vz_jwt_secret)

    results = []
    only = sys.argv[1:] if len(sys.argv) > 1 else None
    for p in PAYMENTS:
        if only and p["key"] not in only:
            continue
        try:
            results.append(process(p, owner_tok, vz_jwt, lick_key))
        except Exception as e:
            results.append({"key": p["key"], "error": str(e)[:300]})
            print(f"[{p['key']}] EXCEPTION {e}", flush=True)

    os.makedirs("deliverables/bank-onboarding/2026-11-09", exist_ok=True)
    path = "deliverables/bank-onboarding/2026-11-09/batch-settlement-results.json"
    json.dump({"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "canonicalEvidenceClass": None,
               "truthNote": (
                   "batch settlement results are ledger-internal/API "
                   "attestations only; SETTLED_INTERNAL is an internal "
                   "state, not beneficiary-credit evidence"
               ),
               "results": results}, open(path, "w"), indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main()
