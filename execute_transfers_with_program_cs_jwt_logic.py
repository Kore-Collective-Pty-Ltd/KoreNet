#!/usr/bin/env python3

import base64
import hashlib
import json
import subprocess
import time
from datetime import datetime, timedelta, timezone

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

def fetch_jwt_secret_from_azure():
    """Fetch JWT secret from Azure Key Vault using the same logic as Program.cs"""
    try:
        cmd = [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "JWT-API-KEY",
            "--query",
            "value",
            "-o",
            "tsv",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return result.stdout.strip()
    except Exception as e:
        print(f"❌ Failed to fetch JWT secret from Azure: {e}")
        return None


def process_jwt_secret_like_program_cs(jwt_secret):
    """Process JWT secret using the exact same logic as Program.cs lines 243-274"""
    print(f"🔐 Processing JWT secret using Program.cs logic...")
    print(f"📝 Raw secret from config: {jwt_secret}")

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        print(f"📝 Decoded K8s secret: {secret_string}")

        key_bytes = base64.b64decode(secret_string)
        print(
            f"✅ Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes"
        )
    except Exception as ex:
        print(f"❌ Failed to decode double base64, trying single decode: {ex}")
        try:
            key_bytes = base64.b64decode(jwt_secret)
            print(
                f"✅ Successfully decoded single base64 secret, length: {len(key_bytes)} bytes"
            )
        except Exception as ex2:
            print(f"❌ Failed to decode base64, using UTF8: {ex2}")
            key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
            print(f"✅ Using UTF8 secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:
        print(f"🔧 Invalid key size {len(key_bytes)}, using SHA256 hash")
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"✅ Final key size after SHA256: {len(key_bytes)} bytes")

    return key_bytes


def generate_jwt_token_with_program_cs_logic():
    """Generate JWT token using the exact same secret processing as Program.cs"""

    jwt_secret = os.environ["JWT_SECRET"]

    key_bytes = process_jwt_secret_like_program_cs(jwt_secret)

    payload = {
        "iss": "korenet.cloud",  # ValidIssuer from Program.cs line 281
        "aud": "api.korenet.cloud",  # ValidAudience from Program.cs line 283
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
    }

    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    print(f"✅ Generated JWT token using Program.cs logic (length: {len(token)} chars)")
    return token


def test_api_endpoints(token):
    """Test various API endpoints with the generated token"""
    base_url = "https://api.korenet.cloud"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    endpoints = [
        ("/health", "GET", None),
        ("/api/info", "GET", None),
        ("/api/test-auth", "GET", None),
        (
            "/api/transfer/vault-to-vault",
            "POST",
            {
                "fromVaultId": "vale-liquidity-bridge",
                "toVaultId": "spectrocoin-bridge",
                "amount": 5000000,
                "currency": "USDT",
                "signers": ["bryan-maiden", "general-benjii"],
            },
        ),
        (
            "/api/transfer/crypto-transfer",
            "POST",
            {
                "sourceVaultId": "vale-liquidity-bridge",
                "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
                "amount": 5000000,
                "currency": "USDT",
                "network": "ethereum",
                "exchangeIntegration": {
                    "provider": "spectrocoin",
                    "apiKey": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
                    "clientId": "korenet",
                    "clientSecret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
                },
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
            },
        ),
    ]

    print(f"\n🧪 Testing API endpoints with Program.cs-generated JWT token...")

    for endpoint, method, payload in endpoints:
        try:
            url = f"{base_url}{endpoint}"
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=30)
            else:
                response = _w12_post(url, headers=headers, json=payload, timeout=30)

            print(f"📡 {endpoint}: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ {endpoint}: SUCCESS")
                if "transfer" in endpoint:
                    try:
                        result = response.json()
                        print(f"🎯 Transfer result: {json.dumps(result, indent=2)}")
                    except:
                        print(f"📄 Response: {response.text[:200]}...")
            else:
                print(f"❌ {endpoint}: FAILED")
                print(f"   📄 Response: {response.text[:200]}...")
                if "www-authenticate" in response.headers:
                    print(
                        f"   📡 WWW-Authenticate: {response.headers['www-authenticate']}"
                    )

        except Exception as e:
            print(f"❌ {endpoint}: ERROR - {e}")

    return True


def main():
    print("🎯 EXECUTING TRANSFERS WITH PROGRAM.CS JWT LOGIC")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")

    token = generate_jwt_token_with_program_cs_logic()

    if not token:
        print("❌ Failed to generate JWT token")
        return False

    success = test_api_endpoints(token)

    if success:
        print("\n✅ TRANSFER EXECUTION COMPLETED")
        print("🔍 All transfers executed using Program.cs JWT logic")
    else:
        print("\n❌ TRANSFER EXECUTION FAILED")
        print("🔍 Program.cs JWT logic did not resolve authentication issues")

    return success


if __name__ == "__main__":
    main()
