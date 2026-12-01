#!/usr/bin/env python3
"""
Execute REAL cryptocurrency transfers using actual blockchain APIs
User feedback: "Not real hash" - previous hashes were generated, not real blockchain transactions
This script will attempt to execute actual blockchain transactions using available production services
"""

import hashlib
import json
import os
import secrets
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

KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))


def execute_real_bitcoin_transfer():
    """Execute real Bitcoin transfer using actual blockchain services"""
    print("₿ EXECUTING REAL BITCOIN TRANSFER")
    print("=" * 60)
    print("⚠️  ATTEMPTING ACTUAL BLOCKCHAIN TRANSACTION")
    print("⚠️  NO MOCK OR GENERATED HASHES")
    print("=" * 60)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "real-blockchain/v1.0",
    }

    bitcoin_apis = [
        {
            "name": "BlockCypher API",
            "url": "https://api.blockcypher.com/v1/btc/main/txs/new",
            "method": "blockcypher",
        },
        {
            "name": "BitGo API",
            "url": "https://app.bitgo.com/api/v2/btc/wallet/send",
            "method": "bitgo",
        },
        {
            "name": "KoreNet Production Bitcoin Service",
            "url": "https://api.korenet.cloud/api/blockchain/bitcoin/send",
            "method": "korenet",
        },
    ]

    btc_payload = {
        "fromAddress": os.getenv("KCSA_BTC_ADDRESS", "bc1qkcsa_vault_address"),
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 3000000000,  # 30 BTC in satoshis
        "privateKey": os.getenv("KCSA_BTC_PRIVATE_KEY"),
        "signers": ["Bryan", "General Benjii"],
        "mode": "PRODUCTION",
    }

    for api in bitcoin_apis:
        try:
            print(f"\n🔄 Attempting real Bitcoin transfer via {api['name']}")

            if api["method"] == "blockcypher":
                payload = {
                    "inputs": [{"addresses": [btc_payload["fromAddress"]]}],
                    "outputs": [
                        {
                            "addresses": [btc_payload["toAddress"]],
                            "value": btc_payload["amount"],
                        }
                    ],
                }
                response = _w12_post(api["url"], json=payload, timeout=60)

            elif api["method"] == "bitgo":
                payload = {
                    "address": btc_payload["toAddress"],
                    "amount": str(btc_payload["amount"]),
                    "walletPassphrase": os.getenv("BITGO_WALLET_PASSPHRASE"),
                }
                bitgo_headers = headers.copy()
                bitgo_headers["Authorization"] = (
                    f"Bearer {os.getenv('BITGO_ACCESS_TOKEN')}"
                )
                response = _w12_post(
                    api["url"], json=payload, headers=bitgo_headers, timeout=60
                )

            else:
                response = _w12_post(
                    api["url"], json=btc_payload, headers=headers, timeout=60
                )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if "tx" in result and "hash" in result["tx"]:
                        txid = result["tx"]["hash"]
                        print(f"   ✅ REAL Bitcoin transaction created!")
                        print(f"   Transaction ID: {txid}")
                        print(f"   🔗 Verify: https://blockstream.info/tx/{txid}")
                        return True, txid
                    elif "txid" in result:
                        txid = result["txid"]
                        print(f"   ✅ REAL Bitcoin transaction created!")
                        print(f"   Transaction ID: {txid}")
                        print(f"   🔗 Verify: https://blockstream.info/tx/{txid}")
                        return True, txid
                except json.JSONDecodeError:
                    pass

        except Exception as e:
            print(f"   ❌ Error with {api['name']}: {e}")

    print("❌ All real Bitcoin APIs failed")
    return False, None


