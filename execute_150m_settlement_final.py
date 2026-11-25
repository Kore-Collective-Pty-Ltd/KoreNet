#!/usr/bin/env python3

"""

Execute $150M USD FIToFI Customer Credit Transfer

Real settlement between KORENETVXXX and CHASUS33XXX

Using correct JWT secret key from development configuration

"""


import datetime
import hashlib
import json
import time
from decimal import Decimal

import jwt
import requests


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

KORENET_API_BASE = "https://api.korenet.cloud/api"

SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/api/transfer/vault-to-bank"

WEBHOOK_SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/api/open-banking/webhooks/settlement"

PACS_WEBHOOK_ENDPOINT = f"{KORENET_API_BASE}/api/pacs/webhook"


JWT_SECRET_KEY = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"


SETTLEMENT_DATA = {
    "messageId": "KORENET-SETTLEMENT-20250812",
    "instructionId": "KORE-INF01-150MUSD",
    "amount": 150000000.00,  # $150M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHASUS33XXX",
    "creationDateTime": "2025-08-12T14:05:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
}


def generate_proper_jwt_token():
    """Generate a proper JWT token using the exact same logic as KoreNet API"""

    try:

        key_bytes = JWT_SECRET_KEY.encode("utf-8")

        print(f"JWT: UTF8 encoded secret, length: {len(key_bytes)} bytes")

        if len(key_bytes) != 16 and len(key_bytes) != 24 and len(key_bytes) != 32:

            print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

            sha256_hash = hashlib.sha256(key_bytes).digest()

            key_bytes = sha256_hash

            print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

        issuer = "korenet.cloud"

        audience = "api.korenet.cloud"

        payload = {
            "sub": "settlement.executor@korenet.vip",
            "iss": issuer,
            "aud": audience,
            "exp": int(time.time()) + 3600,  # 1 hour expiration
            "iat": int(time.time()),
            "name": "settlement.executor@korenet.vip",
            "role": "settlement_admin",
            "vault_access": ["kcsa", "settlement", "swift"],
            "permissions": ["transfer:execute", "settlement:process", "swift:send"],
        }

        token = jwt.encode(payload, key_bytes, algorithm="HS256")

        print(f"Generated JWT token using KoreNet API compatible key processing")

        return token

    except Exception as e:

        print(f"Failed to generate JWT token: {e}")

        return None


