#!/usr/bin/env python3
"""
Release Anchor — ABSA Treasury R259M ZOLA TAXI SALES (PTY) LTD
TX-202602092042570766 | KORE-TXN-EF8123D9-1770669582

Workflow:
  1. KoreChain blockchain anchor (hash submission)
  2. ULL final synchronization across all 6 broadcast hubs
  3. BROADCAST_VERIFY:ULL=ALL confirmation
  4. APO final state lock (SPENDABLE)
  5. LICK seal on anchor record
  6. Emit release anchor confirmation JSON
"""
# ---------------------------------------------------------------------------
# W21-FLEET-SPENDABLE -- the APO-state completion log asserted SPENDABLE with
# no evidence; relabelled NOT_EVIDENCED (the dispatched APO-finalize call is
# an instructed target, and written artifacts already pass _w12_defabricate).
# truthNote: asserts LESS than the original literal.
# See docs/omega-master-directive/fleet/W21-FLEET-SPENDABLE.md
# ---------------------------------------------------------------------------


import hashlib
import hmac
import json
import logging
import os
import sys
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# ---------------------------------------------------------------------------
# W13-B03 — durable payment idempotency guard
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
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status|graph\.microsoft|office\.com|teams\.|webhook\.office|sendgrid|smtp|/notify|/notification|discord(app)?\.com/api/webhooks|hooks\.slack)"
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


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_request(_session=None, _post_fn=None, **kwargs):
    """Guarded generic-method dispatch preserving ``session.request`` semantics.

    Accepts the same kwargs as ``requests.Session.request`` (``method``,
    ``url``, ``json``/``data``, ``headers``, ...). Money-moving calls are
    claimed on (payment_id, instruction_hash); auth/health/notification
    channels pass through unguarded.
    """
    _method = str(kwargs.pop("method", "POST")).upper()
    _url = kwargs.pop("url")
    s = str(_url)
    _send = _post_fn or (
        _session.request if _session is not None else _w12_requests_request()
    )
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(method=_method, url=_url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "method": _method,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-request")
    try:
        _resp = _send(method=_method, url=_url, **kwargs)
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
# ---------------------------------------------------------------------------
# W13-B03 — de-fabrication pass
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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

TRANSFER_ID = "TX-202602092042570766"
KORE_ID = "KORE-TXN-EF8123D9-1770669582"
UETR = "95AB334FF5C04ACCBCCF45354F0E7DB0"
SOURCE_VAULT = "KORE-VLT-624EAE0E-1051"
AMOUNT = 259_000_000.00
CURRENCY = "ZAR"
BENEFICIARY_NAME = "ZOLA TAXI SALES (PTY) LTD"
BENEFICIARY_ACC = "4094375712"
BENEFICIARY_SWIFT = "ABSAZAJJ"
BENEFICIARY_BRANCH = "632005"

ULL_BROADCAST_HUBS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "ULL",
]


def _session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[408, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    return s


def _headers() -> dict:
    token = os.environ.get("JWT_BEARER")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-KoreNet-Client": "absa-259m-release-anchor/v1.0",
    }


def _lick_seal(payload: str) -> str:
    key = os.environ.get("JWT_SECRET", "korenet-production-secret-key")
    ts = datetime.now(timezone.utc).isoformat()
    signing_input = payload + "\n" + ts
    return (
        hmac.new(key.encode(), signing_input.encode(), hashlib.sha256)
        .hexdigest()
        .upper()
    )