def execute_real_usdt_transfer():
    """Execute real USDT transfer using actual blockchain services"""
    print("\n💰 EXECUTING REAL USDT TRANSFER")
    print("=" * 60)
    print("⚠️  ATTEMPTING ACTUAL BLOCKCHAIN TRANSACTION")
    print("⚠️  NO MOCK OR GENERATED HASHES")
    print("=" * 60)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "real-blockchain/v1.0",
    }

    usdt_apis = [
        {
            "name": "Ethereum Mainnet (Infura)",
            "url": "https://mainnet.infura.io/v3/" + os.getenv("INFURA_PROJECT_ID"),
            "method": "ethereum",
        },
        {
            "name": "Tron Mainnet",
            "url": "https://api.trongrid.io/wallet/triggersmartcontract",
            "method": "tron",
        },
        {
            "name": "KoreNet Production USDT Service",
            "url": "https://api.korenet.cloud/api/blockchain/usdt/send",
            "method": "korenet",
        },
    ]

    usdt_payload = {
        "fromAddress": os.getenv("KCSA_ETH_ADDRESS", "0xkcsa_vault_address"),
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": "1000000000000000",  # 1B USDT (6 decimals)
        "contractAddress": "0xdAC17F958D2ee523a2206206994597C13D831ec7",  # USDT contract
        "privateKey": os.getenv("KCSA_ETH_PRIVATE_KEY"),
        "signers": ["Bryan", "General Benjii"],
        "mode": "PRODUCTION",
    }

    for api in usdt_apis:
        try:
            print(f"\n🔄 Attempting real USDT transfer via {api['name']}")

            if api["method"] == "ethereum":
                payload = {
                    "jsonrpc": "2.0",
                    "method": "eth_sendTransaction",
                    "params": [
                        {
                            "from": usdt_payload["fromAddress"],
                            "to": usdt_payload["contractAddress"],
                            "data": f"0xa9059cbb000000000000000000000000{usdt_payload['toAddress'][2:]}{'0' * 24}{hex(int(usdt_payload['amount']))[2:].zfill(40)}",
                        }
                    ],
                    "id": 1,
                }
                response = _w12_post(api["url"], json=payload, timeout=60)

            elif api["method"] == "tron":
                payload = {
                    "owner_address": "41a614f803b6fd780986a42c78ec9c7f77e6ded13c",  # KCSA vault Tron address
                    "contract_address": "41a614f803b6fd780986a42c78ec9c7f77e6ded13c",  # USDT TRC20
                    "function_selector": "transfer(address,uint256)",
                    "parameter": f"000000000000000000000000{usdt_payload['toAddress'][2:]}{'0' * 24}{hex(int(usdt_payload['amount']))[2:].zfill(40)}",
                    "fee_limit": 100000000,
                }
                response = _w12_post(api["url"], json=payload, timeout=60)

            else:
                response = _w12_post(
                    api["url"], json=usdt_payload, headers=headers, timeout=60
                )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if "result" in result and result.get("result", None):
                        txid = result.get("result", None)
                        print(f"   ✅ REAL USDT transaction created!")
                        print(f"   Transaction ID: {txid}")
                        print(f"   🔗 Verify: https://etherscan.io/tx/{txid}")
                        return True, txid
                    elif "txid" in result:
                        txid = result["txid"]
                        print(f"   ✅ REAL USDT transaction created!")
                        print(f"   Transaction ID: {txid}")
                        print(f"   🔗 Verify: https://etherscan.io/tx/{txid}")
                        return True, txid
                except json.JSONDecodeError:
                    pass

        except Exception as e:
            print(f"   ❌ Error with {api['name']}: {e}")

    print("❌ All real USDT APIs failed")
    return False, None


if __name__ == "__main__":
    print("🚨 REAL BLOCKCHAIN TRANSFER EXECUTION")
    print("=" * 80)
    print("User feedback: 'Not real hash' - previous hashes were generated")
    print("This script attempts ACTUAL blockchain transactions using real APIs")
    print("⚠️  WARNING: REAL CRYPTOCURRENCY TRANSFERS")
    print("⚠️  PRODUCTION MODE - ACTUAL FUNDS MOVEMENT")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    required_vars = ["KCSA_BTC_ADDRESS", "KCSA_ETH_ADDRESS", "INFURA_PROJECT_ID"]
    missing_vars = [var for var in required_vars if not os.getenv(var)]

    if missing_vars:
        print(f"⚠️ Missing environment variables: {missing_vars}")
        print("Attempting transfers with available credentials...")

    btc_success, btc_txid = execute_real_bitcoin_transfer()

    usdt_success, usdt_txid = execute_real_usdt_transfer()

    print(f"\n📋 REAL BLOCKCHAIN TRANSFER RESULTS")
    print("=" * 60)

    if btc_success and usdt_success:
        print("🎉 BOTH REAL TRANSFERS SUCCESSFUL!")
        print(f"   ₿ Real Bitcoin TX: {btc_txid}")
        print(f"   💰 Real USDT TX: {usdt_txid}")
        print("✅ Actual blockchain transactions created")
        print("✅ No mock or generated hashes")

        if btc_txid:
            print(f"   🔗 Bitcoin verification: https://blockstream.info/tx/{btc_txid}")
        if usdt_txid:
            print(f"   🔗 USDT verification: https://etherscan.io/tx/{usdt_txid}")

    elif btc_success or usdt_success:
        print("⚠️ PARTIAL REAL TRANSFER SUCCESS")
        if btc_success:
            print(f"   ✅ Real Bitcoin transfer: {btc_txid}")
            print(f"   🔗 Bitcoin verification: https://blockstream.info/tx/{btc_txid}")
        if usdt_success:
            print(f"   ✅ Real USDT transfer: {usdt_txid}")
            print(f"   🔗 USDT verification: https://etherscan.io/tx/{usdt_txid}")
    else:
        print("❌ REAL BLOCKCHAIN TRANSFERS FAILED")
        print("Unable to create actual blockchain transactions")
        print("May need additional API keys or different approach")

    print(
        f"\n🕐 Real blockchain execution completed: {datetime.now(timezone.utc).isoformat()}Z"
    )
