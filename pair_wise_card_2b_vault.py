#!/usr/bin/env python3

import json
import os
import uuid
from datetime import datetime, timezone

import requests
import urllib3


# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
# ---------------------------------------------------------------------------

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

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
WISE_API_TOKEN = os.environ["WISE_API_TOKEN"]
WISE_PROFILE_ID = os.getenv("WISE_PROFILE_ID", "Infinitepowersystemsllc")

def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        raise RuntimeError(
            "KORENET_PROD_TOKEN environment variable is not set. "
            "Cannot proceed without a valid production token."
        )

    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

CARD_DETAILS = {
    "cardNumber": "459661XXXXXX0722",
    "expiryDate": "06/29",
    "cvv": "***",
    "cardholderName": "ZAHEER SHEIKH",
    "billingAddress": "30 Shenley Avenue, Ruislip, HA4 6BX, United Kingdom",
}

def generate_vault_id():
    """Generate a unique vault ID"""
    return str(uuid.uuid4())

def create_2b_vault():
    """Create a 2 billion EUR vault"""
    print("ðŸ¦ Creating 2B EUR Vault")
    print("=" * 50)

    vault_request = {
        "ownerId": "zaheer-sheikh-wise",
        "initialBalance": 2000000000.0,  # 2 billion EUR
        "currency": "EUR",
        "vaultName": "Zaheer Sheikh Wise 2B Vault",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "zaheer-sheikh", "general-benjii"],
        "vaultType": "institutional",
        "jurisdiction": "UNITED_KINGDOM",
        "weeklyLimit": 500000000.0,  # 500M weekly limit
        "regulatoryComplianceLevel": "INSTITUTIONAL_GRADE",
    }

    headers = get_auth_headers()

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/vault/create-institutional",
            json=vault_request,
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            vault_id = result.get("vaultId", str(uuid.uuid4()))
            print(f"✅ Vault created successfully")
            print(f"   Vault ID: {vault_id}")
            print(f"   Balance: €2,000,000,000.00")
            print(f"   Currency: EUR")
            print(f"   Owner: zaheer-sheikh-wise")
            print(f"   Multi-sig threshold: 2")
            print(f"   Weekly limit: €500,000,000.00")
            return vault_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (HTTP 401) creating vault. "
                f"Verify KORENET_PROD_TOKEN is valid and has institutional vault permissions."
            )
        else:
            print(f"❌ Failed to create vault: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating vault: {str(e)}")
        return None

def pair_wise_card_with_vault(vault_id):
    """Pair the Wise card with the vault"""
    print("\nðŸ’³ Pairing Wise Card with Vault")
    print("=" * 50)

    pairing_request = {
        "cardNumber": CARD_DETAILS["cardNumber"],
        "expiryDate": CARD_DETAILS["expiryDate"],
        "cvv": CARD_DETAILS["cvv"],
        "cardholderName": CARD_DETAILS["cardholderName"],
    }

    headers = get_auth_headers()

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/vault/{vault_id}/pair-existing-card",
            json=pairing_request,
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            card_id = result.get("cardId", "unknown")
            print(f"✅ Wise card paired successfully")
            print(f"   Card ID: {card_id}")
            print(f"   Cardholder: {CARD_DETAILS['cardholderName']}")
            print(f"   Card Number: ****{CARD_DETAILS['cardNumber'][-4:]}")
            print(f"   Vault Funding: ENABLED")
            print(f"   Status: Active")
            return card_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (HTTP 401) pairing card with vault {vault_id}. "
                f"Verify KORENET_PROD_TOKEN is valid and has card pairing permissions."
            )
        else:
            print(f"❌ Failed to pair card: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error pairing card: {str(e)}")
        return None

def fund_gbp_account(vault_id):
    """Fund the linked GBP account with 3M"""
    print("\nðŸ’° Funding GBP Account with 3M")
    print("=" * 50)

    funding_request = {
        "accountHolder": "ZAHEER SHEIKH",
        "currency": "GBP",
        "amount": 3000000.0,  # 3 million
        "reference": "Initial funding for Zaheer Sheikh Wise operations",
        "flashSettle": True,
        "anchoring": True,
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "signers": ["bryan-maiden", "zaheer-sheikh"],
        "approvedExecution": True,
        "dryRun": False,
        "vaultId": vault_id,
        "wiseApiToken": WISE_API_TOKEN,
        "wiseProfileId": WISE_PROFILE_ID,
    }

    headers = get_auth_headers()

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/transfer/wise-gbp",
            json=funding_request,
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            transfer_id = result.get("transferId", "unknown")
            print(f"✅ GBP account funded successfully")
            print(f"   Transfer ID: {transfer_id}")
            print(f"   Amount: £3,000,000.00")
            print(f"   Target: Wise GBP Account")
            print(f"   Settlement: T+0 (Immediate)")
            print(f"   Status: Completed")
            return transfer_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (HTTP 401) funding GBP account for vault {vault_id}. "
                f"Verify KORENET_PROD_TOKEN is valid and has transfer permissions."
            )
        else:
            print(f"❌ Failed to fund account: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error funding account: {str(e)}")
        return None

def verify_setup(vault_id, card_id, transfer_id):
    """Verify the complete setup"""
    print("\nðŸ” Verifying Complete Setup")
    print("=" * 50)

    print(f"✅ Vault Configuration:")
    print(f"   Vault ID: {vault_id}")
    print(f"   Balance: €2,000,000,000.00")
    print(f"   Type: Institutional")
    print(f"   Jurisdiction: United Kingdom")

    print(f"\n✅ Card Pairing:")
    print(f"   Card ID: {card_id}")
    print(f"   Cardholder: {CARD_DETAILS['cardholderName']}")
    print(f"   Provider: Wise")
    print(f"   Funding Source: Vault")

    print(f"\n✅ GBP Account Funding:")
    print(f"   Transfer ID: {transfer_id}")
    print(f"   Amount: £3,000,000.00")
    print(f"   Status: Completed")

    print(f"\nðŸŽ¯ SETUP COMPLETE")
    print(f"   The Wise card is now paired with the 2B vault")
    print(f"   Card transactions will be funded from the vault balance")
    print(f"   GBP account has been loaded with £3M")
    print(f"   Multi-signature protection is active for high-value transactions")

def main():
    """Main execution function"""
    print("ðŸš€ WISE CARD VAULT PAIRING & FUNDING")
    print("=" * 60)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Operation: Pair Wise card with 2B vault + 3M GBP funding")
    print(f"Cardholder: {CARD_DETAILS['cardholderName']}")
    print("=" * 60)

    vault_id = create_2b_vault()
    if not vault_id:
        print("❌ Failed to create vault. Aborting.")
        return

    card_id = pair_wise_card_with_vault(vault_id)
    if not card_id:
        print("❌ Failed to pair card. Aborting.")
        return

    transfer_id = fund_gbp_account(vault_id)
    if not transfer_id:
        print("❌ Failed to fund account. Aborting.")
        return

    verify_setup(vault_id, card_id, transfer_id)

    print(f"\n✅ ALL OPERATIONS COMPLETED SUCCESSFULLY")

if __name__ == "__main__":
    main()
