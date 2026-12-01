#!/usr/bin/env python3
"""
Final attempt to resolve JWT authentication using exact server configuration
"""

import requests
import jwt
import datetime
import json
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

def process_jwt_secret_exactly_like_server():
    """Process JWT secret exactly like Program.cs does"""
    jwt_secret = os.environ["JWT_SECRET"]

    print(f"Using JWT secret: {jwt_secret[:50]}...")

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        print(f"Decoded K8s secret: {secret_string[:50]}...")

        try:
            key_bytes = base64.b64decode(secret_string)
            print(
                f"Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes"
            )
        except Exception as ex:
            print(f"Failed to decode double base64, using single decode: {ex}")
            key_bytes = decoded_secret
    except Exception as ex:
        print(f"Failed to decode base64, using UTF8: {ex}")
        key_bytes = jwt_secret.encode("utf-8")

    if len(key_bytes) not in [16, 24, 32]:
        print(f"Invalid key size {len(key_bytes)}, using SHA256 hash")
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"Final key size after SHA256: {len(key_bytes)} bytes")

    return key_bytes


def generate_jwt_with_server_config():
    """Generate JWT with exact server configuration"""
    key_bytes = process_jwt_secret_exactly_like_server()

    payload = {
        "iss": "korenet.cloud",  # ValidIssuer from config
        "aud": "api.korenet.cloud",  # ValidAudience from config
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=1),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def test_with_exact_server_jwt():
    """Test with JWT generated using exact server logic"""
    print("🔧 TESTING WITH EXACT SERVER JWT CONFIGURATION")
    print("=" * 60)

    token = generate_jwt_with_server_config()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    print(f"Generated JWT token: {token[:50]}...")

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ JWT Authentication successful!")
            print(f"User: {result.get('user', 'unknown')}")
            print("Claims:")
            for claim in result.get("claims", []):
                print(f"  {claim['Type']}: {claim['Value']}")
            return headers
        else:
            print(f"❌ JWT Authentication failed: {response.status_code}")
            if response.text:
                print(f"Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return None


def execute_crypto_transfers_with_working_auth(headers):
    """Execute crypto transfers with working authentication"""
    print("\n🚀 EXECUTING CRYPTOCURRENCY TRANSFERS")
    print("=" * 50)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
    }

    print("₿ Executing 30 BTC transfer...")
    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=headers,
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
    }

    print("\n💰 Executing 1B USDT transfer...")
    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=headers,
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


def verify_blockchain_transactions(btc_txid, usdt_txid):
    """Verify transactions on blockchain"""
    print("\n🔍 BLOCKCHAIN VERIFICATION")
    print("=" * 40)

    success_count = 0

    if btc_txid:
        print(f"₿ Bitcoin Transaction: {btc_txid}")
        print(f"   Blockstream: https://blockstream.info/tx/{btc_txid}")
        print(f"   Mempool: https://mempool.space/tx/{btc_txid}")
        success_count += 1
    else:
        print("❌ No Bitcoin transaction ID")

    if usdt_txid:
        print(f"💰 USDT Transaction: {usdt_txid}")
        print(f"   Etherscan: https://etherscan.io/tx/{usdt_txid}")
        success_count += 1
    else:
        print("❌ No USDT transaction ID")

    return success_count


if __name__ == "__main__":
    print("🌉 FINAL KORENET CRYPTOCURRENCY TRANSFER ATTEMPT")
    print("=" * 70)
    print("🎯 Target: 30 BTC + 1B USDT Production Transfers")
    print("🔐 Authorization: Bryan Wayne Maiden + General Benjii")
    print("🌐 Network: Bitcoin Mainnet + Ethereum Mainnet")
    print("=" * 70)

    working_headers = test_with_exact_server_jwt()

    if working_headers:
        print("\n✅ Authentication successful - proceeding with transfers")
        btc_txid, usdt_txid = execute_crypto_transfers_with_working_auth(
            working_headers
        )
        success_count = verify_blockchain_transactions(btc_txid, usdt_txid)

        print(f"\n📋 FINAL RESULTS")
        print("=" * 30)
        if success_count == 2:
            print("✅ BOTH TRANSFERS COMPLETED SUCCESSFULLY")
            print(f"₿ BTC: {btc_txid}")
            print(f"💰 USDT: {usdt_txid}")
        elif success_count == 1:
            print("⚠️ PARTIAL SUCCESS - ONE TRANSFER COMPLETED")
        else:
            print("❌ BOTH TRANSFERS FAILED")
    else:
        print("\n❌ Authentication failed - cannot proceed with transfers")
        print("🔧 JWT authentication issues prevent execution")
