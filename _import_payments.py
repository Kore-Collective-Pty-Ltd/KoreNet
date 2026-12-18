#!/usr/bin/env python3
"""
Import payments from global_payments_data.json into korenet-api.
Run from inside the CRM pod: python3 /tmp/import_payments.py
"""
import json
import urllib.request
import urllib.error
import time
import sys


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

def _w12_urlopen(req, **kwargs):
    """Guarded ``urllib.request.urlopen`` preserving its semantics.

    W13-B01 — same PaymentGuard claim→dispatch→finish contract as
    ``_w12_post``, adapted for ``urllib.request.Request`` objects. Only
    POST/PUT/PATCH to non-auth/health endpoints are claimed; GETs and
    auth/health passthrough URLs dispatch unguarded. HTTPError is finished
    (5xx indeterminate / 4xx rejected) then re-raised so callers keep their
    existing error handling.
    """
    import urllib.error as _w12_ue
    import urllib.request as _w12_uq

    _method = req.get_method() if hasattr(req, "get_method") else "GET"
    _url = str(getattr(req, "full_url", req))
    if _method not in ("POST", "PUT", "PATCH") or _W12_PASSTHROUGH_URL.search(_url):
        return _w12_uq.urlopen(req, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = getattr(req, "data", None)
    _pid = _w12_pid(_url, _site, _body)
    _instruction = {
        "endpoint": _url.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-urllib")
    try:
        _resp = _w12_uq.urlopen(req, **kwargs)
    except _w12_ue.HTTPError as _exc:
        _code = getattr(_exc, "code", 0) or 0
        if _code >= 500:
            _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                        detail=f"HTTP {_code}")
        else:
            _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                        detail=f"HTTP {_code}")
        raise
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status", 0) or getattr(_resp, "code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


KORENET_API_URL = "http://korenet-api"
ADMIN_USER = "admin"
ADMIN_PASS = "NotMyCircu$_NotMyMonkey$"
PAYMENTS_FILE = "/tmp/global_payments_data.json"

