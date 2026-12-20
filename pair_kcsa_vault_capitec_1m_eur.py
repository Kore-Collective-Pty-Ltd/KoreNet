#!/usr/bin/env python3
"""
Pair KCSA vault with Capitec account 1560706447 and card 528497XXXXXX7454 (MR C KOTZE)
Configure as primary funding source with STP, ledger sync, unlimited limits, and tight integration
Load with 2M ZAR and execute comprehensive vault synchronization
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
# Every state-changing POST below (bank-account pairing, card pairing, vault
# sync, card load, micro transaction, master-vault sync, fund release, proof
# PDF generation) is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. Duplicate -> fail
# closed (no dispatch); indeterminate -> reconcile, never auto-resubmit.
# HTTP 2xx is transport acknowledgement only — never proof of pairing, card
# loading, fund release, or balance movement.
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
    r"reference|identifier|hash|pairing_?id|transaction_?id|payment|"
    r"sync_?id|release_?id|document)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)
_W11_UUID_VALUE = _w11_re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-" r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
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
            _g,
            _pid,
            _instruction,
            _w11_idem.STATUS_INDETERMINATE,
            detail=f"HTTP {_code}",
        )
    elif 400 <= _code < 500:
        _w11_finish(
            _g, _pid, _instruction, _w11_idem.STATUS_REJECTED, detail=f"HTTP {_code}"
        )
    else:
        _w11_finish(
            _g,
            _pid,
            _instruction,
            _w11_idem.STATUS_ACKNOWLEDGED,
            detail=f"HTTP {_code}",
        )
    return _resp


def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        print("❌ No production JWT token found in environment variables")
        print("   Please set KORENET_PROD_TOKEN or JWT_BEARER")
        return None

    print("✅ Using production JWT token for authentication")

    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "kcsa-capitec-pairing/v1.0",
    }


def pair_kcsa_vault_with_capitec():
    """Pair KCSA vault with Capitec account and card, load 1M EUR, execute micro transaction"""

    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"

    capitec_account_details = {
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ",
        "accountNumber": "1560706447",
        "branchCode": "470010",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business",
    }

    capitec_card_details = {
        "cardNumber": "528497XXXXXX7454",
        "expiryDate": "06/27",
        "cvv": "***",
        "cardholderName": "MR C KOTZE",
        "cardType": "mastercard",
        "vaultLinked": True,
        "spendingEnabled": True,
        "primaryFundingSource": True,
    }

    print("ðŸ¦ Pairing KCSA Vault with Capitec Account and Card")
    print(f"KCSA Vault: {kcsa_vault_id}")
    print(f"Bank: {capitec_account_details['bankName']}")
    print(f"Account: {capitec_account_details['accountNumber']}")
    print(f"Card: {capitec_card_details['cardNumber']}")
    print(f"Cardholder: {capitec_card_details['cardholderName']}")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()

    if "localhost" not in api_base_url:
        print(f"⚠️  Using production API: {api_base_url}")
        print("   Note: SSL verification disabled for self-signed certificates")
        print("   Using Bearer token authentication")
    else:
        print(f"ðŸ”§ Using local development API: {api_base_url}")

    try:
        print("\nðŸ”— Step 1: Pairing bank account with KCSA vault...")
        pairing_response = _w11_post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json={
                "vaultId": kcsa_vault_id,
                "bankAccountId": capitec_account_details["accountNumber"],
                "enableSTP": True,
                "enableLedgerSync": True,
                "enableInfinityFeatures": True,
                "primaryFundingSource": True,
                "unlimitedLimits": True,
                "tightIntegration": True,
                **capitec_account_details,
            },
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True if "localhost" not in api_base_url else True,
        )

        print(f"   Response Status: {pairing_response.status_code}")
        print(f"   Response Body: {pairing_response.text}")

        if pairing_response.status_code == 200:
            pairing_data = pairing_response.json()
            print(
                f"✅ Capitec account pairing dispatch acknowledged: {pairing_data.get('pairingId', 'N/A')}"
            )
            print("   (HTTP ack = DISPATCHED_UNCONFIRMED; pairing state UNCONFIRMED)")

            print("\nðŸ’³ Step 2: Pairing card with KCSA vault...")
            card_response = _w11_post(
                f"{api_base_url}/api/vault/{kcsa_vault_id}/pair-existing-card",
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
                print(
                    f"✅ Capitec card pairing dispatch acknowledged: {card_data.get('cardId', 'N/A')}"
                )

                print(
                    "\nðŸ”„ Step 3: Initializing vault sync with Capitec banking systems..."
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

                    print("\nðŸ’° Step 4: Loading 2,000,000 ZAR onto card...")
                    card_load_request = {
                        "cardId": card_data.get("cardId"),
                        "amount": 2000000.0,
                        "currency": "ZAR",
                        "merchantName": "VAULT_TO_CARD_TRANSFER",
                        "transactionType": "load",
                        "authorizedSigners": ["General Benjii", "BW Maiden"],
                        "unlimitedLimits": True,
                        "primaryFundingSource": True,
                    }

                    card_load_response = _w11_post(
                        f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                        json=card_load_request,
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
                        print(
                            f"   Amount (API-reported): R{load_data.get('amount', 'UNCONFIRMED'):,.2f}"
                            if isinstance(load_data.get("amount"), (int, float))
                            else f"   Amount: {load_data.get('amount', 'UNCONFIRMED')}"
                        )
                        print(
                            f"   Remaining Balance: {load_data.get('remainingBalance', 'UNCONFIRMED')}"
                        )
                        print(
                            "   (HTTP ack = DISPATCHED_UNCONFIRMED; balance UNCONFIRMED)"
                        )

                        print("\nðŸ”„ Step 5: Executing micro transaction (100 ZAR)...")
                        micro_transaction_request = {
                            "cardId": card_data.get("cardId"),
                            "amount": 100.0,
                            "currency": "ZAR",
                            "merchantName": "MICRO_TRANSACTION_TEST",
                            "transactionType": "purchase",
                            "authorizedSigners": ["General Benjii", "BW Maiden"],
                        }

                        micro_response = _w11_post(
                            f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                            json=micro_transaction_request,
                            headers=headers,
                            timeout=30,
                            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                            verify=True if "localhost" not in api_base_url else True,
                        )

                        if micro_response.status_code == 200:
                            micro_data = micro_response.json()
                            print(f"✅ Micro transaction dispatch acknowledged!")
                            print(
                                f"   Transaction ID: {micro_data.get('transactionId', 'N/A')}"
                            )
                            print(
                                f"   Amount: {micro_data.get('amount', 'UNCONFIRMED')}"
                            )
                            print(
                                f"   Remaining Balance: {micro_data.get('remainingBalance', 'UNCONFIRMED')}"
                            )

                            print("\nðŸ”„ Step 6: Master vault synchronization...")
                            master_sync_response = _w11_post(
                                f"{api_base_url}/api/vault/sync-master-vault",
                                json={
                                    "vaultId": kcsa_vault_id,
                                    "operations": [
                                        {
                                            "type": "card_pairing",
                                            "cardId": card_data.get("cardId"),
                                        },
                                        {
                                            "type": "card_loading",
                                            "amount": 2000000.0,
                                            "currency": "ZAR",
                                        },
                                    ],
                                    "enableLedgerSync": True,
                                    "enableSTP": True,
                                },
                                headers=headers,
                                timeout=30,
                                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                                verify=True,
                            )

                            if master_sync_response.status_code == 200:
                                master_sync_data = master_sync_response.json()
                                print(f"✅ Master vault sync dispatch acknowledged!")
                                print(
                                    f"   Sync ID: {master_sync_data.get('sync_id', 'N/A')}"
                                )
                                print(f"   Settlement Mode: UNCONFIRMED")

                                print("\nðŸ”“ Step 7: Releasing funds from vault...")
                                release_response = _w11_post(
                                    f"{api_base_url}/api/vault/{kcsa_vault_id}/release-funds",
                                    json={
                                        "amount": 2000000.0,
                                        "currency": "ZAR",
                                        "releaseType": "card_funding",
                                        "targetCardId": card_data.get("cardId"),
                                    },
                                    headers=headers,
                                    timeout=30,
                                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                                    verify=True,
                                )

                                if release_response.status_code == 200:
                                    release_data = release_response.json()
                                    print(f"✅ Fund release dispatch acknowledged!")
                                    print(
                                        f"   Release ID: {release_data.get('releaseId', 'N/A')}"
                                    )
                                    print(
                                        "   (HTTP ack = DISPATCHED_UNCONFIRMED; funds movement UNCONFIRMED)"
                                    )

                                    print(
                                        "\nðŸ“„ Step 8: Generating comprehensive documentation..."
                                    )
                                    pdf_response = _w11_post(
                                        f"{api_base_url}/api/pdf/generate-card-pairing-proof",
                                        json={
                                            "vaultId": kcsa_vault_id,
                                            "cardId": card_data.get("cardId"),
                                            "cardholderName": "MR C KOTZE",
                                            "amount": 2000000.0,
                                            "currency": "ZAR",
                                            "features": [
                                                "STP",
                                                "LedgerSync",
                                                "UnlimitedLimits",
                                                "PrimaryFunding",
                                                "TightIntegration",
                                            ],
                                            "documentType": "CARD_PAIRING_PROOF",
                                        },
                                        headers=headers,
                                        timeout=30,
                                        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                                        verify=True,
                                    )

                                    if pdf_response.status_code == 200:
                                        pdf_data = pdf_response.json()
                                        print(
                                            f"✅ Documentation dispatch acknowledged!"
                                        )
                                        print(
                                            f"   PDF Path: {pdf_data.get('pdfPath', 'N/A')}"
                                        )
                                    else:
                                        print(
                                            f"⚠️ Documentation generation failed: {pdf_response.text}"
                                        )

                                    return True
                                else:
                                    print(
                                        f"❌ Fund release failed: {release_response.text}"
                                    )
                                    return False
                            else:
                                print(
                                    f"❌ Master vault sync failed: {master_sync_response.text}"
                                )
                                return False
                        else:
                            print(f"❌ Micro transaction failed: {micro_response.text}")
                            return False
                    else:
                        print(f"❌ Card loading failed: {card_load_response.text}")
                        return False
                else:
                    print(f"❌ Sync initialization failed: {sync_response.text}")
                    return False
            else:
                print(f"❌ Card pairing failed: {card_response.text}")
                return False
        else:
            print(f"❌ Account pairing failed: {pairing_response.text}")
            return False

    except RequestException as e:
        print(f"⚠️ Failed to connect to KoreNet API: {e}")
        print(f"   API URL: {api_base_url}")
        print(f"   Please verify the KoreNet API is running and accessible")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def test_vault_status():
    """Test the vault status and connectivity"""
    print("\nðŸ§ª Testing KCSA vault status...")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()
    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"

    try:
        vault_status_response = requests.get(
            f"{api_base_url}/api/vault/{kcsa_vault_id}/balance",
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True if "localhost" not in api_base_url else True,
        )

        if vault_status_response.status_code == 200:
            status_data = vault_status_response.json()
            print(f"✅ Vault status check successful")
            print(f"   Vault Balance: {status_data.get('balance', 'N/A')}")
            print(f"   Vault ID: {status_data.get('vaultId', 'N/A')}")
        else:
            print(f"⚠️ Vault status check failed: {vault_status_response.text}")

    except RequestException as e:
        print(f"⚠️ Connection test failed: {e}")


if __name__ == "__main__":
    print("ðŸš€ KCSA Vault Capitec Pairing & 2M ZAR Loading")
    print("=" * 60)

    success = pair_kcsa_vault_with_capitec()

    if success:
        # W11 de-fabrication: success means every dispatch leg received an
        # HTTP acknowledgement only — pairing/card-load/fund-release/balance
        # states remain UNCONFIRMED until bank/rail evidence exists.
        print(f"\nDISPATCHES ACKNOWLEDGED: KCSA-Capitec Integration Run")
        print(
            f"Card 528497XXXXXX7454 (MR C KOTZE) load dispatch acknowledged (balance UNCONFIRMED)"
        )
        print(f"Account 1560706447 pairing dispatch acknowledged (state UNCONFIRMED)")
        print(
            f"STP / Ledger Sync / Unlimited Limits / Tight Integration: API-requested only, UNCONFIRMED"
        )
        print(f"Master Vault Sync: dispatch acknowledged (effect UNCONFIRMED)")
        print(f"Fund Release: dispatch acknowledged (funds movement UNCONFIRMED)")
        print(
            f"Micro transaction (R100): dispatch acknowledged (settlement UNCONFIRMED)"
        )
        print(f"KCSA Vault: 550e8400-e29b-41d4-a716-446655440000")

        test_vault_status()

        print(f"\nAll dispatch legs acknowledged — verify state via bank/rail evidence")
    else:
        print(f"\n❌ FAILED: Integration unsuccessful")
        print(f"   Please check the API connectivity and account details")
        print(f"   Ensure KoreNet services are running in production mode")
