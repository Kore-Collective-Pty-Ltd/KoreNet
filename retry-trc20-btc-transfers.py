#!/usr/bin/env python3

"""

Retry TRC20 USDT and Bitcoin Transfers

Executes the original transfers requested by Bryan using existing validator infrastructure

"""


import json
import os
import time
from datetime import datetime, timezone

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

TRANSFERS = [
    {
        "type": "USDT_TRC20",
        "amount": 1000,
        "currency": "USDT",
        "network": "tron",
        "to_address": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "1000 USDT TRC20 from production FRP validator to wallet",
    },
    {
        "type": "BITCOIN",
        "amount": 2,
        "currency": "BTC",
        "network": "bitcoin",
        "to_address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "2 BTC from production and vault KCSA",
    },
]


BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

if BASE_URL.endswith("/api") or BASE_URL.endswith("/api/"):

    BASE_URL = BASE_URL.rsplit("/api", 1)[0]

if os.getenv("ENVIRONMENT") == "development":

    BASE_URL = "https://api.korenet.cloud"


def execute_tron_validator_transfer(transfer):
    """Execute TRC20 USDT transfer using TronValidatorService"""

    print(f"🔄 Executing TRC20 USDT Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "tron",
            "currency": "usdt",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = _w12_post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ TRC20 Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ TRC20 Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ TRC20 API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ TRC20 Transfer Exception: {str(e)}")

        return None


def execute_bitcoin_validator_transfer(transfer):
    """Execute Bitcoin transfer using Bitcoin validator infrastructure"""

    print(f"🔄 Executing Bitcoin Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "bitcoin",
            "currency": "btc",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = _w12_post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ Bitcoin Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ Bitcoin Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ Bitcoin API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Bitcoin Transfer Exception: {str(e)}")

        return None


def execute_legacy_crypto_transfer(transfer):
    """Fallback to legacy crypto transfer endpoint"""

    print(f"🔄 Executing Legacy Crypto Transfer")

    print(f"   Type: {transfer['type']}")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    try:

        payload = {
            "currency": transfer["currency"].lower(),
            "amount": transfer["amount"],
            "toAddress": transfer["to_address"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",
            "network": transfer["network"],
            "useProductionMode": True,
        }

        response = _w12_post(
            f"{BASE_URL}/api/transfer/crypto-transfer-legacy",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Legacy Transfer Successful")

            print(f"   Transaction Hash: {result.get('transactionHash')}")

            print(f"   Status: {result.get('status')}")

            return result

        else:

            print(f"❌ Legacy Transfer Error: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Legacy Transfer Exception: {str(e)}")

        return None


def check_validator_health():
    """Check if validators are healthy before executing transfers"""

    print("🔍 Checking Validator Health")

    print("=" * 40)

    try:

        response = requests.get(f"{BASE_URL}/api/validator/health", timeout=10)

        if response.status_code == 200:

            health = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Total Validators: {health.get('totalValidators', 'Unknown')}")

            print(
                f"   Healthy Validators: {health.get('healthyValidators', 'Unknown')}"
            )

            print(f"   Tron Validator: {health.get('tronValidator', 'Unknown')}")

            print(f"   Bitcoin Validator: {health.get('bitcoinValidator', 'Unknown')}")

            return True

        else:

            print(f"❌ Validator Health Check Failed: HTTP {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Validator Health Check Exception: {str(e)}")

        return False


def main():
    """Main function to retry TRC20 and Bitcoin transfers"""

    print("🚀 KoreNet TRC20 and Bitcoin Transfer Retry System")

    print("=" * 60)

    print("Retrying original transfers requested by Bryan")

    print("=" * 60)

    if not check_validator_health():

        print("⚠️ Validator health check failed, proceeding with caution...")

    results = []

    for i, transfer in enumerate(TRANSFERS, 1):

        print(f"\n📋 Transfer {i}/{len(TRANSFERS)}: {transfer['description']}")

        print("=" * 50)

        result = None

        if transfer["type"] == "USDT_TRC20":

            result = execute_tron_validator_transfer(transfer)

        elif transfer["type"] == "BITCOIN":

            result = execute_bitcoin_validator_transfer(transfer)

        if not result:

            print("🔄 Trying legacy transfer endpoint...")

            result = execute_legacy_crypto_transfer(transfer)

        if result:

            results.append(
                {
                    "transfer": transfer,
                    "result": result,
                    "status": "SUCCESS",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        else:

            results.append(
                {
                    "transfer": transfer,
                    "result": None,
                    "status": "FAILED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        if i < len(TRANSFERS):

            print("⏳ Waiting 3 seconds before next transfer...")

            time.sleep(3)

    print("\n📈 Transfer Retry Summary")

    print("=" * 50)

    successful = [r for r in results if r["status"] == "SUCCESS"]

    failed = [r for r in results if r["status"] == "FAILED"]

    print(f"✅ Successful Transfers: {len(successful)}")

    print(f"❌ Failed Transfers: {len(failed)}")

    if successful:

        print(f"\n🎯 Successful Transfer Details:")

        for result in successful:

            transfer = result["transfer"]

            tx_hash = result["result"].get("transactionHash", "N/A")

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Transaction Hash: {tx_hash}")

            print(f"     Network: {transfer['network']}")

            print(f"     Status: {result['status']}")

            print()

    if failed:

        print(f"\n❌ Failed Transfer Details:")

        for result in failed:

            transfer = result["transfer"]

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Network: {transfer['network']}")

            print(f"     Status: FAILED")

            print()

    print(f"🏁 Transfer Retry Complete!")

    print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    print(f"   Total Processed: {len(results)}")

    print(
        f"   Success Rate: {len(successful)}/{len(results)} ({len(successful)/len(results)*100:.1f}%)"
    )


if __name__ == "__main__":

    main()

#!/usr/bin/env python3

"""

Retry TRC20 USDT and Bitcoin Transfers

Executes the original transfers requested by Bryan using existing validator infrastructure

"""


import json
import time
from datetime import datetime

import requests

TRANSFERS = [
    {
        "type": "USDT_TRC20",
        "amount": 1000,
        "currency": "USDT",
        "network": "tron",
        "to_address": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "1000 USDT TRC20 from production FRP validator to wallet",
    },
    {
        "type": "BITCOIN",
        "amount": 2,
        "currency": "BTC",
        "network": "bitcoin",
        "to_address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "2 BTC from production and vault KCSA",
    },
]


import os

BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

if BASE_URL.endswith("/api") or BASE_URL.endswith("/api/"):

    BASE_URL = BASE_URL.rsplit("/api", 1)[0]

if os.getenv("ENVIRONMENT") == "development":

    BASE_URL = "https://api.korenet.cloud"


def execute_tron_validator_transfer(transfer):
    """Execute TRC20 USDT transfer using TronValidatorService"""

    print(f"🔄 Executing TRC20 USDT Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "tron",
            "currency": "usdt",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = _w12_post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ TRC20 Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ TRC20 Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ TRC20 API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ TRC20 Transfer Exception: {str(e)}")

        return None


def execute_bitcoin_validator_transfer(transfer):
    """Execute Bitcoin transfer using Bitcoin validator infrastructure"""

    print(f"🔄 Executing Bitcoin Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "bitcoin",
            "currency": "btc",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = _w12_post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ Bitcoin Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ Bitcoin Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ Bitcoin API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Bitcoin Transfer Exception: {str(e)}")

        return None


def execute_legacy_crypto_transfer(transfer):
    """Fallback to legacy crypto transfer endpoint"""

    print(f"🔄 Executing Legacy Crypto Transfer")

    print(f"   Type: {transfer['type']}")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    try:

        payload = {
            "currency": transfer["currency"].lower(),
            "amount": transfer["amount"],
            "toAddress": transfer["to_address"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",
            "network": transfer["network"],
            "useProductionMode": True,
        }

        response = _w12_post(
            f"{BASE_URL}/api/transfer/crypto-transfer-legacy",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Legacy Transfer Successful")

            print(f"   Transaction Hash: {result.get('transactionHash')}")

            print(f"   Status: {result.get('status')}")

            return result

        else:

            print(f"❌ Legacy Transfer Error: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Legacy Transfer Exception: {str(e)}")

        return None


def check_validator_health():
    """Check if validators are healthy before executing transfers"""

    print("🔍 Checking Validator Health")

    print("=" * 40)

    try:

        response = requests.get(f"{BASE_URL}/api/validator/health", timeout=10)

        if response.status_code == 200:

            health = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Total Validators: {health.get('totalValidators', 'Unknown')}")

            print(
                f"   Healthy Validators: {health.get('healthyValidators', 'Unknown')}"
            )

            print(f"   Tron Validator: {health.get('tronValidator', 'Unknown')}")

            print(f"   Bitcoin Validator: {health.get('bitcoinValidator', 'Unknown')}")

            return True

        else:

            print(f"❌ Validator Health Check Failed: HTTP {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Validator Health Check Exception: {str(e)}")

        return False


def main():
    """Main function to retry TRC20 and Bitcoin transfers"""

    print("🚀 KoreNet TRC20 and Bitcoin Transfer Retry System")

    print("=" * 60)

    print("Retrying original transfers requested by Bryan")

    print("=" * 60)

    if not check_validator_health():

        print("⚠️ Validator health check failed, proceeding with caution...")

    results = []

    for i, transfer in enumerate(TRANSFERS, 1):

        print(f"\n📋 Transfer {i}/{len(TRANSFERS)}: {transfer['description']}")

        print("=" * 50)

        result = None

        if transfer["type"] == "USDT_TRC20":

            result = execute_tron_validator_transfer(transfer)

        elif transfer["type"] == "BITCOIN":

            result = execute_bitcoin_validator_transfer(transfer)

        if not result:

            print("🔄 Trying legacy transfer endpoint...")

            result = execute_legacy_crypto_transfer(transfer)

        if result:

            results.append(
                {
                    "transfer": transfer,
                    "result": result,
                    "status": "SUCCESS",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        else:

            results.append(
                {
                    "transfer": transfer,
                    "result": None,
                    "status": "FAILED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        if i < len(TRANSFERS):

            print("⏳ Waiting 3 seconds before next transfer...")

            time.sleep(3)

    print("\n📈 Transfer Retry Summary")

    print("=" * 50)

    successful = [r for r in results if r["status"] == "SUCCESS"]

    failed = [r for r in results if r["status"] == "FAILED"]

    print(f"✅ Successful Transfers: {len(successful)}")

    print(f"❌ Failed Transfers: {len(failed)}")

    if successful:

        print(f"\n🎯 Successful Transfer Details:")

        for result in successful:

            transfer = result["transfer"]

            tx_hash = result["result"].get("transactionHash", "N/A")

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Transaction Hash: {tx_hash}")

            print(f"     Network: {transfer['network']}")

            print(f"     Status: {result['status']}")

            print()

    if failed:

        print(f"\n❌ Failed Transfer Details:")

        for result in failed:

            transfer = result["transfer"]

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Network: {transfer['network']}")

            print(f"     Status: FAILED")

            print()

    print(f"🏁 Transfer Retry Complete!")

    print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    print(f"   Total Processed: {len(results)}")

    print(
        f"   Success Rate: {len(successful)}/{len(results)} ({len(successful)/len(results)*100:.1f}%)"
    )


if __name__ == "__main__":

    main()
