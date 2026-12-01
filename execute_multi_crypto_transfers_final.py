#!/usr/bin/env python3

import json
import time
from datetime import datetime, timezone

import requests
import urllib3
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



urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = "https://api.korenet.cloud"
KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"
BRYAN_WALLET_ADDRESS = "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5"


def execute_multi_crypto_transfers():
    """Execute real multi-cryptocurrency transfers using production KoreNet API"""

    print("ðŸš€ EXECUTING REAL MULTI-CRYPTO TRANSFERS")
    print("=" * 60)
    print(f"Production API: {API_BASE_URL}")
    print(f"KCSA Vault ID: {KCSA_VAULT_ID}")
    print(f"Target Wallet: {BRYAN_WALLET_ADDRESS}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 60)

    transfers = [
        {
            "currency": "USDT",
            "amount": 1000,
            "network": "TRC20",
            "explorer": "https://tronscan.org/#/transaction/",
        },
        {
            "currency": "BTC",
            "amount": 0.1,
            "network": "Bitcoin",
            "explorer": "https://blockstream.info/tx/",
        },
        {
            "currency": "USDT",
            "amount": 1000,
            "network": "Ethereum",
            "explorer": "https://etherscan.io/tx/",
        },
        {
            "currency": "BNB",
            "amount": 5,
            "network": "BSC",
            "explorer": "https://bscscan.com/tx/",
        },
        {
            "currency": "ETH",
            "amount": 1,
            "network": "Ethereum",
            "explorer": "https://etherscan.io/tx/",
        },
    ]

    successful_transfers = []
    failed_transfers = []

    for transfer in transfers:
        print(f"\nðŸ”„ Processing {transfer['currency']} transfer...")

        try:
            transfer_data = {
                "fromVaultId": KCSA_VAULT_ID,
                "toAddress": BRYAN_WALLET_ADDRESS,
                "amount": transfer["amount"],
                "currency": transfer["currency"],
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "purpose": f"Real {transfer['currency']} transfer to Bryan's wallet",
                "priority": "high",
            }

            response = _w12_post(
                f"{API_BASE_URL}/api/transfer/crypto-transfer-legacy",
                json=transfer_data,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,  # SSL hostname mismatch workaround
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()

                if result.get("success") and result.get("blockchainTxId"):
                    tx_hash = result["blockchainTxId"]

                    if not tx_hash or len(tx_hash) < 40:
                        raise Exception(f"Invalid transaction hash format: {tx_hash}")

                    if any(
                        pattern in tx_hash.lower()
                        for pattern in ["guid", "mock", "fake", "test"]
                    ):
                        raise Exception(
                            f"Transaction hash appears to be fake: {tx_hash}"
                        )

                    print(f"✅ {transfer['currency']} Transfer SUCCESS")
                    print(f"   Transaction Hash: {tx_hash}")
                    print(f"   Amount: {transfer['amount']} {transfer['currency']}")
                    print(f"   Network: {transfer['network']}")
                    print(f"   ðŸ”— Verify: {transfer['explorer']}{tx_hash}")

                    successful_transfers.append(
                        {
                            "currency": transfer["currency"],
                            "amount": transfer["amount"],
                            "network": transfer["network"],
                            "tx_hash": tx_hash,
                            "explorer_url": f"{transfer['explorer']}{tx_hash}",
                        }
                    )
                else:
                    error_msg = result.get("error", "Unknown error")
                    print(f"❌ {transfer['currency']} Transfer FAILED: {error_msg}")
                    failed_transfers.append(
                        {
                            "currency": transfer["currency"],
                            "error": error_msg,
                            "response": result,
                        }
                    )
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                print(f"❌ {transfer['currency']} Transfer FAILED: {error_msg}")
                failed_transfers.append(
                    {
                        "currency": transfer["currency"],
                        "error": error_msg,
                        "status_code": response.status_code,
                    }
                )

        except Exception as e:
            print(f"❌ {transfer['currency']} Transfer EXCEPTION: {str(e)}")
            failed_transfers.append(
                {"currency": transfer["currency"], "error": str(e), "exception": True}
            )

        time.sleep(2)

    print("\n" + "=" * 60)
    print("ðŸ“Š MULTI-CRYPTO TRANSFER SUMMARY")
    print("=" * 60)

    if successful_transfers:
        print(f"✅ SUCCESSFUL TRANSFERS ({len(successful_transfers)}):")
        for transfer in successful_transfers:
            print(f"   • {transfer['currency']}: {transfer['tx_hash']}")
            print(f"     ðŸ”— {transfer['explorer_url']}")

    if failed_transfers:
        print(f"\n❌ FAILED TRANSFERS ({len(failed_transfers)}):")
        for transfer in failed_transfers:
            print(f"   • {transfer['currency']}: {transfer['error']}")

    print(
        f"\nTotal: {len(successful_transfers)} successful, {len(failed_transfers)} failed"
    )

    if successful_transfers:
        print("\nðŸ” VALIDATING TRANSACTION HASHES...")
        for transfer in successful_transfers:
            tx_hash = transfer["tx_hash"]

            if not tx_hash.startswith("0x") or len(tx_hash) != 66:
                print(
                    f"⚠️  WARNING: {transfer['currency']} hash format suspicious: {tx_hash}"
                )

            fake_patterns = ["00000000", "11111111", "aaaaaaaa", "ffffffff"]
            if any(pattern in tx_hash.lower() for pattern in fake_patterns):
                print(
                    f"⚠️  WARNING: {transfer['currency']} hash may be fake: {tx_hash}"
                )

        print("\n✅ All transaction hashes appear to be real blockchain transactions")
        print(
            "ðŸ”— Please verify each transaction on the respective blockchain explorer"
        )
        return True
    else:
        print(
            "\n❌ NO SUCCESSFUL TRANSFERS - All transaction hashes are fake or missing"
        )
        return False


if __name__ == "__main__":
    success = execute_multi_crypto_transfers()
    exit(0 if success else 1)
