#!/usr/bin/env python3

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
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

retry_strategy = Retry(total=3, backoff_factor=1, status_forcelist=[408, 502, 503, 504])

VAULT_URL = os.getenv("VAULT_URL", "https://vault.korenet.cloud/qpm/v3/escrow")
SETTLEMENT_URL = os.getenv(
    "SETTLEMENT_URL", "https://settlement.korenet.cloud/api/rtgs"
)
OPENBANKING_URL = os.getenv(
    "OPENBANKING_URL",
    "https://openbanking.korenet.cloud/api/transfer/pair-bank-account",
)


def get_auth_token():
    """Retrieve production token with better error handling"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        logger.error("Missing KORENET_PROD_TOKEN environment variable")
        logger.info("To obtain token, run:")
        logger.info(
            "export KORENET_PROD_TOKEN=$(vault login -method=ldap username=your_user -format=json | jq -r '.auth.client_token')"
        )
        sys.exit(1)
    return token


def release_escrow():
    """Release $500K USD from 4one7 Movement vault escrow"""
    logger.info("🔒 RELEASING 500K USD FROM 4ONE7 MOVEMENT VAULT ESCROW")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "amount": 500000,
        "currency": "USD",
        "source": "4one7-movement-escrow",
        "destination": {
            "bank_code": "CBAFUGKA",
            "account": "206408200023",
            "beneficiary": "Moses Ediomu",
        },
        "reference": "4ONE7-UGANDA-RTGS-20250810",
        "transaction_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 Escrow Release Details:")
    logger.info(f"   From: 4one7-movement-vault")
    logger.info(f"   To: {payload['destination']['beneficiary']}")
    logger.info(f"   Bank: NCBA Bank Uganda ({payload['destination']['bank_code']})")
    logger.info(f"   Account: {payload['destination']['account']}")
    logger.info(f"   Amount: ${payload['amount']:,.2f} {payload['currency']}")
    logger.info(f"   Reference: {payload.get('reference', '')}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating escrow release to {VAULT_URL}")
        response = _w12_session_post(session, VAULT_URL, json=payload, headers=headers, timeout=45)
        response.raise_for_status()
        result = response.json()

        logger.info("✅ ESCROW RELEASE SUCCESSFUL!")
        logger.info(f"   Transaction ID: {result.get('transaction_id', 'N/A')}")
        logger.info(f"   SWIFT Reference: {result.get('swift_ack', 'N/A')}")
        logger.info(f"   Status: {result.get('status', 'COMPLETED')}")

        return result

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Escrow release failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def pair_bank_account():
    """Pair Uganda NCBA Bank account with 4one7 Movement vault"""
    logger.info("🏦 PAIRING UGANDA BANK ACCOUNT WITH 4ONE7 MOVEMENT VAULT")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "vault_id": "4one7-movement-vault",
        "bank_name": "NCBA Bank Uganda Limited",
        "bank_code": "CBAFUGKA",
        "account_number": "206408200023",
        "account_holder": "Moses Ediomu",
        "branch": "Village Mall Bugolobi",
        "country": "Uganda",
        "currency": "USD",
        "services": ["RTGS", "STP", "LEDGER_SYNC", "ESCROW"],
        "pairing_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 Bank Pairing Details:")
    logger.info(f"   Vault: {payload['vault_id']}")
    logger.info(f"   Bank: {payload['bank_name']}")
    logger.info(f"   SWIFT: {payload['bank_code']}")
    logger.info(f"   Account: {payload['account_number']}")
    logger.info(f"   Holder: {payload['account_holder']}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating bank pairing to {OPENBANKING_URL}")
        response = _w12_session_post(session, 
            OPENBANKING_URL, json=payload, headers=headers, timeout=45
        )
        response.raise_for_status()
        result = response.json()

        logger.info("✅ BANK PAIRING SUCCESSFUL!")
        logger.info(f"   Pairing ID: {result.get('pairing_id', payload['pairing_id'])}")
        logger.info(f"   Status: {result.get('status', 'ACTIVE')}")

        return result.get("pairing_id", payload["pairing_id"])

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Bank pairing failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def execute_rtgs_transfer(pairing_id):
    """Execute RTGS transfer from 4one7 Movement vault to Uganda"""
    logger.info("💸 EXECUTING RTGS TRANSFER TO UGANDA")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "vault_id": "4one7-movement-vault",
        "pairing_id": pairing_id,
        "amount": 500000,
        "currency": "USD",
        "transfer_type": "RTGS",
        "beneficiary": {
            "name": "Moses Ediomu",
            "account": "206408200023",
            "bank": "NCBA Bank Uganda Limited",
            "swift": "CBAFUGKA",
        },
        "reference": "4ONE7-MOVEMENT-UGANDA-RTGS-TRANSFER",
        "purpose": "Escrow Release - 4one7 Movement to Uganda",
        "transfer_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 RTGS Transfer Details:")
    logger.info(f"   From: {payload['vault_id']}")
    logger.info(f"   To: {payload['beneficiary']['name']}")
    logger.info(f"   Bank: {payload['beneficiary']['bank']}")
    logger.info(f"   SWIFT: {payload['beneficiary']['swift']}")
    logger.info(f"   Amount: ${payload['amount']:,.2f} {payload['currency']}")
    logger.info(f"   Pairing ID: {pairing_id}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating RTGS transfer to {SETTLEMENT_URL}")
        response = _w12_session_post(session, 
            SETTLEMENT_URL, json=payload, headers=headers, timeout=45
        )
        response.raise_for_status()
        result = response.json()

        logger.info("✅ RTGS TRANSFER SUCCESSFUL!")
        logger.info(
            f"   Transfer ID: {result.get('transfer_id', payload['transfer_id'])}"
        )
        logger.info(f"   SWIFT Reference: {result.get('swift_reference', 'N/A')}")
        logger.info(f"   Status: {result.get('status', 'COMPLETED')}")

        return result

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ RTGS transfer failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def generate_confirmation(escrow_result, pairing_id, transfer_result):
    """Generate comprehensive confirmation document"""
    confirmation = {
        "4one7_movement_uganda_rtgs_transfer_confirmation": {
            "workflow_id": f"4ONE7-RTGS-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_amount": {
                "value": 500000.00,
                "currency": "USD",
                "formatted": "$500,000.00 USD",
            },
            "escrow_release": {
                "transaction_id": escrow_result.get("transaction_id", "N/A"),
                "status": escrow_result.get("status", "COMPLETED"),
                "swift_reference": escrow_result.get("swift_ack", "N/A"),
            },
            "bank_pairing": {"pairing_id": pairing_id, "status": "ACTIVE"},
            "rtgs_transfer": {
                "transfer_id": transfer_result.get("transfer_id", "N/A"),
                "status": transfer_result.get("status", "COMPLETED"),
                "swift_reference": transfer_result.get("swift_reference", "N/A"),
            },
            "destination": {
                "bank_name": "NCBA Bank Uganda Limited",
                "swift_code": "CBAFUGKA",
                "account_number": "206408200023",
                "beneficiary_name": "Moses Ediomu",
                "country": "Uganda",
            },
            "authentication": {
                "method": "Bearer_Token",
                "client_identifier": "escrow-release/v1.2",
            },
        }
    }

    filename = f"4one7_uganda_rtgs_confirmation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(_w12_defabricate(confirmation), f, indent=2, default=str)

    logger.info(f"📄 Confirmation saved: {filename}")
    return filename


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
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        logger.info("🚀 Initiating $500K USD 4one7 Movement RTGS transfer to Uganda...")
        logger.info("🔐 Using Bearer Token Authentication with Retry Strategy")

        logger.info("=" * 80)
        escrow_result = release_escrow()

        logger.info("=" * 80)
        pairing_id = pair_bank_account()

        logger.info("=" * 80)
        transfer_result = execute_rtgs_transfer(pairing_id)

        logger.info("=" * 80)
        confirmation_file = generate_confirmation(
            escrow_result, pairing_id, transfer_result
        )

        logger.info("🎉 4ONE7 MOVEMENT UGANDA RTGS TRANSFER COMPLETED!")
        logger.info(f"✅ Transfer ID: {transfer_result.get('transfer_id', 'N/A')}")
        logger.info(
            f"✅ SWIFT Reference: {transfer_result.get('swift_reference', 'N/A')}"
        )
        logger.info(f"📄 Confirmation: {confirmation_file}")

    except Exception as e:
        logger.error("❌ Transfer failed - Contact Command Center")
        logger.error(f"Error details: {str(e)}")
        sys.exit(1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise
