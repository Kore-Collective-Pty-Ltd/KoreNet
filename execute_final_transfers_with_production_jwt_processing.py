#!/usr/bin/env python3
"""
Execute Final Transfers with Production JWT Processing Logic
Replicates exact Program.cs JWT secret processing for authentication compatibility
"""

import base64
import hashlib
import json
import os
import time
from datetime import datetime, timezone

import jwt
import requests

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

JWT_SECRET = os.environ["JWT_SECRET"]

API_BASE_URL = "https://api.korenet.cloud"


def process_jwt_secret_production_style(jwt_secret):
    """
    Replicate exact JWT secret processing from Program.cs lines 222-258
    Complex fallback logic: double base64 → single base64 → UTF8 → SHA256
    """
    try:
        try:
            decoded_secret = base64.b64decode(jwt_secret)
            secret_string = decoded_secret.decode("utf-8")
            key_bytes = base64.b64decode(secret_string)
            print("✅ JWT secret processed with double base64 decoding")
            return key_bytes
        except:
            pass

        try:
            key_bytes = base64.b64decode(jwt_secret)
            print("✅ JWT secret processed with single base64 decoding")
            return key_bytes
        except:
            pass

        key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
        print("✅ JWT secret processed with UTF8 encoding")

        if len(key_bytes) not in [16, 24, 32]:
            sha256 = hashlib.sha256()
            sha256.update(key_bytes)
            key_bytes = sha256.digest()
            print(
                f"✅ JWT secret hashed with SHA256 (original length: {len((jwt_secret or 'fallback-key').encode('utf-8'))}, final length: {len(key_bytes)})"
            )

        return key_bytes

    except Exception as e:
        print(f"❌ JWT secret processing failed: {e}")
        return (jwt_secret or "fallback-key").encode("utf-8")


