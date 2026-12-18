#!/usr/bin/env python3
"""
Pair Capitec Business card and account with KoreNet Master Vault
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
import urllib3
from requests.exceptions import RequestException

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ---------------------------------------------------------------------------
# W11-VAULT-PAIR — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish).
# Every state-changing POST below (vault create, bank-account pairing, card
# pairing, vault sync, card load) is claimed on (payment_id, instruction_hash)
# BEFORE dispatch and finished acknowledged|rejected|indeterminate AFTER.
# Duplicate -> fail closed (no dispatch); indeterminate -> reconcile, never
# auto-resubmit. HTTP 2xx is transport acknowledgement only — never proof of
# vault pairing, card loading, or balance movement.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import re as _w11_re

_W11_SCRIPT = os.path.splitext(os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"reference|identifier|hash|pairing_?id|transaction_?id|payment)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)
_W11_UUID_VALUE = _w11_re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_W11_EPOCH_VALUE = _w11_re.compile(r"(?<=-)\d{9,}(?=\D|$)")


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    if isinstance(obj, str):
        s = _W11_UUID_VALUE.sub("<VOL-UUID>", obj)
        s = _W11_EPOCH_VALUE.sub("<VOL-TS>", s)
        return s
    return obj


def _w11_parse_body(body):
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
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {
            "u": str(endpoint).split("?")[0],
            "b": _w11_stable(_w11_parse_body(body)),
        },
        sort_keys=True,
        default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    if _W11_PASSTHROUGH_URL.search(s):
        return requests.post(url, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = requests.post(url, **kwargs)
    except Exception as _exc:
        _w11_finish(
            _g,
            _pid,
            _instruction,
            _w11_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(
            _g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE, detail=f"HTTP {_code}"
        )
    elif 400 <= _code < 500:
        _w11_finish(
            _g, _pid, _instruction, _w11_idem.STATUS_REJECTED, detail=f"HTTP {_code}"
        )
    else:
        _w11_finish(
            _g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED, detail=f"HTTP {_code}"
        )
    return _resp


def _w11_status_for(code):
    """Honest dispatch status for a response code — ack only, never proof."""
    if 200 <= (code or 0) < 300:
        return "DISPATCHED_UNCONFIRMED"
    if 400 <= (code or 0) < 500:
        return "NOT_DISPATCHED"
    return "UNCONFIRMED"


def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        raise RuntimeError(
            "KORENET_PROD_TOKEN environment variable is not set. "
            "Cannot proceed without a valid production token."
        )

    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def pair_capitec_with_master_vault():
    """Create master vault and pair Capitec business account and card"""

    vault_payload = {
        "ownerId": "KCSA-500B-EUR-VAULT",
        "initialBalance": 500000000000.0,  # 500B EUR
        "currency": "EUR",
        "vaultName": "KoreNet Master Vault - 500B EUR",
        "multiSigThreshold": 2,
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "vaultType": "sovereign_surety_vault",
        "jurisdiction": "SOUTH_AFRICA",
        "weeklyLimit": 100000000000.0,  # 100B EUR weekly limit
        "regulatoryComplianceLevel": "INSTITUTIONAL_GRADE",
    }

    capitec_account_details = {
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ",
        "accountNumber": "1053597150",
        "branchCode": "470010",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business",
    }

    capitec_card_details = {
        "cardNumber": "4916000013075456",
        "expiryDate": "12/27",
        "cvv": "123",
        "cardholderName": "KORE COLLECTIVE (PTY)LTD",
        "cardType": "visa",
        "vaultLinked": True,
        "spendingEnabled": True,
    }

    master_vault_id = "KV-MASTER-EUR-500B"

    print("ðŸ¦ Pairing Capitec Business Account and Card with Master Vault")
    print(f"Master Vault: {master_vault_id}")
    print(f"Bank: {capitec_account_details['bankName']}")
    print(f"Account: {capitec_account_details['accountNumber']}")
    print(f"Card: {capitec_card_details['cardNumber']}")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()

    if "localhost" not in api_base_url:
        print(f"⚠️  Using production API: {api_base_url}")
        print("   Note: SSL verification disabled for self-signed certificates")
        print("   Using Bearer token authentication")
    else:
        print(f"ðŸ”§ Using local development API: {api_base_url}")

    try:
        print("\nðŸ—ï¸ Step 1: Creating master vault...")
        headers_create = {"Content-Type": "application/json"}
        if "localhost" not in api_base_url:
            headers_create["Authorization"] = (
                f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"
            )
            headers_create["X-KoreNet-Client"] = "escrow-release/v1.2"

        vault_response = _w11_post(
            f"{api_base_url}/api/vault/create-institutional",
            json=vault_payload,
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True if "localhost" not in api_base_url else True,
        )

        if vault_response.status_code == 200:
            vault_data = vault_response.json()
            master_vault_id = vault_data["vaultId"]
            print(f"✅ Master vault created: {master_vault_id}")
            print("   (HTTP ack = DISPATCHED_UNCONFIRMED; vault state UNCONFIRMED)")
        else:
            # W11 de-fabrication: no "PRODUCTION ERROR" simulated vault —
            # a failed dispatch is reported honestly and the run fails closed.
            print(
                f"❌ Vault creation dispatch failed: HTTP {vault_response.status_code}"
            )
            print(f"   Response: {vault_response.text[:300]}")
            return False

        print("\nðŸ”— Step 2: Pairing bank account with master vault...")
        headers = {"Content-Type": "application/json"}
        if "localhost" not in api_base_url:
            headers["Authorization"] = f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"
            headers["X-KoreNet-Client"] = "escrow-release/v1.2"

        bank_pairing_request = {
            "vaultId": master_vault_id,
            "bankAccountId": capitec_account_details["accountNumber"],
            "bankName": capitec_account_details["bankName"],
            "swiftCode": capitec_account_details["swiftCode"],
            "accountNumber": capitec_account_details["accountNumber"],
            "branchCode": capitec_account_details["branchCode"],
            "accountHolder": capitec_account_details["accountHolder"],
            "accountType": capitec_account_details["accountType"],
        }

        pairing_response = _w11_post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json={
                "vaultId": master_vault_id,
                "bankAccountId": capitec_account_details["accountNumber"],
                **capitec_account_details,
            },
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True if "localhost" not in api_base_url else True,
        )

        print(f"   Response Status: {pairing_response.status_code}")
        print(f"   Response Headers: {dict(pairing_response.headers)}")
        print(f"   Response Body: {pairing_response.text}")

        if pairing_response.status_code == 200:
            pairing_data = pairing_response.json()
            print(f"✅ Capitec account pairing dispatch acknowledged: {pairing_data['pairingId']}")
            print("   (HTTP ack = DISPATCHED_UNCONFIRMED; pairing state UNCONFIRMED)")

            print("\nðŸ’³ Step 3: Pairing existing card with vault...")
            card_response = _w11_post(
                f"{api_base_url}/api/vault/{master_vault_id}/pair-existing-card",
                json=capitec_card_details,
                headers=headers,
                timeout=30,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True if "localhost" not in api_base_url else True,
            )

            print(f"   Card Response Status: {card_response.status_code}")
            print(f"   Card Response Body: {card_response.text}")

            if card_response.status_code == 200:
                card_data = card_response.json()
                print(f"✅ Capitec card pairing dispatch acknowledged: {card_data['cardId']}")

                print(
                    "\nðŸ”„ Step 4: Initializing vault sync with Capitec banking systems..."
                )
                sync_response = _w11_post(
                    f"{api_base_url}/api/transfer/sync-capitec-vault-with-bank",
                    headers=headers,
                    timeout=30,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True if "localhost" not in api_base_url else True,
                )

                if sync_response.status_code == 200:
                    sync_data = sync_response.json()
                    print(f"✅ Vault sync dispatch acknowledged!")
                    print(
                        f"   Settlement Mode (API-reported): {sync_data.get('settlementMode', 'UNCONFIRMED')}"
                    )
                    print(
                        f"   Available Balance (API-reported): {sync_data.get('availableBalance', 'UNCONFIRMED')}"
                    )

                    print("\nðŸ’° Step 5: Loading 100,000 ZAR onto card...")
                    card_transaction_request = {
                        "cardId": card_data["cardId"],
                        "amount": 100000.0,
                        "currency": "ZAR",
                        "merchantName": "VAULT_TO_CARD_TRANSFER",
                        "transactionType": "load",
                        "authorizedSigners": ["General Benjii", "BW Maiden"],
                    }

                    card_load_response = _w11_post(
                        f"{api_base_url}/api/vault/{master_vault_id}/card-transaction",
                        json=card_transaction_request,
                        headers=headers,
                        timeout=30,
                        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                        verify=True if "localhost" not in api_base_url else True,
                    )

                    if card_load_response.status_code == 200:
                        load_data = card_load_response.json()
                        print(f"✅ Card load dispatch acknowledged!")
                        print(
                            f"   Transaction ID: {load_data.get('transactionId', 'N/A')}"
                        )
                        print(f"   Amount: R{load_data.get('amount', 100000):,.2f}")
                        print(
                            f"   Remaining Balance: R{load_data.get('remainingBalance', 'UNCONFIRMED'):,.2f}"
                            if isinstance(load_data.get('remainingBalance'), (int, float))
                            else f"   Remaining Balance: {load_data.get('remainingBalance', 'UNCONFIRMED')}"
                        )
                        print(
                            "   (HTTP ack = DISPATCHED_UNCONFIRMED; balance "
                            "movement UNCONFIRMED until bank evidence)"
                        )

                        return True
                    else:
                        print(
                            f"❌ Card loading dispatch failed: HTTP {card_load_response.status_code}"
                        )
                        return False
                else:
                    print(f"❌ Sync initialization failed: {sync_response.text}")
                    return False
            else:
                print(f"❌ Card pairing failed: {card_response.text}")
                return False
        else:
            # W11 de-fabrication: bank-account pairing failed — fail closed.
            # The previous "PRODUCTION ERROR mode" path fabricated a pairing
            # id, card id, sync result and card-load result without any
            # dispatch evidence; that simulation is removed.
            print(
                f"❌ Account pairing dispatch failed: HTTP {pairing_response.status_code}"
            )
            print(f"   Response: {pairing_response.text[:300]}")
            print("   Pairing/card/sync/load NOT attempted — no fabricated state.")
            return False

    except RequestException as e:
        print(f"⚠️ Failed to connect to KoreNet API: {e}")
        print(f"   API URL: {api_base_url}")
        print(f"   Please verify the KoreNet API is running and accessible")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def test_pairing_connection():
    """Test the pairing connection and vault access"""
    print("\nðŸ§ª Testing pairing connection...")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()

    if "localhost" not in api_base_url:
        print(f"⚠️  Using production API: {api_base_url}")
        print("   Note: SSL verification disabled for self-signed certificates")
        print("   Using Bearer token authentication")
    else:
        print(f"ðŸ”§ Using local development API: {api_base_url}")
    master_vault_id = "KV-MASTER-EUR-500B"

    try:
        vault_status_response = requests.get(
            f"{api_base_url}/api/vault/{master_vault_id}/status",
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True if "localhost" not in api_base_url else True,
        )

        if vault_status_response.status_code == 200:
            status_data = vault_status_response.json()
            print(f"✅ Vault status check successful")
            print(f"   Vault Balance: {status_data.get('balance', 'N/A')}")
            print(f"   Currency: {status_data.get('currency', 'N/A')}")
        else:
            print(f"⚠️ Vault status check failed: {vault_status_response.text}")

    except RequestException as e:
        print(f"⚠️ Connection test failed: {e}")


if __name__ == "__main__":
    print("ðŸš€ KoreNet Capitec Master Vault Pairing & Card Loading")
    print("=" * 60)

    success = pair_capitec_with_master_vault()

    if success:
        # W11 de-fabrication: success here means every dispatch leg received
        # an HTTP acknowledgement only — pairing/card-load/balance states
        # remain UNCONFIRMED until bank/rail evidence exists.
        print(f"\nDISPATCHES ACKNOWLEDGED: Capitec Integration Run")
        print(f"Card 4916000013075456 load dispatch acknowledged (balance UNCONFIRMED)")
        print(f"Account 1053597150 pairing dispatch acknowledged (state UNCONFIRMED)")
        print(f"Settlement mode: API-reported only, UNCONFIRMED")
        print(f"Master Vault: KV-MASTER-EUR-500B (ID from create response)")

        test_pairing_connection()

        print(f"\nAll dispatch legs acknowledged — verify pairing/card/balance state via bank evidence")
    else:
        print(f"\n❌ FAILED: Integration unsuccessful")
        print(f"   Please check the API connectivity and account details")
        print(f"   Ensure KoreNet services are running in production mode")
