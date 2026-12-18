#!/usr/bin/env python3
"""
Runbook: RB-ETH-PRODUCTION-WITHDRAWAL-20260612
Production ETH withdrawal via sovereign stack (no native ETH treasury balance required):
  Phase A — KoreChain KUSD lock + KoreBridge → Ethereum USDC (treasury hot wallet)
  Phase B — On-chain USDC → ETH swap (Uniswap router) to whitelisted destination

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-ETH-PRODUCTION-WITHDRAWAL-20260612

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):
  {
    "amount_eth": 100,
    "to_address": "0x...",
    "correlation_id": "optional",
    "eth_usd_rate": 3800,          # optional — USDC/KUSD sizing for bridge
    "kusd_amount": 400000,         # optional — overrides eth_usd_rate sizing
    "bridge_slippage_pct": 2.0     # optional — extra KUSD buffer over spot
  }
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid

RUNBOOK_ID = "RB-ETH-PRODUCTION-WITHDRAWAL-20260612"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

WHITELISTED = frozenset(
    {
        "0x189e68461cde198755291c35933a2191ac7915d0",
        "0xe905f24afb6cba5d507570adbfd77aaceca29473",
    }
)

KORENET_API_INTERNAL_URL = os.environ.get(
    "KORENET_API_INTERNAL_URL",
    "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
)
PNR_PREFLIGHT_URL = os.environ.get(
    "PNR_PREFLIGHT_URL",
    "http://koreops-pnr.korenet.svc.cluster.local",
)

KORECHAIN_NAME = "korechain"
ETHEREUM_CHAIN = "ethereum"
KUSD_SYMBOL = "KUSD"
USDC_SYMBOL = "USDC"
KORESAFE_WALLET_ADDRESS = os.environ.get(
    "KORESAFE_WALLET_ADDRESS",
    "0x5b73C48d5829F8454B4f7087535480B55EA1Fc25",
)
ETHEREUM_TREASURY_ADDRESS = os.environ.get(
    "ETHEREUM_TREASURY_ADDRESS",
    "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524",
)
KUSD_CONTRACT_KORECHAIN = os.environ.get(
    "KUSD_CONTRACT_KORECHAIN",
    "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1",
)
BRIDGE_SOURCE_ASSET = os.environ.get("BRIDGE_SOURCE_ASSET", "KUSDV2")
BRIDGE_TOKEN_CONTRACT = os.environ.get(
    "BRIDGE_TOKEN_CONTRACT",
    "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512",
)
BRIDGE_TOKEN_DECIMALS = int(os.environ.get("BRIDGE_TOKEN_DECIMALS", "6"))
BRIDGE_POLL_SECONDS = int(os.environ.get("BRIDGE_POLL_SECONDS", "120"))
BRIDGE_POLL_INTERVAL = int(os.environ.get("BRIDGE_POLL_INTERVAL", "10"))


def _http_json(
    method: str,
    url: str,
    body: dict | None = None,
    token: str | None = None,
    timeout: int = 120,
) -> dict:
    import urllib.error
    import urllib.request

    data = None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = raw
        raise RuntimeError(f"HTTP {exc.code} {url}: {detail}") from exc


def _login() -> str:
    password = os.environ.get("KORENET_ADMIN_PASSWORD", "")
    if not password:
        raise RuntimeError("KORENET_ADMIN_PASSWORD required for KoreNet API auth")
    email = os.environ.get("KORENET_ADMIN_EMAIL", "bryan@korenet.cloud")
    result = _http_json(
        "POST",
        f"{KORENET_API_INTERNAL_URL.rstrip('/')}/api/auth/login",
        {"email": email, "password": password},
    )
    token = result.get("token") or result.get("sessionToken") or result.get("access_token")
    if not token:
        raise RuntimeError(f"Login response missing token: {json.dumps(result)}")
    return token


def _pnr_ok() -> bool:
    import urllib.request

    url = f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status"
    headers = {}
    token = (
        os.environ.get("PNR_PREFLIGHT_TOKEN", "")
        or os.environ.get("SENTINEL_BEARER", "")
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("killSwitchArmed"):
        return False
    state = data.get("state")
    if isinstance(state, bool):
        return state
    if isinstance(state, int):
        return state == 1
    return str(state).lower() in ("armed", "1")


def _is_real_tx_hash(value: str | None) -> bool:
    if not value:
        return False
    tx = str(value).strip()
    if tx.startswith("CC-") or tx.startswith("ASWP-") or tx.startswith("BRG-"):
        return False
    return tx.startswith("0x") and len(tx) == 66


def _resolve_kusd_amount(amount_eth: float, params: dict) -> float:
    if params.get("kusd_amount"):
        return float(params["kusd_amount"])
    rate = float(params.get("eth_usd_rate") or os.environ.get("ETH_USD_RATE", "3800"))
    buffer_pct = float(params.get("bridge_slippage_pct", 2.0))
    return round(amount_eth * rate * (1.0 + buffer_pct / 100.0), 2)


def _bridge_kusd_to_usdc(
    token: str,
    base: str,
    kusd_amount: float,
    correlation_id: str,
) -> dict:
    kore_id = f"ETH-WD-{correlation_id[:8].upper()}"
    payload = {
        "sourceChain": KORECHAIN_NAME,
        "targetChain": ETHEREUM_CHAIN,
        "amount": kusd_amount,
        "asset": BRIDGE_SOURCE_ASSET,
        "currency": USDC_SYMBOL,
        "koreId": kore_id,
        "fromAddress": KORESAFE_WALLET_ADDRESS,
        "toAddress": ETHEREUM_TREASURY_ADDRESS,
        "correlationId": correlation_id,
        "tokenContract": BRIDGE_TOKEN_CONTRACT,
        "tokenDecimals": BRIDGE_TOKEN_DECIMALS,
        "enableEscrow": True,
        "enableOracle": True,
        "enableRouter": True,
        "enableKoreNow": True,
        "enableUniversalLick": True,
        "personaIds": ["koresafe", "korebridge", "omega777", "cryptohost"],
        "metadata": {
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "sourceAsset": BRIDGE_SOURCE_ASSET,
            "destinationAsset": USDC_SYMBOL,
            "bridgeLeg": f"{BRIDGE_SOURCE_ASSET}-USDC",
        },
    }
    result = _http_json("POST", f"{base}/api/CrossChain/transfer", payload, token=token, timeout=180)
    if not result.get("success"):
        raise RuntimeError(f"KUSD bridge failed: {json.dumps(result)}")
    tx = result.get("transactionHash") or result.get("txHash")
    if not _is_real_tx_hash(tx):
        transfer_id = result.get("transferId") or result.get("koreId")
        if transfer_id:
            deadline = time.time() + BRIDGE_POLL_SECONDS
            while time.time() < deadline:
                time.sleep(BRIDGE_POLL_INTERVAL)
                status = _http_json(
                    "GET",
                    f"{base}/api/CrossChain/transfer/{transfer_id}",
                    token=token,
                )
                tx = status.get("transactionHash")
                if _is_real_tx_hash(tx):
                    result["transactionHash"] = tx
                    break
        if not _is_real_tx_hash(tx):
            raise RuntimeError(
                f"Bridge submitted but no on-chain hash yet: {json.dumps(result)}"
            )
    return result


def _swap_usdc_to_eth(
    token: str,
    base: str,
    usdc_amount: float,
    to_address: str,
    correlation_id: str,
) -> dict:
    payload = {
        "giveAsset": USDC_SYMBOL,
        "giveAmount": usdc_amount,
        "receiveAsset": "ETH",
        "fromAddress": to_address,
        "network": ETHEREUM_CHAIN,
        "correlationId": correlation_id,
    }
    result = _http_json(
        "POST",
        f"{base}/api/blockchain/atomic-swap",
        payload,
        token=token,
        timeout=180,
    )
    if not result.get("success"):
        raise RuntimeError(f"USDC→ETH swap failed: {json.dumps(result)}")
    tx = (
        result.get("transactionHash")
        or result.get("txHash")
        or result.get("transactionId")
    )
    if not _is_real_tx_hash(tx):
        raise RuntimeError(f"Swap lacks real on-chain hash: {json.dumps(result)}")
    return result


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1].strip() != CONFIRMATION_PHRASE:
        print(f"Refused: confirmation phrase required: {CONFIRMATION_PHRASE}")
        return 2

    params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    amount_eth = float(params.get("amount_eth", 0))
    to_address = str(params.get("to_address", "")).strip()
    correlation_id = str(params.get("correlation_id") or uuid.uuid4())

    if amount_eth <= 0:
        print("Invalid amount_eth")
        return 2
    if to_address.lower() not in WHITELISTED:
        print(f"Address not whitelisted: {to_address}")
        return 2

    if not _pnr_ok():
        print("PNR preflight failed (not Armed or kill-switch armed)")
        return 2

    kusd_amount = _resolve_kusd_amount(amount_eth, params)
    token = _login()
    base = KORENET_API_INTERNAL_URL.rstrip("/")

    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "runbook": RUNBOOK_ID,
                "path": "KUSD→USDC→ETH",
                "amountEth": amount_eth,
                "kusdBridgeAmount": kusd_amount,
                "toAddress": to_address,
                "koresafeWallet": KORESAFE_WALLET_ADDRESS,
                "bridgeSourceAsset": BRIDGE_SOURCE_ASSET,
                "bridgeTokenContract": BRIDGE_TOKEN_CONTRACT,
                "ethereumTreasury": ETHEREUM_TREASURY_ADDRESS,
            },
            indent=2,
        )
    )

    bridge_result = _bridge_kusd_to_usdc(token, base, kusd_amount, correlation_id)
    print(json.dumps({"phase": "bridge", "result": bridge_result}, indent=2))

    swap_result = _swap_usdc_to_eth(token, base, kusd_amount, to_address, correlation_id)
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "runbook": RUNBOOK_ID,
                "phase": "swap",
                "result": swap_result,
                "status": "COMPLETE",
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
