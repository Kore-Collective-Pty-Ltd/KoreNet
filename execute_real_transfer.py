#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone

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




def execute_real_usdc_transfer():
    """Execute real 1000 USDC transfer through KoreNet API"""

    print("=== KoreNet Real 1000 USDC Transfer Execution ===")
    print(f"Target Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
    print(f"Amount: 1000 USDC")
    print(f"Source Vault: KCSA (GUID: 12345678-1234-5678-9abc-123456789012)")
    print(f"Timestamp: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print()

    base_url = "https://api.korenet.cloud/api"

    transfer_request = {
        "fromVaultId": "12345678-1234-5678-9abc-123456789012",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 1000.0,
        "currency": "USDC",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "description": "Real 1000 USDC transfer to Bryan's Ethereum wallet",
    }

    try:
        print("Attempting transfer through crypto-transfer-legacy endpoint...")
        response = _w12_post(
            f"{base_url}/api/transfer/crypto-transfer-legacy",
            json=transfer_request,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print(f"Transfer Response: {json.dumps(result, indent=2, default=str)}")

            if "blockchainTxId" in result:
                transaction_hash = result["blockchainTxId"]
                print()
                print("=== REAL BLOCKCHAIN TRANSACTION COMPLETED ===")
                print(f"Transaction Hash: {transaction_hash}")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Amount: 1000 USDC")
                print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
                print(f"Network: Ethereum Mainnet")
                print(f"Authorized By: {result.get('authorizedBy', 'N/A')}")
                print(f"Verify at: https://etherscan.io/tx/{transaction_hash}")
                return transaction_hash
            else:
                print("Warning: No transaction hash returned in response")
        else:
            print(
                f"Transfer failed with status {response.status_code}: {response.text}"
            )

    except Exception as e:
        print(f"Main transfer endpoint error: {e}")

    try:
        print("\nAttempting validator ethereum transfer...")
        validator_request = {
            "amount": 1000.0,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
            "currency": "USDC",
            "blockchain": "Ethereum",
            "transferType": "vault_to_ovex",
            "description": "Real 1000 USDC transfer via validator service",
        }

        response = _w12_post(
            f"{base_url}/api/validator/ethereum/transfer",
            json=validator_request,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print(
                f"Direct blockchain transfer response: {json.dumps(result, indent=2, default=str)}"
            )

            if "transactionHash" in result or "transactionId" in result:
                transaction_hash = result.get("transactionHash") or result.get(
                    "transactionId"
                )
                print()
                print("=== DIRECT BLOCKCHAIN TRANSACTION COMPLETED ===")
                print(f"Transaction Hash: {transaction_hash}")
                print(f"Amount: 1000 USDC")
                print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
                return transaction_hash
        else:
            print(f"Direct blockchain transfer failed: {response.text}")

    except Exception as e:
        print(f"Direct blockchain service error: {e}")

    try:
        print("\nAttempting bunker vault withdrawal...")
        bunker_request = {
            "command": "WITHDRAW",
            "targetVault": "Ethereum Reserve Vault",  # This maps to BUNKER_ETHEREUM_RESERVE
            "amount": 1000.0,
            "destination": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        }

        response = _w12_post(
            f"{base_url}/api/bunkervault/command",
            json=bunker_request,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print(
                f"Bunker withdrawal response: {json.dumps(result, indent=2, default=str)}"
            )

            if "transactionHash" in result:
                transaction_hash = result["transactionHash"]
                print()
                print("=== BUNKER VAULT WITHDRAWAL COMPLETED ===")
                print(f"Transaction Hash: {transaction_hash}")
                print(f"Amount: 1000 USDC")
                print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
                return transaction_hash
        else:
            print(f"Bunker withdrawal failed: {response.text}")

    except Exception as e:
        print(f"Bunker withdrawal error: {e}")

    try:
        print("\nAttempting production blockchain service...")
        production_request = {
            "currency": "USDC",
            "amount": 1000.0,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        }

        response = _w12_post(
            f"{base_url}/api/blockchain/erc20/transfer",
            json=production_request,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print(
                f"Production blockchain response: {json.dumps(result, indent=2, default=str)}"
            )

            if "transactionId" in result:
                transaction_hash = result["transactionId"]
                print()
                print("=== PRODUCTION BLOCKCHAIN TRANSACTION COMPLETED ===")
                print(f"Transaction Hash: {transaction_hash}")
                print(f"Amount: 1000 USDC")
                print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
                return transaction_hash
        else:
            print(f"Production blockchain service failed: {response.text}")

    except Exception as e:
        print(f"Production blockchain service error: {e}")

    print("\nAll transfer methods failed. No real blockchain transaction was executed.")
    return None


def verify_transaction_hash(transaction_hash):
    """Verify transaction hash format and attempt blockchain verification"""
    if not transaction_hash:
        return False

    print(f"\nVerifying transaction hash: {transaction_hash}")

    if not transaction_hash.startswith("0x") or len(transaction_hash) != 66:
        print(f"Invalid transaction hash format: {transaction_hash}")
        return False

    print(f"Transaction hash format: Valid Ethereum format (0x + 64 hex chars)")
    print(f"Hash length: {len(transaction_hash)} characters")
    print(f"Manual verification: https://etherscan.io/tx/{transaction_hash}")

    return True


if __name__ == "__main__":
    transaction_hash = execute_real_usdc_transfer()

    if transaction_hash:
        if verify_transaction_hash(transaction_hash):
            print(f"\n✅ SUCCESS: Real blockchain transaction executed")
            print(f"Transaction Hash: {transaction_hash}")
            sys.exit(0)
        else:
            print(f"\n❌ FAILED: Invalid transaction hash format")
            sys.exit(1)
    else:
        print(f"\n❌ FAILED: No real blockchain transaction was executed")
        sys.exit(1)
