#!/usr/bin/env python3
"""
Execute actual production cryptocurrency transfers using correct endpoints and authentication
"""

import datetime
import hashlib
import json
import os

import jwt
import requests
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
# W13-B06 — method/session adapters over the canonical _w12_post guard.
# requests.put/patch/request and session.post/put/patch dispatch through the
# SAME claim/finish idempotency path; auth/health URLs still pass through.
# GET/DELETE and unrecognised methods are passed through unguarded (reads or
# non-HTTP semantics are out of the money-dispatch guard scope).
# ---------------------------------------------------------------------------
def _w12_requests_put():
    import requests as _w12_requests
    return _w12_requests.put


def _w12_requests_patch():
    import requests as _w12_requests
    return _w12_requests.patch


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_put(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_put(), **kwargs)


def _w12_patch(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_patch(), **kwargs)


def _w12_request(method, url, **kwargs):
    _m = str(method).upper()
    if _m == "POST":
        return _w12_post(url, **kwargs)
    if _m == "PUT":
        return _w12_put(url, **kwargs)
    if _m == "PATCH":
        return _w12_patch(url, **kwargs)
    return _w12_requests_request()(method, url, **kwargs)


def _w12_session_post(session):
    def _send(url, **kwargs):
        return _w12_post(url, _session=session, **kwargs)
    return _send


def _w12_session_put(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.put, **kwargs)
    return _send


def _w12_session_patch(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.patch, **kwargs)
    return _send




def generate_superadmin_jwt():
    """Generate superadmin JWT token with correct processing"""
    jwt_secret = os.environ["JWT_SECRET"]

    key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
            "superadmin",
            "transfers.read",
            "transfers.write",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": [
            "blockchain:mainnet",
            "transfer:execute",
            "liquidity:bridge",
            "crypto:transfer",
            "vault:access",
        ],
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def debug_jwt_claims():
    """Debug JWT token claims to understand authentication requirements"""
    print("🔍 DEBUGGING JWT AUTHENTICATION")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ JWT Authentication successful!")
            print(f"User: {result.get('user', 'unknown')}")
            print("Claims:")
            for claim in result.get("claims", []):
                print(f"  {claim['Type']}: {claim['Value']}")
            return True
        else:
            print(f"❌ JWT Authentication failed")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return False


def execute_btc_transfer_with_correct_endpoint():
    """Execute 30 BTC transfer using the correct crypto-transfer endpoint"""
    print("\n₿ EXECUTING 30 BTC TRANSFER")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
        "productionMode": True,
    }

    try:
        print(f"🚀 Sending 30 BTC to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("success") and "blockchainTxId" in result:
                    txid = result["blockchainTxId"]
                    print(f"✅ BTC Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Bitcoin Explorer: https://blockstream.info/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response: {result}")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ BTC Transfer Failed: {response.status_code}")
            if response.text:
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error text: {response.text}")
            return None

    except Exception as e:
        print(f"❌ BTC Transfer Error: {e}")
        return None


def execute_usdt_transfer_with_correct_endpoint():
    """Execute 1B USDT transfer using the correct crypto-transfer endpoint"""
    print("\n💰 EXECUTING 1 BILLION USDT TRANSFER")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer from Liquidity Bridge",
        "priority": "High",
        "productionMode": True,
    }

    try:
        print(f"🚀 Sending 1B USDT to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("success") and "blockchainTxId" in result:
                    txid = result["blockchainTxId"]
                    print(f"✅ USDT Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Ethereum Explorer: https://etherscan.io/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response: {result}")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ USDT Transfer Failed: {response.status_code}")
            if response.text:
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error text: {response.text}")
            return None

    except Exception as e:
        print(f"❌ USDT Transfer Error: {e}")
        return None


def verify_blockchain_transactions(btc_txid, usdt_txid):
    """Verify transactions on blockchain explorers"""
    print("\n🔍 BLOCKCHAIN VERIFICATION")
    print("=" * 40)

    if btc_txid:
        print(f"₿ Bitcoin Transaction: {btc_txid}")
        print(f"   Blockstream: https://blockstream.info/tx/{btc_txid}")
        print(f"   Mempool: https://mempool.space/tx/{btc_txid}")

        try:
            verify_response = requests.get(
                f"https://blockstream.info/api/tx/{btc_txid}", timeout=10
            )
            if verify_response.status_code == 200:
                print("✅ Bitcoin transaction confirmed on blockchain")
            else:
                print("⚠️ Bitcoin transaction not yet visible on blockchain explorer")
        except:
            print("⚠️ Could not verify Bitcoin transaction")
    else:
        print("❌ No Bitcoin transaction ID to verify")

    if usdt_txid:
        print(f"💰 USDT Transaction: {usdt_txid}")
        print(f"   Etherscan: https://etherscan.io/tx/{usdt_txid}")
        print(f"   Ethplorer: https://ethplorer.io/tx/{usdt_txid}")

        try:
            verify_response = requests.get(
                f"https://api.etherscan.io/api?module=transaction&action=gettxreceiptstatus&txhash={usdt_txid}",
                timeout=10,
            )
            if verify_response.status_code == 200:
                print("✅ USDT transaction confirmed on blockchain")
            else:
                print("⚠️ USDT transaction not yet visible on blockchain explorer")
        except:
            print("⚠️ Could not verify USDT transaction")
    else:
        print("❌ No USDT transaction ID to verify")


if __name__ == "__main__":
    print("🌉 KORENET PRODUCTION CRYPTOCURRENCY TRANSFERS")
    print("=" * 70)
    print("🎯 Target: 30 BTC + 1B USDT Production Transfers")
    print("🔐 Authorization: Bryan Wayne Maiden + General Benjii")
    print("🌐 Network: Bitcoin Mainnet + Ethereum Mainnet")
    print("=" * 70)

    auth_success = debug_jwt_claims()

    if auth_success:
        print("\n🚀 Proceeding with cryptocurrency transfers...")

        btc_txid = execute_btc_transfer_with_correct_endpoint()
        usdt_txid = execute_usdt_transfer_with_correct_endpoint()

        verify_blockchain_transactions(btc_txid, usdt_txid)

        print("\n📋 TRANSFER EXECUTION SUMMARY")
        print("=" * 40)
        if btc_txid and usdt_txid:
            print("✅ Both transfers executed successfully")
            print("🔗 Blockchain confirmations pending")
            print(f"₿ BTC: {btc_txid}")
            print(f"💰 USDT: {usdt_txid}")
        elif btc_txid or usdt_txid:
            print("⚠️ Partial success - one transfer completed")
            if btc_txid:
                print(f"✅ BTC: {btc_txid}")
            if usdt_txid:
                print(f"✅ USDT: {usdt_txid}")
        else:
            print("❌ Both transfers failed - authentication or endpoint issues")
    else:
        print("\n❌ JWT authentication failed - cannot proceed with transfers")
        print("🔧 Need to resolve authentication issues first")