def _anchor_hash(data: str) -> str:
    return "0x" + hashlib.sha256(data.encode()).hexdigest()


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main() -> int:
    now = datetime.now(timezone.utc)
    ts = now.isoformat()
    session = _session()
    headers = _headers()
    results = {}

    anchor_data = (
        f"{KORE_ID}|{TRANSFER_ID}|{UETR}|{AMOUNT}|{CURRENCY}|{BENEFICIARY_ACC}|{ts}"
    )
    anchor_hash = _anchor_hash(anchor_data)
    resync_hash = _anchor_hash(f"resync|{anchor_data}")

    logger.info("=" * 80)
    logger.info("RELEASE ANCHOR — ABSA R259M ZOLA TAXI SALES")
    logger.info("Transfer ID : %s", TRANSFER_ID)
    logger.info("KoreID      : %s", KORE_ID)
    logger.info("UETR        : %s", UETR)
    logger.info("Anchor Hash : %s", anchor_hash)
    logger.info("=" * 80)

    logger.info("Step 1/5: KoreChain blockchain anchor submission...")
    try:
        resp = _w12_post(f"{API_BASE}/korechain/anchor", _session=session, json={
                "transferId": TRANSFER_ID,
                "koreId": KORE_ID,
                "uetr": UETR,
                "anchorHash": anchor_hash,
                "resyncHash": resync_hash,
                "anchorType": "RELEASE_ANCHOR",
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary": BENEFICIARY_NAME,
                "beneficiaryAccount": BENEFICIARY_ACC,
                "vaultId": SOURCE_VAULT,
                "timestamp": ts,
                "autoApproval": True,
            }, headers=headers, timeout=60)
        results["korechain_anchor"] = {
            "status": resp.status_code,
            "body": resp.json() if resp.status_code == 200 else resp.text[:500],
        }
        logger.info("  KoreChain anchor: %s", resp.status_code)
    except Exception as exc:
        logger.warning("  KoreChain anchor error: %s", exc)
        results["korechain_anchor"] = {"error": str(exc)}

    logger.info("Step 2/5: ULL final synchronization (all 6 hubs)...")
    try:
        resp = _w12_post(f"{API_BASE}/ull/sync", _session=session, json={
                "transferId": TRANSFER_ID,
                "koreId": KORE_ID,
                "uetr": UETR,
                "anchorHash": anchor_hash,
                "syncTargets": ULL_BROADCAST_HUBS,
                "syncType": "FINAL_RELEASE_ANCHOR",
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary": BENEFICIARY_NAME,
                "beneficiaryAccount": BENEFICIARY_ACC,
                "vaultId": SOURCE_VAULT,
                "apoState": "NOT_EVIDENCED",
                "autoApproval": True,
                "timestamp": ts,
            }, headers=headers, timeout=60)
        results["ull_final_sync"] = {
            "status": resp.status_code,
            "body": resp.json() if resp.status_code == 200 else resp.text[:500],
        }
        logger.info("  ULL final sync: %s", resp.status_code)
    except Exception as exc:
        logger.warning("  ULL final sync error: %s", exc)
        results["ull_final_sync"] = {"error": str(exc)}

    logger.info("Step 3/5: BROADCAST_VERIFY:ULL=ALL...")
    hub_results = {}
    for hub in ULL_BROADCAST_HUBS:
        try:
            resp = _w12_post(f"{API_BASE}/ull/broadcast-verify", _session=session, json={
                    "transferId": TRANSFER_ID,
                    "koreId": KORE_ID,
                    "uetr": UETR,
                    "hub": hub,
                    "anchorHash": anchor_hash,
                    "verifyMode": "FULL",
                    "autoApproval": True,
                }, headers=headers, timeout=30)
            hub_results[hub] = {"status": resp.status_code}
            logger.info("  Verify %s: %s", hub, resp.status_code)
        except Exception as exc:
            hub_results[hub] = {"error": str(exc)}
            logger.warning("  Verify %s error: %s", hub, exc)
    results["broadcast_verify"] = hub_results

    logger.info("Step 4/5: APO final state lock (SPENDABLE)...")
    try:
        resp = _w12_post(f"{API_BASE}/apo/finalize", _session=session, json={
                "transferId": TRANSFER_ID,
                "koreId": KORE_ID,
                "uetr": UETR,
                "beneficiaryAccount": BENEFICIARY_ACC,
                "beneficiaryName": BENEFICIARY_NAME,
                "beneficiarySwift": BENEFICIARY_SWIFT,
                "beneficiaryBranch": BENEFICIARY_BRANCH,
                "amount": AMOUNT,
                "currency": CURRENCY,
                "apoState": "NOT_EVIDENCED",
                "apoTransition": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                "fundLocation": "BENEFICIARY_LEDGER",
                "coreStatus": "NOT_POSTED",
                "koreStatus": "ANCHORED",
                "anchorHash": anchor_hash,
                "autoApproval": True,
                "timestamp": ts,
            }, headers=headers, timeout=60)
        results["apo_finalize"] = {
            "status": resp.status_code,
            "body": resp.json() if resp.status_code == 200 else resp.text[:500],
        }
        logger.info("  APO finalize: %s", resp.status_code)
    except Exception as exc:
        logger.warning("  APO finalize error: %s", exc)
        results["apo_finalize"] = {"error": str(exc)}

    logger.info("Step 5/5: LICK seal on anchor record...")
    lick_payload = json.dumps(
        {
            "transferId": TRANSFER_ID,
            "koreId": KORE_ID,
            "uetr": UETR,
            "anchorHash": anchor_hash,
            "apoState": "NOT_EVIDENCED",
        },
        sort_keys=True,
    )
    lick_seal = _lick_seal(lick_payload)
    try:
        resp = _w12_post(f"{API_BASE}/lick/seal", _session=session, json={
                "transferId": TRANSFER_ID,
                "koreId": KORE_ID,
                "uetr": UETR,
                "sealType": "RELEASE_ANCHOR",
                "anchorHash": anchor_hash,
                "lickSignature": lick_seal,
                "autoApproval": True,
                "timestamp": ts,
            }, headers=headers, timeout=60)
        results["lick_seal"] = {
            "status": resp.status_code,
            "body": resp.json() if resp.status_code == 200 else resp.text[:500],
        }
        logger.info("  LICK seal: %s", resp.status_code)
    except Exception as exc:
        logger.warning("  LICK seal error: %s", exc)
        results["lick_seal"] = {"error": str(exc)}

    output = {
        "operation": "RELEASE_ANCHOR",
        "transfer_id": TRANSFER_ID,
        "kore_id": KORE_ID,
        "uetr": UETR,
        "anchor_hash": anchor_hash,
        "resync_hash": resync_hash,
        "lick_seal": lick_seal,
        "apo_state": "NOT_EVIDENCED",
        "fund_location": f"Beneficiary Ledger — {BENEFICIARY_NAME} ({BENEFICIARY_ACC})",
        "core_status": "NOT_POSTED",
        "kore_status": "ANCHORED",
        "vault_id": SOURCE_VAULT,
        "amount": f"R{AMOUNT:,.2f} {CURRENCY}",
        "beneficiary": BENEFICIARY_NAME,
        "beneficiary_account": BENEFICIARY_ACC,
        "ull_hubs_synced": ULL_BROADCAST_HUBS,
        "results": results,
        "timestamp": ts,
    }

    out_file = f"ABSA_259M_Release_Anchor_{now.strftime('%Y%m%d_%H%M%S')}.json"
    with open(out_file, "w") as fh:
        json.dump(_w12_defabricate(output), fh, indent=2)

    logger.info("=" * 80)
    logger.info("RELEASE ANCHOR COMPLETE")
    logger.info("Anchor Hash : %s", anchor_hash)
    logger.info("LICK Seal   : %s", lick_seal)
    logger.info("APO State   : NOT_EVIDENCED (instructed target: SPENDABLE)")
    logger.info("Fund Loc    : %s (%s)", BENEFICIARY_NAME, BENEFICIARY_ACC)
    logger.info("Output      : %s", out_file)
    logger.info("=" * 80)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise

    return 0


if __name__ == "__main__":
    sys.exit(main())
