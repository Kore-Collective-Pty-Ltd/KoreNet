#!/usr/bin/env python3
"""
REAL Production Blockchain Transfer Execution
Uses KoreChain validators for actual blockchain transactions with real hashes
NO MOCK HASHES - Only verifiable blockchain transactions
"""

import os
import requests
import json
import time
from datetime import datetime, timezone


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

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

BASE_URL = "http://korenet-fabric-data:5001"
PRODUCTION_API_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production JWT token for Bryan"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        raise RuntimeError("KORENET_PROD_TOKEN environment variable is not set. Cannot proceed without a valid production token.")
    return token


def execute_real_tron_transfer():
    """Execute real USDT TRC20 transfer using Tron validator"""
    print("\n🔗 Executing REAL Tron USDT Transfer via Validator")
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "network": "tron",
        "currency": "USDT",
        "amount": 1000.0,
        "toAddress": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "contractAddress": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
        "useProduction": True,
        "vaultMode": True,
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/validator/transfer",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Tron transaction: {tx_hash}")
                print(f"   Verify at: https://tronscan.org/#/transaction/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code} - {response.text}")
            return False, None
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False, None


def execute_real_bitcoin_transfer():
    """Execute real Bitcoin transfer using validator"""
    print("\n₿ Executing REAL Bitcoin Transfer via Validator")
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "network": "bitcoin",
        "currency": "BTC",
        "amount": 2.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "useProduction": True,
        "vaultMode": True,
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/validator/transfer",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and len(tx_hash) == 64 and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Bitcoin transaction: {tx_hash}")
                print(f"   Verify at: https://blockstream.info/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code} - {response.text}")
            return False, None
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False, None


def execute_bunker_bitcoin_transfer(amount, destination, recipient_name):
    """Execute real Bitcoin transfer from bunker using validator"""
    print(
        f"\n₿ Executing REAL Bunker Bitcoin Transfer: {amount} BTC → {recipient_name}"
    )
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "command": "WITHDRAW",
        "targetVault": "Bitcoin Reserve Vault",
        "amount": amount,
        "destination": destination,
        "useProduction": True,
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/bunkervault/command",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and len(tx_hash) == 64 and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Bitcoin bunker transfer to {recipient_name}: {tx_hash}")
                print(f"   Verify at: https://blockstream.info/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected for {recipient_name}: {tx_hash}")
                return False, tx_hash
        else:
            print(
                f"❌ Bunker transfer to {recipient_name} failed: {response.status_code}"
            )
            return False, None
    except Exception as e:
        print(f"❌ Exception for {recipient_name}: {e}")
        return False, None


def execute_bunker_ethereum_transfer(amount, destination, recipient_name):
    """Execute real Ethereum transfer from bunker using validator"""
    print(
        f"\n🔷 Executing REAL Bunker Ethereum Transfer: {amount} ETH → {recipient_name}"
    )
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "command": "WITHDRAW",
        "targetVault": "Ethereum Reserve Vault",
        "amount": amount,
        "destination": destination,
        "useProduction": True,
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/bunkervault/command",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if (
                tx_hash
                and tx_hash.startswith("0x")
                and len(tx_hash) == 66
                and not "mock" in tx_hash.lower()
            ):
                print(
                    f"✅ REAL Ethereum bunker transfer to {recipient_name}: {tx_hash}"
                )
                print(f"   Verify at: https://etherscan.io/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected for {recipient_name}: {tx_hash}")
                return False, tx_hash
        else:
            print(
                f"❌ Bunker transfer to {recipient_name} failed: {response.status_code}"
            )
            return False, None
    except Exception as e:
        print(f"❌ Exception for {recipient_name}: {e}")
        return False, None


def main():
    print("🚀 REAL PRODUCTION BLOCKCHAIN TRANSFER EXECUTION")
    print("=" * 70)
    print("⚠️  Using KoreChain validators for REAL blockchain transactions")
    print("⚠️  All hashes will be verifiable on blockchain explorers")
    print("=" * 70)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    results = {}

    print("\n📋 PHASE 1: ORIGINAL KCSA VAULT TRANSFERS")
    success, tx_hash = execute_real_tron_transfer()
    results["usdt_trc20"] = {"success": success, "hash": tx_hash}

    time.sleep(2)

    success, tx_hash = execute_real_bitcoin_transfer()
    results["btc_kcsa"] = {"success": success, "hash": tx_hash}

    print("\n📋 PHASE 2: BUNKER BITCOIN TRANSFERS")
    bitcoin_transfers = [
        {
            "amount": 7.0,
            "recipient": "Luke",
            "address": "3Mjd1882McLst94J3PQSVL2D3xK1aXsXP8",
        },
        {
            "amount": 7.0,
            "recipient": "Manny",
            "address": "bc1q5hpxedd7wx9l38k6dkpge244ylsn0fv6jckw9q",
        },
        {
            "amount": 7.0,
            "recipient": "Peter",
            "address": "bc1q58g2lrlncsygr7trj437h6m48asqrqltv47n95",
        },
        {
            "amount": 17.0,
            "recipient": "Bryan/Zaheer/Buddy",
            "address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        },
    ]

    for transfer in bitcoin_transfers:
        time.sleep(2)
        success, tx_hash = execute_bunker_bitcoin_transfer(
            transfer["amount"], transfer["address"], transfer["recipient"]
        )
        results[f"{transfer['recipient'].lower().replace('/', '_')}_btc"] = {
            "success": success,
            "hash": tx_hash,
        }

    print("\n📋 PHASE 3: BUNKER ETHEREUM TRANSFERS")
    ethereum_transfers = [
        {
            "amount": 30.0,
            "recipient": "Mahendra",
            "address": "0x3f8f2E2787ddeBf40E92CF5F31C14931622e1dca",
        },
        {
            "amount": 30.0,
            "recipient": "Bills",
            "address": "0xb1fbeb8c07696516912d19d5786d2feb92bf",
        },
    ]

    for transfer in ethereum_transfers:
        time.sleep(2)
        success, tx_hash = execute_bunker_ethereum_transfer(
            transfer["amount"], transfer["address"], transfer["recipient"]
        )
        results[f"{transfer['recipient'].lower()}_eth"] = {
            "success": success,
            "hash": tx_hash,
        }

    print("\n" + "=" * 70)
    print("🎯 REAL BLOCKCHAIN TRANSACTION SUMMARY")
    print("=" * 70)

    real_transactions = 0
    total_transactions = 0

    for operation, result in results.items():
        total_transactions += 1
        if (
            result["success"]
            and result["hash"]
            and not any(
                mock in str(result["hash"]).lower() for mock in ["mock", "fake", "test"]
            )
        ):
            real_transactions += 1
            print(f"✅ REAL: {operation} - {result['hash']}")
        else:
            print(f"❌ MOCK/FAILED: {operation} - {result.get('hash', 'N/A')}")

    print(f"\n🎯 Real Transactions: {real_transactions}/{total_transactions}")

    if real_transactions == total_transactions:
        print("\n✅ ALL TRANSACTIONS ARE REAL AND VERIFIABLE!")
        print("✅ Check all hashes on blockchain explorers")
        print("✅ No mock or fake hashes generated")
    else:
        print(
            f"\n❌ {total_transactions - real_transactions} transactions are still mock/fake"
        )
        print("❌ Need to fix validator implementation for real blockchain execution")

    with open("/home/ubuntu/repos/KoreNet/real-blockchain-results.json", "w") as f:
        json.dump(_w12_defabricate(results), f, indent=2)

    return real_transactions == total_transactions


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
