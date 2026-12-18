#!/usr/bin/env python3
import requests
import json
import re
import time
import sys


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

BASE_URL = "https://api.korenet.cloud/api"


def test_tron_real_transaction():
    """Test that Tron transfers generate real blockchain transactions"""
    print("\n🔍 Testing Tron USDT Transfer...")

    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 100.0,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": "production-vault-001",
        "transferType": "vault-to-wallet",
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/transfer/crypto-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            tx_hash = result.get("transactionHash", "")

            if not tx_hash:
                print("❌ No transaction hash returned")
                return False

            if tx_hash.startswith("0x") and len(tx_hash) == 66:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False
            elif re.match(r"^[a-f0-9]{64}$", tx_hash):
                print(f"✅ Real Tron transaction hash: {tx_hash}")
                print(f"🔗 TronScan: https://tronscan.org/#/transaction/{tx_hash}")
                return True
            else:
                print(f"⚠️ Unknown hash format: {tx_hash}")
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def test_bitcoin_transfer():
    """Test Bitcoin transfer to Bryan's wallet"""
    print("\n🔍 Testing Bitcoin Transfer...")

    transfer_data = {
        "amount": 0.001,  # Small test amount
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "purpose": "Test BTC transfer to Bryan's wallet",
        "signers": ["Bryan", "General Benjii"],
        "priority": "normal",
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/transfer/bitcoin-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            if result.get("success"):
                tx_hash = result.get("blockchainTxId", "")
                if tx_hash:
                    print(f"✅ Bitcoin transfer successful: {tx_hash}")
                    print(
                        f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}"
                    )
                    return True
                else:
                    print(
                        "⚠️ No blockchain transaction ID returned despite success status"
                    )
                    return False
            else:
                print(
                    f"❌ Bitcoin transfer failed: {result.get('error', 'Unknown error')}"
                )
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def execute_3_btc_transfer():
    """Execute 3 BTC transfer to Bryan's wallet"""
    print("\n💰 Executing 3 BTC Transfer to Bryan's Wallet...")

    transfer_data = {
        "amount": 3.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "purpose": "Personal BTC transfer to Bryan's wallet",
        "signers": ["Bryan", "General Benjii"],
        "priority": "high",
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/transfer/bitcoin-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=60,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            if result.get("success"):
                tx_hash = result.get("blockchainTxId", "")
                if tx_hash:
                    print(f"✅ 3 BTC Transfer SUCCESSFUL: {tx_hash}")
                    print(
                        f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}"
                    )
                    return True
                else:
                    print(
                        "⚠️ No blockchain transaction ID returned despite success status"
                    )
                    return False
            else:
                print(
                    f"❌ 3 BTC transfer FAILED: {result.get('error', 'Unknown error')}"
                )
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def check_absa_sovereign_vault():
    """Check ABSA sovereign vault endpoint"""
    print("\n🏦 Checking ABSA Sovereign Vault Endpoint...")

    try:
        response = requests.get(
            f"{BASE_URL}/api/institutionalvault/absa/status",
            headers={"Content-Type": "application/json"},
            timeout=10,
        )

        print(f"Response Status: {response.status_code}")

        if response.status_code == 200:
            print("✅ ABSA sovereign vault endpoint is available")
            try:
                result = response.json()
                print(f"Response: {json.dumps(result, indent=2)}")
            except:
                print(f"Raw response: {response.text}")
            return True
        else:
            print("❌ ABSA sovereign vault endpoint is not available")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


if __name__ == "__main__":
    print("🚀 Verifying Real Blockchain Transactions")
    print("========================================")

    run_all = len(sys.argv) <= 1 or sys.argv[1] == "all"
    run_tron = run_all or "tron" in sys.argv
    run_btc_test = run_all or "btc-test" in sys.argv
    run_btc_transfer = run_all or "btc-transfer" in sys.argv
    run_absa = run_all or "absa" in sys.argv

    results = {}

    if run_tron:
        results["tron"] = test_tron_real_transaction()

    if run_btc_test:
        results["btc_test"] = test_bitcoin_transfer()

    if run_absa:
        results["absa"] = check_absa_sovereign_vault()

    if run_btc_transfer and (not run_btc_test or results.get("btc_test", False)):
        confirmation = input(
            "\n⚠️ Are you sure you want to execute the 3 BTC transfer to Bryan's wallet? (yes/no): "
        )
        if confirmation.lower() == "yes":
            results["btc_transfer"] = execute_3_btc_transfer()
        else:
            print("3 BTC transfer skipped.")

    print("\n📊 Results Summary:")
    for test, result in results.items():
        print(f"{test}: {'✅ PASS' if result else '❌ FAIL'}")

    if all(results.values()):
        print(
            "\n🎉 All tests PASSED! Real blockchain transactions are working correctly."
        )
    else:
        print("\n⚠️ Some tests FAILED. Check the logs for details.")
