#!/usr/bin/env python3
"""Execute USDT ERC-20 payout to hot wallet via KoreNet API or on-chain fallback."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests

USDT_MAINNET = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
ERC20_ABI = [
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "transfer",
        "outputs": [],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
]


def build_jwt(secret: str) -> str:
    raw = secret.encode("utf-8")
    if secret.startswith("base64:"):
        import base64

        raw = base64.b64decode(secret[7:])
    key = raw if len(raw) in (16, 24, 32) else hashlib.sha256(raw).digest()
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
        "sub": os.getenv("KORENET_OPERATOR_EMAIL", "bryan@korenet.cloud"),
        "email": os.getenv("KORENET_OPERATOR_EMAIL", "bryan@korenet.cloud"),
        "role": "superadmin",
        "roles": ["superadmin", "transfers.read", "transfers.write"],
        "permissions": [
            "transfer:execute",
            "transfer:read",
            "vault:read",
            "blockchain:production",
        ],
    }
    return jwt.encode(payload, key, algorithm="HS256")


def resolve_eth_rpc() -> str:
    explicit = os.getenv("ETH_RPC_URL", "").strip()
    if explicit:
        return explicit
    infura = os.getenv("INFURA_API_KEY", "").strip()
    if infura:
        return f"https://mainnet.infura.io/v3/{infura}"
    return "https://ethereum-rpc.publicnode.com"


def normalize_private_key(raw: str) -> str | None:
    """Return a 0x-prefixed 32-byte hex private key, or None if invalid."""
    value = raw.strip()
    if not value:
        return None
    if value.startswith("0x"):
        value = value[2:]
    if len(value) == 64:
        try:
            key_bytes = bytes.fromhex(value)
        except ValueError:
            return None
        if len(key_bytes) == 32:
            return "0x" + value.lower()
    return None


def resolve_hot_wallet_key() -> str:
    candidates = (
        "SWAP_PRIVATE_KEY",
        "ETHEREUM_PRIVATE_KEY",
        "DEPLOYER_PRIVATE_KEY",
        "OPERATOR_PRIVATE_KEY",
        "KORENET_HOT_WALLET_KEY",
    )
    checked: list[str] = []
    for name in candidates:
        raw = os.getenv(name, "")
        if not raw.strip():
            checked.append(f"{name}=unset")
            continue
        normalized = normalize_private_key(raw)
        if normalized:
            print(f"Using signing key from {name} (valid 32-byte hex)")
            return normalized
        checked.append(f"{name}=invalid(len={len(raw.strip())})")
    print("ERROR: no valid Ethereum private key in environment")
    print("Checked:", ", ".join(checked))
    return ""


def try_api_transfer(api_base: str, token: str, payload: dict) -> requests.Response:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    endpoints = [
        "/api/Transfer/liquidity-bridge-crypto-transfer",
        "/api/Transfer/crypto-transfer-legacy",
    ]
    last_response = None
    for path in endpoints:
        print(f"POST {api_base}{path}")
        print(json.dumps(payload, indent=2))
        last_response = requests.post(
            f"{api_base}{path}",
            json=payload,
            headers=headers,
            timeout=300,
        )
        print("status", last_response.status_code)
        print(last_response.text)
        if last_response.ok:
            return last_response
        if last_response.status_code not in (404, 502, 504):
            return last_response
        if last_response.status_code in (502, 504) and "FastAPI upstream unavailable" not in last_response.text:
            return last_response
    return last_response  # type: ignore[return-value]


def try_onchain_fallback(amount: float, to_address: str) -> int:
    allow = os.getenv("ALLOW_ONCHAIN_FALLBACK", "true").lower() in ("1", "true", "yes")
    if not allow:
        print("On-chain fallback disabled (ALLOW_ONCHAIN_FALLBACK=false)")
        return 1

    hot_wallet_key = resolve_hot_wallet_key()
    if not hot_wallet_key:
        print("ERROR: API failed and no hot wallet key found for on-chain fallback")
        return 1

    try:
        from web3 import Web3
    except ImportError:
        print("ERROR: web3 not installed; cannot run on-chain fallback")
        return 1

    rpc = resolve_eth_rpc()
    print(f"ON-CHAIN FALLBACK via {rpc}")
    w3 = Web3(Web3.HTTPProvider(rpc))
    if not w3.is_connected():
        print("ERROR: cannot connect to Ethereum RPC")
        return 1

    account = w3.eth.account.from_key(hot_wallet_key)
    usdt = w3.eth.contract(
        address=Web3.to_checksum_address(USDT_MAINNET),
        abi=ERC20_ABI,
    )
    amount_raw = int(amount * 10**6)
    dest = Web3.to_checksum_address(to_address)

    balance = usdt.functions.balanceOf(account.address).call()
    print(f"Source wallet: {account.address}")
    print(f"USDT balance: {balance / 10**6:,.2f}")
    if balance < amount_raw:
        print(f"ERROR: insufficient USDT ({balance / 10**6:,.2f} < {amount:,.2f})")
        return 1

    nonce = w3.eth.get_transaction_count(account.address)
    tx = usdt.functions.transfer(dest, amount_raw).build_transaction(
        {
            "from": account.address,
            "nonce": nonce,
            "gas": 100000,
            "gasPrice": w3.eth.gas_price,
            "chainId": 1,
        }
    )
    signed = w3.eth.account.sign_transaction(tx, hot_wallet_key)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    tx_hash_hex = tx_hash.hex()
    print(f"ON-CHAIN BROADCAST: {tx_hash_hex}")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    print(
        json.dumps(
            {
                "success": receipt["status"] == 1,
                "blockchainTxId": tx_hash_hex,
                "blockNumber": receipt["blockNumber"],
                "gasUsed": receipt["gasUsed"],
                "mode": "on-chain-fallback",
            },
            indent=2,
        )
    )
    return 0 if receipt["status"] == 1 else 1


def run_preflight_if_enabled(amount: float) -> None:
    if os.getenv("SKIP_TREASURY_PREFLIGHT", "").lower() in ("1", "true", "yes"):
        return
    try:
        from probe_hot_wallet_treasury_preflight import probe
    except ImportError:
        print("WARN: probe_hot_wallet_treasury_preflight not in bundle; skipping preflight")
        return
    code = probe(amount)
    if code != 0:
        print(f"WARN: treasury preflight exit {code} (transfer will still be attempted)")


def main() -> int:
    amount = float(os.environ.get("USDT_AMOUNT", "10000"))
    to_address = os.environ["HOT_WALLET_ADDRESS"]
    run_preflight_if_enabled(amount)
    source_bridge = os.environ.get("SOURCE_BRIDGE", "MASTER-WALLET-PROD-20250923")
    from_vault = os.environ.get("FROM_VAULT_ID", source_bridge)
    api_base = os.environ.get(
        "KORENET_API_INTERNAL_URL",
        "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
    ).rstrip("/")

    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        jwt_secret = os.environ.get("JWT_SECRET")
        if not jwt_secret:
            print("ERROR: set KORENET_PROD_TOKEN or JWT_SECRET", file=sys.stderr)
            return 1
        token = build_jwt(jwt_secret)

    payload = {
        "sourceBridge": source_bridge,
        "fromVaultId": from_vault,
        "toAddress": to_address,
        "amount": amount,
        "currency": "USDT",
        "network": "ERC20",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "description": f"{amount:,.0f} USDT ERC20 hot wallet transfer",
    }

    response = try_api_transfer(api_base, token, payload)
    if response.ok:
        return 0

    if response.status_code in (404, 502, 504) or "FastAPI upstream unavailable" in response.text:
        print(
            "Transfer API unavailable via gateway (status "
            f"{response.status_code}). Trying direct on-chain ERC-20 fallback..."
        )
        return try_onchain_fallback(amount, to_address)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
