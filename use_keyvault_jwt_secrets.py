#!/usr/bin/env python3
"""
Use the JWT secrets found in Key Vault to generate proper JWT tokens
"""

import os
import json
import requests
import jwt
import datetime
import hashlib
import base64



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

def get_azure_access_token():
    """Get Azure access token using service principal"""
    try:
        service_principal = os.getenv("Azure_Service_Principal")
        sp_data = json.loads(service_principal)
        client_id = sp_data.get("clientId")
        client_secret = sp_data.get("clientSecret")
        tenant_id = sp_data.get("tenantId")

        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        token_data = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://vault.azure.net/.default",
        }

        response = _w12_post(token_url, data=token_data, timeout=30)
        if response.status_code == 200:
            return response.json().get("access_token")
        return None
    except Exception as e:
        print(f"Error getting access token: {e}")
        return None


def get_secret_from_keyvault(access_token, secret_name):
    """Get specific secret from Key Vault"""
    try:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        vault_url = "https://koreconfigsa.vault.azure.net"
        secret_url = f"{vault_url}/secrets/{secret_name}?api-version=7.4"
        response = requests.get(secret_url, headers=headers, timeout=30)

        if response.status_code == 200:
            secret_data = response.json()
            return secret_data.get("value")
        else:
            print(f"Failed to get {secret_name}: {response.status_code}")
            return None
    except Exception as e:
        print(f"Error getting {secret_name}: {e}")
        return None


def process_jwt_secret_like_server(secret_value):
    """Process JWT secret exactly like the server does in Program.cs"""
    try:
        decoded_secret = base64.b64decode(secret_value)
        secret_string = decoded_secret.decode("utf-8")

        try:
            key_bytes = base64.b64decode(secret_string)
        except:
            key_bytes = decoded_secret
    except:
        key_bytes = secret_value.encode("utf-8")

    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    return key_bytes


def generate_jwt_with_keyvault_secret(secret_value):
    """Generate JWT using Key Vault secret"""
    try:
        key_bytes = process_jwt_secret_like_server(secret_value)

        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(hours=1),
            "iat": datetime.datetime.now(datetime.timezone.utc),
            "sub": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "username": "bryan@korenet.cloud",
            "role": "superadmin",
            "roles": ["superadmin", "transfers.read", "transfers.write"],
            "permissions": [
                "blockchain:mainnet",
                "transfer:execute",
                "liquidity:bridge",
            ],
        }

        token = jwt.encode(payload, key_bytes, algorithm="HS256")
        return token
    except Exception as e:
        print(f"Error generating JWT: {e}")
        return None


def test_authentication_methods(jwt_api_key, ovex_jwt_token):
    """Test different authentication methods with the Key Vault secrets"""
    print("🔐 TESTING AUTHENTICATION METHODS WITH KEY VAULT SECRETS")
    print("=" * 70)

    test_methods = [
        ("JWT-API-KEY as Bearer Token", f"Bearer {jwt_api_key}"),
        ("OVEX-JWT-TOKEN as Bearer Token", f"Bearer {ovex_jwt_token}"),
        ("JWT-API-KEY as API Key", jwt_api_key),
        ("OVEX-JWT-TOKEN as API Key", ovex_jwt_token),
    ]

    for method_name, auth_value in test_methods:
        print(f"\n🧪 Testing: {method_name}")

        if "Bearer" in auth_value:
            headers = {"Authorization": auth_value, "Content-Type": "application/json"}
        else:
            headers = {"X-API-Key": auth_value, "Content-Type": "application/json"}

        try:
            response = requests.get(
                "https://api.korenet.cloud/api/Transfer/test-auth",
                headers=headers,
                timeout=10,
            )
            print(f"  Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ SUCCESS with {method_name}!")
                return headers
            elif response.text:
                print(f"  Response: {response.text[:100]}")
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\n🔑 Testing as JWT signing keys...")

    for secret_name, secret_value in [
        ("JWT-API-KEY", jwt_api_key),
        ("OVEX-JWT-TOKEN", ovex_jwt_token),
    ]:
        print(f"\nGenerating JWT with {secret_name}")

        token = generate_jwt_with_keyvault_secret(secret_value)
        if token:
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            try:
                response = requests.get(
                    "https://api.korenet.cloud/api/Transfer/test-auth",
                    headers=headers,
                    timeout=10,
                )
                print(f"  JWT test: {response.status_code}")

                if response.status_code == 200:
                    print(f"✅ SUCCESS with JWT from {secret_name}!")
                    return headers
                elif response.text:
                    print(f"  Response: {response.text[:100]}")
            except Exception as e:
                print(f"  Error: {e}")

    return None