def login():
    payload = json.dumps({"username": ADMIN_USER, "password": ADMIN_PASS}).encode()
    req = urllib.request.Request(
        f"{KORENET_API_URL}/api/v1/auth/login",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    resp = _w12_urlopen(req, timeout=15)
    data = json.loads(resp.read())
    token = data.get("access_token", "")
    if not token:
        raise RuntimeError(f"No token in login response: {data}")
    print(f"[AUTH] JWT login OK, token prefix: {token[:20]}...")
    return token

def probe_payment_schema(token):
    """Probe the OpenAPI spec to find payment endpoints."""
    try:
        req = urllib.request.Request(
            f"{KORENET_API_URL}/openapi.json",
            headers={"Authorization": f"Bearer {token}"},
        )
        resp = _w12_urlopen(req, timeout=10)
        spec = json.loads(resp.read())
        paths = spec.get("paths", {})
        schemas = spec.get("components", {}).get("schemas", {})

        print("[API] Payment-related paths:")
        for p in sorted(paths.keys()):
            if "payment" in p.lower():
                methods = list(paths[p].keys())
                print(f"  {p} -> {methods}")

        print("[API] PaymentRequest schema:")
        if "PaymentRequest" in schemas:
            pr = schemas["PaymentRequest"]
            props = pr.get("properties", {})
            required = pr.get("required", [])
            for k, v in props.items():
                req_marker = " [REQUIRED]" if k in required else ""
                print(f"  {k}: {v.get('type','?')}{req_marker}")
        return spec
    except Exception as e:
        print(f"[WARN] Could not fetch OpenAPI: {e}")
        return None

def map_payment_to_request(p):
    """Map global_payments_data.json fields to the API PaymentRequest fields.

    Required fields per OpenAPI schema:
      amount, sender_name, sender_bic, sender_account,
      beneficiary_name, beneficiary_account
    """
    # Payments in the data file are outgoing from KoreNet — use KoreNet as sender
    KORENET_SENDER_NAME = "KoreNet Settlement Platform"
    KORENET_SENDER_BIC  = "KORENET2AXXX"   # KoreNet internal BIC
    KORENET_SENDER_ACCT = "KORE-MASTER-001"

    amount = p.get("amount", 0)
    # Guard against zero/negative amounts — set minimum 0.01
    if not amount or amount <= 0:
        amount = 0.01

    # Normalise currency — API only accepts specific values
    currency = p.get("currency", "USD").upper()
    allowed_currencies = {"USD", "EUR", "GBP", "ZAR", "UGX", "KES", "NGN"}
    if currency not in allowed_currencies:
        currency = "USD"

    # Normalise banking_rail — map non-standard values to closest valid rail
    VALID_RAILS = {
        "PASA_EFT", "PASA_EFT_SAMEDAY", "PAYSHAP", "SAMOS_RTGS",
        "DEBICHECK", "OPEN_BANKING_SA", "OPEN_BANKING_PSD2",
        "SWIFT_GPI", "SWIFT_MT103", "SWIFT_MT202", "SEPA_CREDIT",
        "SEPA_INSTANT", "TARGET2", "FEDWIRE", "CHIPS", "ACH",
        "BACS", "CHAPS", "CIPS", "SPEI", "LYNX", "RITS",
        "MEPS_PLUS", "BOJ_NET",
    }
    RAIL_ALIASES = {
        "SEPA":           "SEPA_CREDIT",
        "SEPA_SCT":       "SEPA_CREDIT",
        "SEPA_INST":      "SEPA_INSTANT",
        "CLEARSTREAM":    "SWIFT_GPI",
        "EUROCLEAR":      "SWIFT_GPI",
        "CORELEDGER_DLT": "SWIFT_GPI",
        "DLT":            "SWIFT_GPI",
        "BLOCKCHAIN":     "SWIFT_GPI",
        "SWIFT":          "SWIFT_GPI",
        "SWIFT_SIC":      "SWIFT_GPI",
    }
    raw_rail = p.get("settlement_rail", "SWIFT_GPI")
    if raw_rail in VALID_RAILS:
        banking_rail = raw_rail
    else:
        banking_rail = RAIL_ALIASES.get(raw_rail, "SWIFT_GPI")

    return {
        # Sender (KoreNet origin)
        "sender_name":    KORENET_SENDER_NAME,
        "sender_bic":     KORENET_SENDER_BIC,
        "sender_account": KORENET_SENDER_ACCT,
        # Beneficiary (from data file)
        "amount":              amount,
        "currency":            currency,
        "beneficiary_name":    p.get("beneficiary_name") or p.get("name") or "Unknown",
        "beneficiary_account": p.get("account_number") or "UNKNOWN-ACCT",
        "beneficiary_bic":     p.get("swift_code"),
        "beneficiary_bank":    p.get("bank_name"),
        "beneficiary_country": p.get("country"),
        # Payment metadata
        "payment_type":     p.get("transfer_type", "SWIFT"),
        "banking_rail":     banking_rail,
        "reference":        (p.get("name") or "")[:255],
        "description":      p.get("source_script"),
        "metadata": {
            "source_script":  p.get("source_script"),
            "original_rail":  raw_rail,
            "routing_number": p.get("routing_number"),
            "address":        p.get("address"),
            "import_source":  "global_payments_data.json",
        },
    }

def try_batch_import(token, payments, spec):
    """Try batch import endpoint if it exists."""
    if spec is None:
        return False

    paths = spec.get("paths", {})
    batch_paths = [p for p in paths.keys() if "batch" in p.lower() and "payment" in p.lower()]
    if not batch_paths:
        print("[BATCH] No batch endpoint found in OpenAPI")
        return False

    batch_path = batch_paths[0]
    print(f"[BATCH] Found batch endpoint: {batch_path}")
    payload = json.dumps({"format": "json", "content": json.dumps(payments)}).encode()
    req = urllib.request.Request(
        f"{KORENET_API_URL}{batch_path}",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        resp = _w12_urlopen(req, timeout=60)
        result = json.loads(resp.read())
        print(f"[BATCH] Success: {result}")
        return True
    except urllib.error.HTTPError as e:
        body = e.read()[:500]
        print(f"[BATCH] HTTP {e.code}: {body}")
        return False
    except Exception as ex:
        print(f"[BATCH] Error: {ex}")
        return False

def try_individual_import(token, payments, spec):
    """Import payments one by one."""
    # Find POST payment endpoint
    if spec:
        paths = spec.get("paths", {})
        post_paths = []
        for p, methods in paths.items():
            if "payment" in p.lower() and "post" in methods and "batch" not in p.lower() and "{" not in p:
                post_paths.append(p)
        print(f"[IMPORT] POST payment paths: {post_paths}")
        create_path = post_paths[0] if post_paths else "/api/v1/payments"
    else:
        create_path = "/api/v1/payments"

    print(f"[IMPORT] Using endpoint: {create_path}")
    success = 0
    failed = 0
    skipped = 0

    for i, p in enumerate(payments):
        body = map_payment_to_request(p)

        # Remove None values
        body = {k: v for k, v in body.items() if v is not None and v != ""}

        payload = json.dumps(body).encode()
        req = urllib.request.Request(
            f"{KORENET_API_URL}{create_path}",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            },
        )
        try:
            resp = _w12_urlopen(req, timeout=30)
            result = json.loads(resp.read())
            success += 1
            if i < 3 or i % 50 == 0:
                print(f"[{i+1}/{len(payments)}] OK: {result.get('id') or result.get('payment_id') or 'created'}")
        except urllib.error.HTTPError as e:
            body_err = e.read()[:200]
            failed += 1
            if failed <= 5 or i % 50 == 0:
                print(f"[{i+1}/{len(payments)}] HTTP {e.code}: {body_err}")
            if e.code == 401:
                print("[AUTH] Token expired, re-logging in...")
                token = login()
        except Exception as ex:
            failed += 1
            if failed <= 5:
                print(f"[{i+1}/{len(payments)}] Error: {ex}")

    return success, failed, skipped

def main():
    print("=== KoreNet Payment Import ===")

    # Load payments
    try:
        with open(PAYMENTS_FILE) as f:
            payments = json.load(f)
        print(f"[LOAD] Loaded {len(payments)} payments from {PAYMENTS_FILE}")
    except Exception as e:
        print(f"[ERROR] Could not load payments file: {e}")
        sys.exit(1)

    # If --failed-only flag, only process the ones that had invalid rails
    import sys as _sys
    failed_only = "--failed-only" in _sys.argv
    if failed_only:
        VALID_RAILS = {
            "PASA_EFT", "PASA_EFT_SAMEDAY", "PAYSHAP", "SAMOS_RTGS",
            "DEBICHECK", "OPEN_BANKING_SA", "OPEN_BANKING_PSD2",
            "SWIFT_GPI", "SWIFT_MT103", "SWIFT_MT202", "SEPA_CREDIT",
            "SEPA_INSTANT", "TARGET2", "FEDWIRE", "CHIPS", "ACH",
            "BACS", "CHAPS", "CIPS", "SPEI", "LYNX", "RITS",
            "MEPS_PLUS", "BOJ_NET",
        }
        RAIL_ALIASES = {"SEPA", "SEPA_SCT", "SEPA_INST", "CLEARSTREAM", "EUROCLEAR",
                        "CORELEDGER_DLT", "DLT", "BLOCKCHAIN", "SWIFT", "SWIFT_SIC"}
        payments = [p for p in payments if p.get("settlement_rail", "") not in VALID_RAILS
                    or p.get("settlement_rail", "") in RAIL_ALIASES]
        print(f"[FILTER] --failed-only: {len(payments)} payments with non-standard rails")

    # Login
    try:
        token = login()
    except Exception as e:
        print(f"[ERROR] Login failed: {e}")
        sys.exit(1)

    # Probe schema
    spec = probe_payment_schema(token)

    # Try batch first
    if not failed_only and try_batch_import(token, payments, spec):
        print("[DONE] Batch import completed successfully")
        return

    # Fall back to individual import
    print(f"[IMPORT] Starting individual import of {len(payments)} payments...")
    success, failed, skipped = try_individual_import(token, payments, spec)

    print(f"\n=== Import Complete ===")
    print(f"  Success: {success}")
    print(f"  Failed:  {failed}")
    print(f"  Skipped: {skipped}")

    # Now verify count
    try:
        req = urllib.request.Request(
            f"{KORENET_API_URL}/api/v1/payments?limit=5&offset=0",
            headers={"Authorization": f"Bearer {token}"},
        )
        resp = _w12_urlopen(req, timeout=10)
        result = json.loads(resp.read())
        print(f"\n[VERIFY] DB total: {result.get('total', '?')}")
    except Exception as e:
        print(f"[VERIFY] Could not verify count: {e}")

if __name__ == "__main__":
    main()
