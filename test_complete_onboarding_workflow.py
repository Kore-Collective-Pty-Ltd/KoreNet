#!/usr/bin/env python3
"""
Test the complete KoreNet user onboarding workflow with signature generation
"""

import requests
import json
import jwt
import base64
from datetime import datetime, timedelta, timezone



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

def generate_admin_jwt():
    """Generate admin JWT for approval operations"""
    import os

    jwt_secret_b64 = os.getenv("JWT_SECRET")
    if not jwt_secret_b64:
        raise ValueError("JWT_SECRET environment variable is required for testing")

    try:
        jwt_secret = base64.b64decode(jwt_secret_b64)
    except:
        jwt_secret = jwt_secret_b64.encode("utf-8")

    payload = {
        "sub": "admin-user",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": "Admin User",
        "role": "admin",
        "permissions": ["user_approval", "vault_access"],
    }

    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def generate_user_jwt(user_id, username):
    """Generate user JWT for signing operations"""
    import os

    jwt_secret_b64 = os.getenv("JWT_SECRET")
    if not jwt_secret_b64:
        raise ValueError("JWT_SECRET environment variable is required for testing")

    try:
        jwt_secret = base64.b64decode(jwt_secret_b64)
    except:
        jwt_secret = jwt_secret_b64.encode("utf-8")

    payload = {
        "sub": user_id,
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": username,
        "role": "vip_user" if "@korenet.vip" in username else "standard_user",
        "vault_access": ["kcsa"] if "@korenet.vip" in username else [],
    }

    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def test_bryan_maiden_vip_onboarding():
    """Test Bryan Maiden VIP user onboarding for KCSA vault access"""
    print("🔐 Testing Bryan Maiden VIP User Onboarding")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    print("\n📝 Step 1: Register Bryan Maiden as VIP User")
    registration_response = _w12_post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Bryan Maiden",
            "email": "bmaiden@gdcbs.org",
            "userType": "vip",
            "requestedVaultAccess": ["kcsa"],
        },
        headers={"Content-Type": "application/json"},
    )

    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ User registered: {reg_data.get('username')}")
        print(f"User ID: {reg_data.get('userId')}")
        print(f"Domain: @korenet.vip")
        print(f"Public Key: {reg_data.get('publicKey', 'N/A')[:50]}...")
        print(f"Requires Approval: {reg_data.get('requiresApproval')}")

        user_id = reg_data.get("userId")
        username = reg_data.get("username")

        print("\n👨‍💼 Step 2: Admin Approval for KCSA Vault Access")
        admin_jwt = generate_admin_jwt()
        approval_response = _w12_post(
            f"{base_url}/api/onboarding/approve-user",
            json={"userId": user_id, "approvedVaultAccess": ["kcsa"]},
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}",
            },
        )

        print(f"Approval Status: {approval_response.status_code}")
        if approval_response.status_code == 200:
            print("✅ Bryan Maiden approved for KCSA vault access")

            print("\n🔐 Step 3: Generate Signing Certificate")
            user_jwt = generate_user_jwt(user_id, username)
            cert_response = _w12_post(
                f"{base_url}/api/onboarding/generate-signing-certificate",
                json={
                    "operations": ["crypto_withdrawal", "vault_transfer"],
                    "validityMinutes": 15,
                },
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {user_jwt}",
                },
            )

            print(f"Certificate Status: {cert_response.status_code}")
            if cert_response.status_code == 200:
                cert_data = cert_response.json()
                print(f"✅ Certificate generated: {cert_data.get('certificateId')}")
                print(f"Valid until: {cert_data.get('validUntil')}")

                print("\n✍️ Step 4: Sign 1000 USDT Transfer Payload")
                transfer_payload = {
                    "fromVaultId": "12345678-1234-5678-9abc-123456789012",
                    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    "amount": 1000.0,
                    "currency": "USDT",
                    "transferType": "crypto_withdrawal",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

                sign_response = _w12_post(
                    f"{base_url}/api/onboarding/sign-payload",
                    json={
                        "payload": json.dumps(transfer_payload, sort_keys=True),
                        "algorithm": "ECDSA-SHA256",
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {user_jwt}",
                    },
                )

                print(f"Signing Status: {sign_response.status_code}")
                if sign_response.status_code == 200:
                    sign_data = sign_response.json()
                    print(f"✅ Payload signed: {sign_data.get('signatureId')}")
                    print(f"Signature: {sign_data.get('signature')[:50]}...")

                    print(
                        "\n💰 Step 5: Execute 1000 USDT Transfer with Bryan's Signature"
                    )
                    transfer_request = {
                        "request": {
                            **transfer_payload,
                            "signers": [username],
                            "signatures": [
                                {
                                    "signer": username,
                                    "signature": sign_data.get("signature"),
                                    "publicKey": sign_data.get("publicKey"),
                                    "algorithm": "ECDSA-SHA256",
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                            ],
                        }
                    }

                    transfer_response = _w12_post(
                        f"{base_url}/api/transfer/crypto-transfer",
                        json=transfer_request,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {user_jwt}",
                        },
                    )

                    print(f"Transfer Status: {transfer_response.status_code}")
                    if transfer_response.status_code == 200:
                        transfer_data = transfer_response.json()
                        print(f"✅ USDT transfer successful!")
                        print(f"Transfer ID: {transfer_data.get('transferId')}")
                        print(
                            f"Blockchain TX: {transfer_data.get('blockchainTxId', 'Pending')}"
                        )
                        print(f"Amount: 1000 USDT")
                        print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
                        return True, transfer_data
                    else:
                        print(f"❌ Transfer failed: {transfer_response.text}")
                else:
                    print(f"❌ Signing failed: {sign_response.text}")
            else:
                print(f"❌ Certificate generation failed: {cert_response.text}")
        else:
            print(f"❌ Approval failed: {approval_response.text}")
    else:
        print(f"❌ Registration failed: {registration_response.text}")

    return False, None


def test_standard_user_onboarding():
    """Test standard user onboarding with @korenet.cloud domain"""
    print("\n🌐 Testing Standard User Onboarding (@korenet.cloud)")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    registration_response = _w12_post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "John Smith",
            "email": "john.smith@example.com",
            "userType": "standard",
            "requestedVaultAccess": [],
        },
        headers={"Content-Type": "application/json"},
    )

    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ Standard user registered: {reg_data.get('username')}")
        print(f"Domain: @korenet.cloud")
        print(f"Auto-approved: {not reg_data.get('requiresApproval', True)}")
        return True, reg_data
    else:
        print(f"❌ Standard registration failed: {registration_response.text}")

    return False, None