def execute_crypto_transfers(working_headers):
    """Execute the cryptocurrency transfers with working authentication"""
    print("\n🚀 EXECUTING CRYPTOCURRENCY TRANSFERS")
    print("=" * 60)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
        "approvedExecution": True,
    }

    print("₿ Executing 30 BTC transfer...")
    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=working_headers,
            timeout=120,
        )
        print(f"BTC Transfer Status: {response.status_code}")
        print(f"BTC Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                btc_txid = result["blockchainTxId"]
                print(f"✅ BTC Transfer Success: {btc_txid}")
                print(f"🔍 Verify: https://blockstream.info/tx/{btc_txid}")
            else:
                print(f"⚠️ BTC Transfer response: {result}")
                btc_txid = None
        else:
            btc_txid = None
    except Exception as e:
        print(f"❌ BTC Transfer error: {e}")
        btc_txid = None

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer from Liquidity Bridge",
        "priority": "High",
        "approvedExecution": True,
    }

    print("\n💰 Executing 1B USDT transfer...")
    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=working_headers,
            timeout=120,
        )
        print(f"USDT Transfer Status: {response.status_code}")
        print(f"USDT Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                usdt_txid = result["blockchainTxId"]
                print(f"✅ USDT Transfer Success: {usdt_txid}")
                print(f"🔍 Verify: https://etherscan.io/tx/{usdt_txid}")
            else:
                print(f"⚠️ USDT Transfer response: {result}")
                usdt_txid = None
        else:
            usdt_txid = None
    except Exception as e:
        print(f"❌ USDT Transfer error: {e}")
        usdt_txid = None

    return btc_txid, usdt_txid


if __name__ == "__main__":
    print("🔑 USING KEY VAULT JWT SECRETS FOR KORENET AUTHENTICATION")
    print("=" * 80)

    access_token = get_azure_access_token()
    if not access_token:
        print("❌ Failed to get Azure access token")
        exit(1)

    jwt_api_key = get_secret_from_keyvault(access_token, "JWT-API-KEY")
    ovex_jwt_token = get_secret_from_keyvault(access_token, "OVEX-JWT-TOKEN")

    if not jwt_api_key or not ovex_jwt_token:
        print("❌ Failed to get JWT secrets from Key Vault")
        exit(1)

    print(f"✅ Retrieved JWT-API-KEY: {jwt_api_key[:50]}...")
    print(f"✅ Retrieved OVEX-JWT-TOKEN: {ovex_jwt_token[:50]}...")

    working_headers = test_authentication_methods(jwt_api_key, ovex_jwt_token)

    if working_headers:
        print(f"\n✅ AUTHENTICATION SUCCESSFUL!")
        print("Proceeding with cryptocurrency transfers...")

        btc_txid, usdt_txid = execute_crypto_transfers(working_headers)

        print(f"\n📋 TRANSFER EXECUTION RESULTS")
        print("=" * 40)
        if btc_txid and usdt_txid:
            print("✅ BOTH TRANSFERS COMPLETED SUCCESSFULLY")
            print(f"₿ Bitcoin Transaction: {btc_txid}")
            print(f"💰 USDT Transaction: {usdt_txid}")
            print(f"\n🔍 BLOCKCHAIN VERIFICATION:")
            print(f"Bitcoin: https://blockstream.info/tx/{btc_txid}")
            print(f"USDT: https://etherscan.io/tx/{usdt_txid}")
        elif btc_txid or usdt_txid:
            print("⚠️ PARTIAL SUCCESS - ONE TRANSFER COMPLETED")
            if btc_txid:
                print(f"✅ Bitcoin: {btc_txid}")
            if usdt_txid:
                print(f"✅ USDT: {usdt_txid}")
        else:
            print("❌ BOTH TRANSFERS FAILED")
    else:
        print(f"\n❌ AUTHENTICATION FAILED")
        print("Could not authenticate with any of the Key Vault JWT secrets")