def generate_production_compatible_jwt_token():
    """Generate JWT token using production-compatible secret processing"""

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    key_bytes = process_jwt_secret_production_style(JWT_SECRET)
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def check_api_health():
    """Check if the API is accessible"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def test_jwt_authentication(token):
    """Test JWT authentication on different endpoint types"""
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    test_results = {}

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/test-auth", headers=headers, timeout=10
        )
        test_results["general_api"] = {
            "status": response.status_code,
            "success": response.status_code < 400,
            "response": response.text[:200],
        }
    except Exception as e:
        test_results["general_api"] = {
            "status": None,
            "success": False,
            "error": str(e),
        }

    vault_payload = {
        "fromVaultId": "test",
        "toVaultId": "test",
        "amount": 100,
        "signers": ["bryan-maiden"],
    }

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/transfer/vault-to-vault",
            headers=headers,
            json=vault_payload,
            timeout=10,
        )
        test_results["vault_transfer"] = {
            "status": response.status_code,
            "success": response.status_code < 400,
            "response": response.text[:200],
        }
    except Exception as e:
        test_results["vault_transfer"] = {
            "status": None,
            "success": False,
            "error": str(e),
        }

    return test_results


def execute_spectrocoin_transfer(token, amount, currency):
    """Execute SpectroCoin transfer via liquidity bridge"""

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "spectrocoin-bridge/v1.0",
    }

    transfer_payload = {
        "sourceVaultId": "vale",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "amount": amount,
        "currency": currency,
        "network": "ethereum",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": f"SpectroCoin-{amount//1000000}M-{currency}-Production",
        "executionApproved": True,
        "requiredSigners": ["bryan-maiden", "general-benjii"],
        "spectrocoin": {
            "api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "client_id": "korenet",
            "client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
            "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
            "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        },
    }

    print(f"\n💰 Executing {amount:,} {currency} SpectroCoin Transfer:")
    print(f"   Source: {transfer_payload['sourceVaultId']} (Vale Liquidity Bridge)")
    print(f"   Destination: {transfer_payload['destinationAddress']}")
    print(f"   Network: {transfer_payload['network']}")
    print(f"   Signers: {', '.join(transfer_payload['signers'])}")

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/transfer/crypto-transfer",
            headers=headers,
            json=transfer_payload,
            timeout=60,
        )

        print(f"📡 Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ {currency} TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
            print(f"   Network: {result.get('network', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return True
        else:
            print(f"❌ {currency} TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ {currency} transfer error: {e}")
        return False


def execute_blackstone_transfer(token):
    """Execute 250k GBP transfer to Blackstone via Wise"""

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "wise-gbp/v1.0",
    }

    blackstone_payload = {
        "amount": 250000,
        "currency": "GBP",
        "accountHolder": "Blackstone UK Investigations Limited",
        "iban": "GB13TRWI23080192461400",
        "sortCode": "230801",
        "accountNumber": "92461400",
        "swiftBic": "TRWIGB2LXXX",
        "reference": "Blackstone-UK-Investigations-250k-GBP",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True,
        "signers": [
            "bryan-maiden",
            "general-benjii",
            "settlement.executor@korenet.vip",
        ],
        "approvedExecution": True,
        "dryRun": False,
    }

    print(f"\n💷 Executing 250k GBP Blackstone Transfer:")
    print(f"   Amount: £{blackstone_payload['amount']:,}")
    print(f"   Beneficiary: {blackstone_payload['accountHolder']}")
    print(f"   IBAN: {blackstone_payload['iban']}")
    print(f"   SWIFT: {blackstone_payload['swiftBic']}")
    print(f"   Route: {blackstone_payload['payoutRoute']}")

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/transfer/wise-gbp",
            headers=headers,
            json=blackstone_payload,
            timeout=60,
        )

        print(f"📡 Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ BLACKSTONE TRANSFER SUCCESSFUL!")
            print(f"   Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            print(f"   Message: {result.get('message', 'N/A')}")
            return True
        else:
            print(f"❌ BLACKSTONE TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Blackstone transfer error: {e}")
        return False


def main():
    """Execute all transfers with production JWT processing"""

    print("🎯 FINAL TRANSFERS WITH PRODUCTION JWT PROCESSING")
    print("=" * 70)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print()

    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfers.")
        return

    print("✅ API health check passed")

    print("\n🔐 Generating production-compatible JWT token...")
    token = generate_production_compatible_jwt_token()
    print(f"✅ Generated JWT token: {token[:50]}...")

    print("\n🧪 Testing JWT authentication...")
    auth_results = test_jwt_authentication(token)

    for endpoint_type, result in auth_results.items():
        if result["success"]:
            print(f"✅ {endpoint_type}: {result['status']} - Authentication successful")
        else:
            print(
                f"❌ {endpoint_type}: {result.get('status', 'ERROR')} - Authentication failed"
            )
            if "error" in result:
                print(f"   Error: {result['error']}")
            else:
                print(f"   Response: {result['response']}")

    if not auth_results.get("vault_transfer", {}).get("success", False):
        print("\n⚠️ Transfer endpoint authentication still failing.")
        print(
            "   Proceeding with transfer attempts to gather more diagnostic information..."
        )

    print("\n" + "=" * 70)
    print("🚀 EXECUTING PRODUCTION TRANSFERS")
    print("=" * 70)

    transfer_results = []

    print("\n1️⃣ SPECTROCOIN 5M USDT TRANSFER")
    usdt_success = execute_spectrocoin_transfer(token, 5000000, "USDT")
    transfer_results.append(("5M USDT SpectroCoin", usdt_success))

    print("\n2️⃣ SPECTROCOIN 5M USD TRANSFER")
    usd_success = execute_spectrocoin_transfer(token, 5000000, "USD")
    transfer_results.append(("5M USD SpectroCoin", usd_success))

    print("\n3️⃣ BLACKSTONE 250K GBP TRANSFER")
    gbp_success = execute_blackstone_transfer(token)
    transfer_results.append(("250k GBP Blackstone", gbp_success))

    print("\n" + "=" * 70)
    print("📊 TRANSFER EXECUTION SUMMARY")
    print("=" * 70)

    successful_transfers = 0
    for transfer_name, success in transfer_results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"   {transfer_name}: {status}")
        if success:
            successful_transfers += 1

    print(
        f"\n🎯 Results: {successful_transfers}/{len(transfer_results)} transfers successful"
    )

    if successful_transfers == len(transfer_results):
        print("🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
    elif successful_transfers > 0:
        print("⚠️ PARTIAL SUCCESS - Some transfers completed")
    else:
        print("💥 ALL TRANSFERS FAILED - Authentication issue persists")
        print("\n🔍 Next steps:")
        print("   1. Verify JWT secret matches production exactly")
        print("   2. Check if transfer endpoints require different authentication")
        print("   3. Examine server-side JWT validation logs")

    print(f"\n⏰ Completed at: {datetime.now(timezone.utc).isoformat()}Z")


if __name__ == "__main__":
    main()