def test_username_collision_handling():
    """Test username collision handling with incremental counters"""
    print("\n🔄 Testing Username Collision Handling")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    first_response = _w12_post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Test User",
            "email": "test1@example.com",
            "userType": "standard",
        },
        headers={"Content-Type": "application/json"},
    )

    second_response = _w12_post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Test User",
            "email": "test2@example.com",
            "userType": "standard",
        },
        headers={"Content-Type": "application/json"},
    )

    if first_response.status_code == 200 and second_response.status_code == 200:
        first_username = first_response.json().get("username")
        second_username = second_response.json().get("username")

        print(f"First user: {first_username}")
        print(f"Second user: {second_username}")

        if first_username != second_username and ".2@" in second_username:
            print("✅ Username collision handling works correctly")
            return True
        else:
            print("❌ Username collision handling failed")
    else:
        print("❌ Failed to test collision handling")

    return False


if __name__ == "__main__":
    print("🚀 KoreNet Complete User Onboarding System Test")
    print("=" * 60)

    results = {}

    bryan_success, bryan_transfer = test_bryan_maiden_vip_onboarding()
    results["bryan_vip_onboarding"] = bryan_success

    standard_success, standard_data = test_standard_user_onboarding()
    results["standard_onboarding"] = standard_success

    collision_success = test_username_collision_handling()
    results["collision_handling"] = collision_success

    print("\n📊 Complete Test Results Summary")
    print("=" * 60)
    for test_name, success in results.items():
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name.replace('_', ' ').title()}: {status}")

    all_passed = all(results.values())
    print(
        f"\nOverall Status: {'🎉 ALL TESTS PASSED' if all_passed else '⚠️ SOME TESTS FAILED'}"
    )

    if bryan_success and bryan_transfer:
        print("\n🎯 KCSA Vault Transfer Summary")
        print("=" * 60)
        print("✅ Bryan Maiden successfully onboarded as VIP user")
        print("✅ KCSA vault access approved")
        print("✅ Cryptographic signing certificate generated")
        print("✅ 1000 USDT transfer payload signed")
        print("✅ Transfer executed with valid signature")
        print(f"Transfer ID: {bryan_transfer.get('transferId')}")
        print(f"Blockchain TX: {bryan_transfer.get('blockchainTxId', 'Pending')}")
        print("\n🔐 System is ready for evening operations!")

    if all_passed:
        print("\n✅ User onboarding system is fully operational!")
        print("Features working:")
        print("- VIP user registration with @korenet.vip domains")
        print("- Standard user registration with @korenet.cloud domains")
        print("- Admin approval workflow for vault access")
        print("- Cryptographic key generation and certificate management")
        print("- Payload signing for vault operations")
        print("- Username collision handling with incremental counters")
        print("- Integration with existing transfer endpoints")
    else:
        print("\n❌ Some components need attention before production deployment")
        print("Check the logs above for details")

    exit(0 if all_passed else 1)
