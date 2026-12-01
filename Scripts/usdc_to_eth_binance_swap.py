#!/usr/bin/env python3
"""USDC -> native ETH swap to Binance destination via KoreNet API atomic-swap."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

from web3 import Web3

USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "a", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"type": "uint256"}],
        "type": "function",
    }
]


# W7-SCRIPTS-SWEEP: durable idempotency for the two money-moving POSTs
# (CrossChain USDC release + atomic swap). Claims are on stable leg
# identity; volatile correlationId is excluded from the instruction hash.
import hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _strip_volatile(value):
    if isinstance(value, dict):
        return {k: _strip_volatile(v) for k, v in value.items()
                if k not in ("correlationId", "timestamp", "nonce", "requestId")}
    if isinstance(value, list):
        return [_strip_volatile(v) for v in value]
    return value


def guarded_post(url, body, token, *, payment_id, channel):
    """Claim -> POST -> finish. Raises RuntimeError on guard refusal."""
    guard = _get_guard()
    if guard is None:
        return http_json("POST", url, body, token=token)
    instruction = {"url": url, "body": _strip_volatile(body)}
    try:
        claim = guard.claim(payment_id, instruction, channel=channel)
    except Exception as exc:
        raise RuntimeError(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}") from exc
    if claim.status == "duplicate":
        return {"success": True, "dedupeSkipped": True,
                "dedupe": "already_acknowledged",
                "canonicalEvidenceClass": None,
                "truthNote": "identical instruction already acknowledged "
                             "on a prior run — not resubmitted"}
    if claim.status == "indeterminate":
        raise RuntimeError(
            "IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt outcome "
            "unknown — reconcile, never auto-resubmit")
    try:
        resp = http_json("POST", url, body, token=token)
    except Exception:
        try:
            guard.finish(payment_id, instruction, "indeterminate",
                         detail="request exception — outcome unknown")
        except Exception:
            pass
        raise
    ok = bool(resp.get("success") or resp.get("transactionHash")
              or resp.get("txHash") or resp.get("transactionId"))
    try:
        guard.finish(payment_id, instruction,
                     "acknowledged" if ok else "indeterminate",
                     detail="response received" if ok else "no success marker")
    except Exception:
        pass
    return resp


def http_json(method, url, body=None, token=None, timeout=300):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = raw
        raise RuntimeError(f"HTTP {exc.code} {url}: {detail}") from exc


def login(api_base: str) -> str:
    for payload in (
        {"email": os.environ["KORENET_ADMIN_EMAIL"], "password": os.environ["KORENET_ADMIN_PASSWORD"]},
        {"username": "admin", "password": os.environ["KORENET_ADMIN_PASSWORD"]},
    ):
        try:
            login_body = http_json("POST", f"{api_base}/api/auth/login", payload)
            token = login_body.get("token") or login_body.get("access_token") or login_body.get("sessionToken")
            if token:
                return token
        except Exception as exc:
            print("login_attempt_failed", exc)
    raise RuntimeError("API login failed")


def poll_treasury(w3, treasury: str, usdc_amount: float, min_eth: float, timeout_s: int):
    usdc_c = w3.eth.contract(address=Web3.to_checksum_address(USDC), abi=ERC20_ABI)
    treasury = Web3.to_checksum_address(treasury)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        usdc = usdc_c.functions.balanceOf(treasury).call() / 1e6
        eth = w3.eth.get_balance(treasury) / 1e18
        print("treasury_poll usdc", usdc, "eth", eth)
        if usdc >= usdc_amount * 0.99 and eth >= min_eth:
            return usdc, eth
        time.sleep(15)
    usdc = usdc_c.functions.balanceOf(treasury).call() / 1e6
    eth = w3.eth.get_balance(treasury) / 1e18
    return usdc, eth


def request_usdc_release(api_base: str, token: str, treasury: str, amount: float, correlation: str):
    payload = {
        "sourceChain": "korechain",
        "targetChain": "ethereum",
        "amount": amount,
        "asset": "KUSDV2",
        "currency": "USDC",
        "koreId": f"USDC-REL-{correlation[:12].upper()}",
        "fromAddress": treasury,
        "toAddress": treasury,
        "correlationId": correlation,
        "tokenContract": "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512",
        "tokenDecimals": 6,
        "enableEscrow": True,
        "enableOracle": True,
        "enableRouter": True,
        "enableKoreNow": True,
        "enableUniversalLick": True,
        "personaIds": ["koresafe", "korebridge", "omega777"],
        "metadata": {"leg": "usdc-release-before-eth-swap", "correlationId": correlation},
    }
    try:
        resp = guarded_post(
            f"{api_base}/api/CrossChain/transfer", payload, token,
            payment_id=f"USDC-ETH-SWAP:{correlation}:usdc-release",
            channel="crosschain-transfer")
        print("crosschain_release", json.dumps(resp, indent=2)[:4000])
        return resp
    except Exception as exc:
        print("crosschain_release_failed", exc)
        return None


def main():
    api_base = os.environ["KORENET_API_INTERNAL_URL"].rstrip("/")
    infura = os.environ["INFURA_API_KEY"]
    treasury = Web3.to_checksum_address(os.environ["ETHEREUM_TREASURY_ADDRESS"])
    dest = Web3.to_checksum_address(os.environ["DEST_ADDRESS"])
    usdc_amount = float(os.environ.get("USDC_AMOUNT", "387600"))
    min_eth = float(os.environ.get("MIN_TREASURY_ETH", "0.01"))
    poll_seconds = int(os.environ.get("USDC_POLL_SECONDS", "600"))
    correlation = os.environ.get("CORRELATION_ID", "usdc-eth-binance-20260614")

    w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{infura}"))
    token = login(api_base)
    print("api_login_ok")

    usdc, eth = poll_treasury(w3, treasury, usdc_amount, min_eth, timeout_s=30)
    if usdc < usdc_amount * 0.99:
        print("requesting_usdc_release", usdc_amount)
        request_usdc_release(api_base, token, treasury, usdc_amount, correlation)
        usdc, eth = poll_treasury(w3, treasury, usdc_amount, min_eth, timeout_s=poll_seconds)

    if usdc < usdc_amount * 0.99:
        print("BLOCKED treasury USDC", usdc, "need", usdc_amount)
        sys.exit(2)
    if eth < min_eth:
        print("BLOCKED treasury ETH gas", eth, "need", min_eth)
        sys.exit(3)

    swap = guarded_post(
        f"{api_base}/api/blockchain/atomic-swap",
        {
            "giveAsset": "USDC",
            "giveAmount": usdc_amount,
            "receiveAsset": "ETH",
            "fromAddress": dest,
            "network": "ethereum",
            "correlationId": correlation,
        },
        token,
        payment_id=f"USDC-ETH-SWAP:{correlation}:atomic-swap",
        channel="atomic-swap",
    )
    if record_script_decision is not None and swap.get("success"):
        record_script_decision(
            scope=f"usdc-eth-swap:{correlation}",
            decision="accept_for_purpose",
            rule_id="ATOMIC_SWAP_SUBMISSION",
            evidence_ref=f"swap-tx:{swap.get('transactionHash') or swap.get('txHash') or swap.get('transactionId')}",
            next_authorised_action=(
                "verify destination-chain credit before treating the swap "
                "as complete — swap ack is transport evidence only"
            ),
            service="usdc_to_eth_binance_swap",
        )
    print("swap", json.dumps(swap, indent=2))
    tx = swap.get("transactionHash") or swap.get("txHash") or swap.get("transactionId")
    if not swap.get("success") or not (tx and str(tx).startswith("0x") and len(str(tx)) == 66):
        sys.exit(4)

    dest_eth = w3.eth.get_balance(dest) / 1e18
    print("SUCCESS swap_tx", tx, "dest_native_eth", dest_eth)


if __name__ == "__main__":
    main()
