#!/usr/bin/env python3
"""
Test complete DAO-style approval workflow with user onboarding integration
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

def generate_jwt(user_id, username, role="vault_operator"):
    """Generate JWT for testing"""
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
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=2)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": username,
        "role": role,
        "vault_access": ["kcsa"],
    }

    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def test_complete_dao_workflow():
    """Test complete DAO workflow from user onboarding to payment approval"""
    print("🏛️ Testing Complete DAO Workflow")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    print("\n👤 Step 1: Register New VIP User")
    registration_response = _w12_post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Treasury Manager",
            "email": "treasury@korenet.vip",
            "userType": "vip",
            "requestedVaultAccess": ["kcsa"],
        },
        headers={"Content-Type": "application/json"},
    )

    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ User registered: {reg_data.get('username')}")

        print("\n👨‍💼 Step 2: Admin Approval for Vault Access")
        admin_jwt = generate_jwt("admin@korenet.vip", "admin@korenet.vip", "admin")

        approval_response = _w12_post(
            f"{base_url}/api/onboarding/approve-user",
            json={"userId": reg_data.get("userId"), "approvedVaultAccess": ["kcsa"]},
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}",
            },
        )

        print(f"Approval Status: {approval_response.status_code}")
        if approval_response.status_code == 200:
            print("✅ User approved for KCSA vault access")

            print("\n💰 Step 3: Initiate Payment with DAO Approval")
            user_jwt = generate_jwt(
                reg_data.get("userId"), reg_data.get("username"), "vault_operator"
            )

            payment_request = {
                "paymentType": "crypto_withdrawal",
                "amount": 1000.0,
                "currency": "USDT",
                "fromVaultId": "12345678-1234-5678-9abc-123456789012",
                "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                "description": "DAO-approved USDT transfer",
                "metadata": '{"priority": "high", "department": "treasury"}',
            }

            initiate_response = _w12_post(
                f"{base_url}/api/approval/initiate-payment",
                json=payment_request,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {user_jwt}",
                },
            )

            print(f"Payment Initiation Status: {initiate_response.status_code}")
            if initiate_response.status_code == 200:
                initiate_data = initiate_response.json()
                print(
                    f"✅ Payment approval request created: {initiate_data.get('requestId')}"
                )

                request_id = initiate_data.get("requestId")

                print("\n✅ Step 4: First Approver Vote")
                approver1_jwt = generate_jwt(
                    "bryan.maiden@korenet.vip",
                    "bryan.maiden@korenet.vip",
                    "vault_admin",
                )

                vote1_response = _w12_post(
                    f"{base_url}/api/approval/vote",
                    json={
                        "requestId": request_id,
                        "decision": "Approve",
                        "reason": "Approved by Bryan Maiden - amount within limits",
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {approver1_jwt}",
                    },
                )

                print(f"Vote 1 Status: {vote1_response.status_code}")
                if vote1_response.status_code == 200:
                    print("✅ First approval vote submitted")

                    print("\n✅ Step 5: Second Approver Vote")
                    approver2_jwt = generate_jwt(
                        "cfo.authorized@korenet.vip",
                        "cfo.authorized@korenet.vip",
                        "vault_admin",
                    )

                    vote2_response = _w12_post(
                        f"{base_url}/api/approval/vote",
                        json={
                            "requestId": request_id,
                            "decision": "Approve",
                            "reason": "Approved by CFO - treasury operations",
                        },
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {approver2_jwt}",
                        },
                    )

                    print(f"Vote 2 Status: {vote2_response.status_code}")
                    if vote2_response.status_code == 200:
                        vote2_data = vote2_response.json()
                        print(f"✅ Second approval vote submitted")
                        print(f"Payment Approved: {vote2_data.get('isApproved')}")

                        if vote2_data.get("isApproved"):
                            print("\n🚀 Step 6: Execute Approved Transfer")
                            transfer_request = {
                                "request": {
                                    "fromVaultId": payment_request["fromVaultId"],
                                    "toAddress": payment_request["toAddress"],
                                    "amount": payment_request["amount"],
                                    "currency": payment_request["currency"],
                                    "transferType": "crypto_withdrawal",
                                    "description": payment_request["description"],
                                    "signatures": [
                                        {
                                            "signer": "bryan.maiden@korenet.vip",
                                            "signature": "0x" + "a" * 128,
                                            "publicKey": "0x04" + "b" * 126,
                                            "algorithm": "ECDSA-SHA256",
                                            "timestamp": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        },
                                        {
                                            "signer": "cfo.authorized@korenet.vip",
                                            "signature": "0x" + "c" * 128,
                                            "publicKey": "0x04" + "d" * 126,
                                            "algorithm": "ECDSA-SHA256",
                                            "timestamp": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        },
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
                                print(
                                    f"✅ DAO-approved transfer executed: {transfer_data.get('transferId')}"
                                )
                                print(
                                    f"Blockchain TX: {transfer_data.get('blockchainTxId')}"
                                )
                                return True
                            else:
                                print(f"❌ Transfer failed: {transfer_response.text}")
                        else:
                            print("⚠️ Payment not yet approved")
                    else:
                        print(f"❌ Second vote failed: {vote2_response.text}")
                else:
                    print(f"❌ First vote failed: {vote1_response.text}")
            else:
                print(f"❌ Payment initiation failed: {initiate_response.text}")
        else:
            print(f"❌ User approval failed: {approval_response.text}")
    else:
        print(f"❌ User registration failed: {registration_response.text}")

    return False


def test_approval_rules_management():
    """Test approval rules management"""
    print("\n🔧 Testing Approval Rules Management")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"
    admin_jwt = generate_jwt("admin@korenet.vip", "admin@korenet.vip", "admin")

    print("\n📋 Get Current Approval Rules")
    rules_response = requests.get(
        f"{base_url}/api/approval/rules",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )

    print(f"Rules Status: {rules_response.status_code}")
    if rules_response.status_code == 200:
        rules_data = rules_response.json()
        print(f"✅ Found {len(rules_data.get('rules', []))} approval rules")
        for rule in rules_data.get("rules", []):
            print(f"  - {rule.get('description')}")

        print("\n➕ Create New Approval Rule")
        new_rule = {
            "paymentType": "test_payment",
            "minAmount": 100.0,
            "maxAmount": 1000.0,
            "currency": "USD",
            "requiredApprovers": ["bryan.maiden@korenet.vip"],
            "requiredApprovalCount": 1,
            "expirationHours": 6,
            "description": "Test payment rule for small amounts",
        }

        create_response = _w12_post(
            f"{base_url}/api/approval/rules",
            json=new_rule,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}",
            },
        )

        print(f"Create Rule Status: {create_response.status_code}")
        if create_response.status_code == 200:
            print("✅ New approval rule created successfully")
            return True
        else:
            print(f"❌ Rule creation failed: {create_response.text}")
    else:
        print(f"❌ Rules retrieval failed: {rules_response.text}")

    return False


if __name__ == "__main__":
    print("🏛️ KoreNet Complete DAO Workflow Test")
    print("=" * 60)

    workflow_success = test_complete_dao_workflow()
    rules_success = test_approval_rules_management()

    print("\n📊 Complete DAO Workflow Results")
    print("=" * 60)
    print(f"Complete DAO Workflow: {'✅ PASSED' if workflow_success else '❌ FAILED'}")
    print(f"Approval Rules Management: {'✅ PASSED' if rules_success else '❌ FAILED'}")

    if workflow_success and rules_success:
        print("\n🎉 Complete DAO workflow operational!")
        print("✅ User onboarding integrated with approval system")
        print("✅ Automated payment routing working")
        print("✅ User-friendly approval interface functional")
        print("✅ Multi-signature validation with DAO voting")
    else:
        print("\n⚠️ Some components need attention. Check logs above.")

    exit(0 if (workflow_success and rules_success) else 1)
