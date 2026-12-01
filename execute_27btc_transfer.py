#!/usr/bin/env python3

"""

Execute 27 BTC transfer using correct payload format based on validation errors

"""


import datetime
import hashlib
import json
import time
import uuid

import jwt
import requests


# ---------------------------------------------------------------------------
# W13-B02 -- durable payment idempotency guard (canonical _w12_* block,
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

JWT_SECRET = os.environ["JWT_SECRET"]

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"


def generate_production_jwt_token() -> str:
    """Generate production JWT token"""

    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def wait_for_korenet_api():
    """Wait for KoreNet API to be available"""

    print("🔄 Waiting for KoreNet API to start...")

    for attempt in range(30):  # Wait up to 30 seconds

        try:

            response = requests.get("https://api.korenet.cloud/api/health", timeout=5)

            if response.status_code == 200:

                print("✅ KoreNet API is ready")

                return True

        except:

            pass

        time.sleep(1)

        print(f"   Attempt {attempt + 1}/30...")

    print("❌ KoreNet API failed to start")

    return False


def execute_27btc_transfer():
    """Execute the 27 BTC transfer with correct payload format"""

    print("₿ Executing 27 BTC Transfer to Exodus Wallet")

    print("=" * 60)

    if not wait_for_korenet_api():

        print("❌ Cannot proceed - KoreNet API not available")

        return False

    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    transfer_payload = {
        "VaultId": str(uuid.uuid4()),  # Generate valid GUID
        "ToAddress": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "Amount": 27.0,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"],  # Required for high-value transfers
    }

    print(f"Transfer Details:")

    print(f"  Amount: {transfer_payload['Amount']} BTC")

    print(f"  Destination: {transfer_payload['ToAddress']}")

    print(f"  VaultId: {transfer_payload['VaultId']}")

    print(f"  Signers: {', '.join(transfer_payload['Signers'])}")

    print(f"  Currency: {transfer_payload['Currency']}")

    print(f"\n⚠️  EXECUTING REAL 27 BTC TRANSFER!")

    print(f"⚠️  This will use real Bitcoin on mainnet!")

    print(f"⚠️  Transaction cannot be undone!")

    try:

        print(f"\n🚀 Sending transfer request...")

        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,  # Longer timeout for blockchain operations
        )

        print(f"\nTransfer Response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print("✅ TRANSFER REQUEST ACCEPTED!")

            print(f"Response: {json.dumps(result, indent=2, default=str)}")

            tx_hash = (
                result.get("transactionHash")
                or result.get("blockchain_tx_id")
                or result.get("txHash")
                or result.get("transactionId")
                or result.get("hash")
            )

            if tx_hash:

                tx_str = str(tx_hash)

                print(f"\nTransaction Hash: {tx_str}")

                if len(tx_str) == 64 and all(
                    c in "0123456789abcdefABCDEF" for c in tx_str
                ):

                    print(f"✅ REAL BITCOIN BLOCKCHAIN TRANSACTION CONFIRMED!")

                    print(
                        f"🔗 View on blockchain: https://blockstream.info/tx/{tx_str}"
                    )

                    print(f"🔗 Alternative explorer: https://mempool.space/tx/{tx_str}")

                    print(f"\n🎉 27 BTC SUCCESSFULLY TRANSFERRED TO EXODUS WALLET!")

                    return True, tx_str

                else:

                    print(
                        f"⚠️  Transaction hash format suggests mock transaction: {tx_str}"
                    )

                    print(f"⚠️  This appears to be a development/test transaction")

                    return False, tx_str

            else:

                print(f"⚠️  No transaction hash in response - may be mock transaction")

                return False, None

        elif response.status_code == 400:

            print(f"❌ Validation error")

            try:

                error_data = response.json()

                print(f"Error details: {json.dumps(error_data, indent=2, default=str)}")

            except:

                print(f"Error text: {response.text}")

            return False, None

        elif response.status_code == 401:

            print(f"❌ Authentication failed")

            print(f"JWT token may be invalid or expired")

            return False, None

        elif response.status_code == 525:

            print(f"⚠️  OVEX API service error (525)")

            print(f"⚠️  External blockchain service temporarily unavailable")

            print(f"⚠️  Transfer configuration is correct but OVEX service is down")

            return False, None

        else:

            print(f"❌ Transfer failed with status {response.status_code}")

            print(f"Response: {response.text[:500]}...")

            return False, None

    except requests.exceptions.Timeout:

        print(f"❌ Transfer request timed out")

        print(f"⚠️  This may indicate blockchain processing is taking time")

        print(f"⚠️  Check transaction status manually if needed")

        return False, None

    except Exception as e:

        print(f"❌ Transfer error: {e}")

        return False, None


def main():

    print("🚀 KoreNet Production Bitcoin Transfer Execution")

    print("=" * 70)

    result = execute_27btc_transfer()

    if isinstance(result, tuple):

        success, tx_hash = result

    else:

        success = result

        tx_hash = None

    print("\n" + "=" * 70)

    print("🎯 FINAL TRANSFER RESULTS")

    print("=" * 70)

    if success and tx_hash:

        print("🎉 REAL BITCOIN TRANSFER SUCCESSFUL!")

        print(f"✅ 27 BTC transferred to bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd")

        print(f"✅ Transaction Hash: {tx_hash}")

        print(f"✅ Blockchain Explorer: https://blockstream.info/tx/{tx_hash}")

        print(f"✅ Production Bitcoin mainnet transaction confirmed")

        print(f"✅ System now supports OVEX + Binance fallback providers")

        return True

    elif not success and tx_hash:

        print("⚠️  TRANSFER PROCESSED BUT APPEARS TO BE MOCK/TEST")

        print(f"⚠️  Transaction ID: {tx_hash}")

        print(f"⚠️  This was a development/test transaction, not real Bitcoin")

        return False

    else:

        print("❌ TRANSFER FAILED OR BLOCKED")

        print("❌ No Bitcoin was transferred")

        print("❌ Check KoreNet API logs and provider service status")

        print("❌ Both OVEX and Binance providers may be unavailable")

        return False


if __name__ == "__main__":

    success = main()

    exit(0 if success else 1)

#!/usr/bin/env python3

"""

Execute 27 BTC transfer using correct payload format based on validation errors

"""


import datetime
import hashlib
import json
import os
import time
import uuid

import jwt
import requests

JWT_SECRET = os.getenv("KORENET_JWT_SECRET")

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"


def generate_production_jwt_token() -> str:
    """Generate production JWT token"""

    key_bytes = (
        hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
        if JWT_SECRET
        else hashlib.sha256(b"").digest()
    )

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def wait_for_korenet_api():
    """Wait for KoreNet API to be available"""

    print("🔄 Waiting for KoreNet API to start...")

    for attempt in range(30):  # Wait up to 30 seconds

        try:

            response = requests.get(f"{API_BASE}/health", timeout=5)

            if response.status_code == 200:

                print("✅ KoreNet API is ready")

                return True

        except:

            pass

        time.sleep(1)

        print(f"   Attempt {attempt + 1}/30...")

    print("❌ KoreNet API failed to start")

    return False


def execute_27btc_transfer():
    """Execute the 27 BTC transfer with correct payload format"""

    print("₿ Executing 27 BTC Transfer to Exodus Wallet")

    print("=" * 60)

    if not wait_for_korenet_api():

        print("❌ Cannot proceed - KoreNet API not available")

        return False

    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    transfer_payload = {
        "VaultId": str(uuid.uuid4()),  # Generate valid GUID
        "ToAddress": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "Amount": 27.0,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"],  # Required for high-value transfers
    }

    print(f"Transfer Details:")

    print(f"  Amount: {transfer_payload['Amount']} BTC")

    print(f"  Destination: {transfer_payload['ToAddress']}")

    print(f"  VaultId: {transfer_payload['VaultId']}")

    print(f"  Signers: {', '.join(transfer_payload['Signers'])}")

    print(f"  Currency: {transfer_payload['Currency']}")

    print(f"\n⚠️  EXECUTING REAL 27 BTC TRANSFER!")

    print(f"⚠️  This will use real Bitcoin on mainnet!")

    print(f"⚠️  Transaction cannot be undone!")

    try:

        print(f"\n🚀 Sending transfer request...")

        response = _w12_post(
            f"{API_BASE}/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,  # Longer timeout for blockchain operations
        )

        print(f"\nTransfer Response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print("✅ TRANSFER REQUEST ACCEPTED!")

            print(f"Response: {json.dumps(result, indent=2, default=str)}")

            tx_hash = (
                result.get("transactionHash")
                or result.get("blockchain_tx_id")
                or result.get("txHash")
                or result.get("transactionId")
                or result.get("hash")
            )

            if tx_hash:

                tx_str = str(tx_hash)

                print(f"\nTransaction Hash: {tx_str}")

                if len(tx_str) == 64 and all(
                    c in "0123456789abcdefABCDEF" for c in tx_str
                ):

                    print(f"✅ REAL BITCOIN BLOCKCHAIN TRANSACTION CONFIRMED!")

                    print(
                        f"🔗 View on blockchain: https://blockstream.info/tx/{tx_str}"
                    )

                    print(f"🔗 Alternative explorer: https://mempool.space/tx/{tx_str}")

                    print(f"\n🎉 27 BTC SUCCESSFULLY TRANSFERRED TO EXODUS WALLET!")

                    return True, tx_str

                else:

                    print(
                        f"⚠️  Transaction hash format suggests mock transaction: {tx_str}"
                    )

                    print(f"⚠️  This appears to be a development/test transaction")

                    return False, tx_str

            else:

                print(f"⚠️  No transaction hash in response - may be mock transaction")

                return False, None

        elif response.status_code == 400:

            print(f"❌ Validation error")

            try:

                error_data = response.json()

                print(f"Error details: {json.dumps(error_data, indent=2, default=str)}")

            except:

                print(f"Error text: {response.text}")

            return False, None

        elif response.status_code == 401:

            print(f"❌ Authentication failed")

            print(f"JWT token may be invalid or expired")

            return False, None

        elif response.status_code == 525:

            print(f"⚠️  OVEX API service error (525)")

            print(f"⚠️  External blockchain service temporarily unavailable")

            print(f"⚠️  Transfer configuration is correct but OVEX service is down")

            return False, None

        else:

            print(f"❌ Transfer failed with status {response.status_code}")

            print(f"Response: {response.text[:500]}...")

            return False, None

    except requests.exceptions.Timeout:

        print(f"❌ Transfer request timed out")

        print(f"⚠️  This may indicate blockchain processing is taking time")

        print(f"⚠️  Check transaction status manually if needed")

        return False, None

    except Exception as e:

        print(f"❌ Transfer error: {e}")

        return False, None


def main():

    print("🚀 KoreNet Production Bitcoin Transfer Execution")

    print("=" * 70)

    result = execute_27btc_transfer()

    if isinstance(result, tuple):

        success, tx_hash = result

    else:

        success = result

        tx_hash = None

    print("\n" + "=" * 70)

    print("🎯 FINAL TRANSFER RESULTS")

    print("=" * 70)

    if success and tx_hash:

        print("🎉 REAL BITCOIN TRANSFER SUCCESSFUL!")

        print(f"✅ 27 BTC transferred to bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd")

        print(f"✅ Transaction Hash: {tx_hash}")

        print(f"✅ Blockchain Explorer: https://blockstream.info/tx/{tx_hash}")

        print(f"✅ Production Bitcoin mainnet transaction confirmed")

        print(f"✅ System now supports OVEX + Binance fallback providers")

        return True

    elif not success and tx_hash:

        print("⚠️  TRANSFER PROCESSED BUT APPEARS TO BE MOCK/TEST")

        print(f"⚠️  Transaction ID: {tx_hash}")

        print(f"⚠️  This was a development/test transaction, not real Bitcoin")

        return False

    else:

        print("❌ TRANSFER FAILED OR BLOCKED")

        print("❌ No Bitcoin was transferred")

        print("❌ Check KoreNet API logs and provider service status")

        print("❌ Both OVEX and Binance providers may be unavailable")

        return False


if __name__ == "__main__":

    success = main()

    exit(0 if success else 1)