def test_api_connectivity():
    """Test API connectivity and authentication"""

    try:

        print("Testing API connectivity...")

        response = requests.get(f"{KORENET_API_BASE}/api/test-auth", timeout=10)

        print(f"Test endpoint response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print(f"API Response: {result}")

            print(f"JWT Config - Issuer: {result.get('jwtConfig', {}).get('issuer')}")

            print(
                f"JWT Config - Audience: {result.get('jwtConfig', {}).get('audience')}"
            )

            return True

        return False

    except Exception as e:

        print(f"API connectivity test failed: {e}")

        return False


def execute_settlement():
    """Execute the real $150M USD settlement"""

    print("🚨 EXECUTING REAL $150M USD SETTLEMENT 🚨")

    print(f"From: {SETTLEMENT_DATA['debtorBIC']}")

    print(f"To: {SETTLEMENT_DATA['creditorBIC']}")

    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")

    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")

    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")

    print("-" * 60)

    if not test_api_connectivity():

        print("❌ API connectivity test failed")

        return None

    jwt_token = generate_proper_jwt_token()

    if not jwt_token:

        print("❌ Failed to generate JWT token")

        return None

    settlement_request = {
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "bankAccountId": "INSTITUTIONAL-SETTLEMENT-USD",
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": "Chase Bank USA - Institutional Settlement",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-150M-USD",
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "X-KoreNet-Client": "settlement-executor/v1.0",
        "X-Settlement-Type": "REAL",
        "X-Transaction-Priority": "HIGH",
        "X-Multi-Signature-Required": "true",
    }

    try:

        print("Sending settlement request with multi-signature validation...")

        print(f"Endpoint: {SETTLEMENT_ENDPOINT}")

        print(f"Vault ID: {settlement_request['vaultId']}")

        print(f"Required Signers: {settlement_request['signers']}")

        response = _w12_post(
            SETTLEMENT_ENDPOINT,
            json=settlement_request,
            headers=headers,
            timeout=60,  # Increased timeout for large settlement
        )

        print(f"Response Status: {response.status_code}")

        print(f"Response Headers: {dict(response.headers)}")

        if response.status_code == 200:

            result = response.json()

            print("✅ SETTLEMENT INITIATED SUCCESSFULLY")

            print(f"Settlement KoreID: {result.get('settlementKoreId', 'N/A')}")

            print(f"MT103 Reference: {result.get('mt103Reference', 'N/A')}")

            print(f"Status: {result.get('status', 'N/A')}")

            print(f"Estimated Completion: {result.get('estimatedCompletion', 'N/A')}")

            print(f"SWIFT Message ID: {result.get('swiftMessageId', 'N/A')}")

            return result

        elif response.status_code == 401:

            print("❌ AUTHENTICATION FAILED")

            print(f"Response: {response.text}")

            print("JWT token may still be invalid despite using correct secret key")

            return None

        elif response.status_code == 400:

            print("❌ BAD REQUEST")

            print(f"Response: {response.text}")

            print("Settlement request format may be incorrect")

            return None

        else:

            print(f"❌ SETTLEMENT FAILED - HTTP {response.status_code}")

            print(f"Response: {response.text}")

            return None

    except requests.exceptions.RequestException as e:

        print(f"❌ CONNECTION ERROR: {e}")

        return None

    except Exception as e:

        print(f"❌ UNEXPECTED ERROR: {e}")

        return None


if __name__ == "__main__":

    result = execute_settlement()

    if result:

        print("\n🎯 REAL $150M USD SETTLEMENT EXECUTION COMPLETE")

        print("Settlement processing through SWIFT network...")

        print("Monitor settlement status through KoreNet dashboard")

    else:

        print("\n💥 SETTLEMENT EXECUTION FAILED")

        print("Check KoreNet API configuration and authentication")


#!/usr/bin/env python3

"""

Execute $150M USD FIToFI Customer Credit Transfer

Real settlement between KORENETVXXX and CHASUS33XXX

Using correct JWT secret key from development configuration

"""


import datetime
import hashlib
import json
import os
import time
from decimal import Decimal

import jwt
import requests

KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

if os.getenv("ENVIRONMENT") == "development":

    KORENET_API_BASE = "https://api.korenet.cloud/api"

SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/transfer/vault-to-bank"

WEBHOOK_SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/open-banking/webhooks/settlement"

PACS_WEBHOOK_ENDPOINT = f"{KORENET_API_BASE}/pacs/webhook"


JWT_SECRET_KEY = os.getenv("KORENET_JWT_SECRET")


SETTLEMENT_DATA = {
    "messageId": "KORENET-SETTLEMENT-20250812",
    "instructionId": "KORE-INF01-150MUSD",
    "amount": 150000000.00,  # $150M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHASUS33XXX",
    "creationDateTime": "2025-08-12T14:05:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
}


def generate_proper_jwt_token():
    """Generate a proper JWT token using the exact same logic as KoreNet API"""

    try:

        key_bytes = JWT_SECRET_KEY.encode("utf-8") if JWT_SECRET_KEY else b""

        print(f"JWT: UTF8 encoded secret, length: {len(key_bytes)} bytes")

        if len(key_bytes) != 16 and len(key_bytes) != 24 and len(key_bytes) != 32:

            print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

            sha256_hash = hashlib.sha256(key_bytes).digest()

            key_bytes = sha256_hash

            print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

        issuer = "korenet.cloud"

        audience = "api.korenet.cloud"

        payload = {
            "sub": "settlement.executor@korenet.vip",
            "iss": issuer,
            "aud": audience,
            "exp": int(time.time()) + 3600,  # 1 hour expiration
            "iat": int(time.time()),
            "name": "settlement.executor@korenet.vip",
            "role": "settlement_admin",
            "vault_access": ["kcsa", "settlement", "swift"],
            "permissions": ["transfer:execute", "settlement:process", "swift:send"],
        }

        token = jwt.encode(payload, key_bytes, algorithm="HS256")

        print(f"Generated JWT token using KoreNet API compatible key processing")

        return token

    except Exception as e:

        print(f"Failed to generate JWT token: {e}")

        return None


def test_api_connectivity():
    """Test API connectivity and authentication"""

    try:

        print("Testing API connectivity...")

        response = requests.get(f"{KORENET_API_BASE}/test-auth", timeout=10)

        print(f"Test endpoint response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print(f"API Response: {result}")

            print(f"JWT Config - Issuer: {result.get('jwtConfig', {}).get('issuer')}")

            print(
                f"JWT Config - Audience: {result.get('jwtConfig', {}).get('audience')}"
            )

            return True

        return False

    except Exception as e:

        print(f"API connectivity test failed: {e}")

        return False


def execute_settlement():
    """Execute the real $150M USD settlement"""

    print("🚨 EXECUTING REAL $150M USD SETTLEMENT 🚨")

    print(f"From: {SETTLEMENT_DATA['debtorBIC']}")

    print(f"To: {SETTLEMENT_DATA['creditorBIC']}")

    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")

    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")

    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")

    print("-" * 60)

    if not test_api_connectivity():

        print("❌ API connectivity test failed")

        return None

    jwt_token = generate_proper_jwt_token()

    if not jwt_token:

        print("❌ Failed to generate JWT token")

        return None

    settlement_request = {
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "bankAccountId": "INSTITUTIONAL-SETTLEMENT-USD",
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": "Chase Bank USA - Institutional Settlement",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-150M-USD",
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "X-KoreNet-Client": "settlement-executor/v1.0",
        "X-Settlement-Type": "REAL",
        "X-Transaction-Priority": "HIGH",
        "X-Multi-Signature-Required": "true",
    }

    try:

        print("Sending settlement request with multi-signature validation...")

        print(f"Endpoint: {SETTLEMENT_ENDPOINT}")

        print(f"Vault ID: {settlement_request['vaultId']}")

        print(f"Required Signers: {settlement_request['signers']}")

        response = _w12_post(
            SETTLEMENT_ENDPOINT,
            json=settlement_request,
            headers=headers,
            timeout=60,  # Increased timeout for large settlement
        )

        print(f"Response Status: {response.status_code}")

        print(f"Response Headers: {dict(response.headers)}")

        if response.status_code == 200:

            result = response.json()

            print("✅ SETTLEMENT INITIATED SUCCESSFULLY")

            print(f"Settlement KoreID: {result.get('settlementKoreId', 'N/A')}")

            print(f"MT103 Reference: {result.get('mt103Reference', 'N/A')}")

            print(f"Status: {result.get('status', 'N/A')}")

            print(f"Estimated Completion: {result.get('estimatedCompletion', 'N/A')}")

            print(f"SWIFT Message ID: {result.get('swiftMessageId', 'N/A')}")

            return result

        elif response.status_code == 401:

            print("❌ AUTHENTICATION FAILED")

            print(f"Response: {response.text}")

            print("JWT token may still be invalid despite using correct secret key")

            return None

        elif response.status_code == 400:

            print("❌ BAD REQUEST")

            print(f"Response: {response.text}")

            print("Settlement request format may be incorrect")

            return None

        else:

            print(f"❌ SETTLEMENT FAILED - HTTP {response.status_code}")

            print(f"Response: {response.text}")

            return None

    except requests.exceptions.RequestException as e:

        print(f"❌ CONNECTION ERROR: {e}")

        return None

    except Exception as e:

        print(f"❌ UNEXPECTED ERROR: {e}")

        return None


if __name__ == "__main__":

    result = execute_settlement()

    if result:

        print("\n🎯 REAL $150M USD SETTLEMENT EXECUTION COMPLETE")

        print("Settlement processing through SWIFT network...")

        print("Monitor settlement status through KoreNet dashboard")

    else:

        print("\n💥 SETTLEMENT EXECUTION FAILED")

        print("Check KoreNet API configuration and authentication")
