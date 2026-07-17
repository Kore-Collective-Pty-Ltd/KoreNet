#!/usr/bin/env python3
"""Preflight: map KoreNet treasury candidates and on-chain USDT availability."""

from __future__ import annotations

import json
import os
import sys

USDT_MAINNET = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
USDC_MAINNET = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "a", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"type": "uint256"}],
        "type": "function",
    }
]

TREASURY_CANDIDATES: dict[str, dict[str, str]] = {
    "institutional_treasury": {
        "address": "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524",
        "role": "KCSA institutional pairing (proof-of-reserves / phase-b jobs)",
        "vault_id": "KCSA-500B-ETH-PAIRING",
    },
    "sovereign_liquidity_safe": {
        "address": "0xa513E6E4b8f2a923D98304ec87F64353C4D5C853",
        "role": "Sovereign liquidity deploy treasurySafe / treasuryLp",
        "vault_id": "SOVEREIGN-LIQUIDITY-TREASURY",
    },
    "besu_deployer_mainnet": {
        "address": "0xF20C7A7EC13B326736DD34AeB036D4978f17FFc4",
        "role": "KoreChain Besu deployer (mainnet probes)",
        "vault_id": "KORECHAIN-BESU-DEPLOYER",
    },
    "binance_dest_runbook": {
        "address": "0x189e68461cde198755291c35933a2191ac7915d0",
        "role": "RB-USDT-EMERGENCY runbook destination (not a treasury source)",
        "vault_id": "RUNBOOK-DESTINATION",
    },
    "hot_wallet_target": {
        "address": "0x983c50c743772F177C11c60dAD16832314FE9EBe",
        "role": "Operational hot wallet destination for trading pairs",
        "vault_id": "HOT-WALLET-OPERATIONAL",
    },
}


def normalize_private_key(raw: str) -> str | None:
    value = raw.strip()
    if not value:
        return None
    if value.startswith("0x"):
        value = value[2:]
    if len(value) != 64:
        return None
    try:
        key_bytes = bytes.fromhex(value)
    except ValueError:
        return None
    if len(key_bytes) != 32:
        return None
    return "0x" + value.lower()


def resolve_rpc() -> str:
    explicit = os.getenv("ETH_RPC_URL", "").strip()
    if explicit:
        return explicit
    infura = os.getenv("INFURA_API_KEY", "").strip()
    if infura:
        return f"https://mainnet.infura.io/v3/{infura}"
    return "https://ethereum-rpc.publicnode.com"


def resolve_signing_address() -> tuple[str | None, str | None]:
    for name in (
        "SWAP_PRIVATE_KEY",
        "ETHEREUM_PRIVATE_KEY",
        "DEPLOYER_PRIVATE_KEY",
        "OPERATOR_PRIVATE_KEY",
    ):
        raw = os.getenv(name, "")
        key = normalize_private_key(raw)
        if not key:
            continue
        from web3 import Web3

        return Web3().eth.account.from_key(key).address, name
    return None, None


def probe(required_usdt: float) -> int:
    try:
        from web3 import Web3
    except ImportError:
        print("ERROR: web3 not installed")
        return 1

    rpc = resolve_rpc()
    w3 = Web3(Web3.HTTPProvider(rpc))
    if not w3.is_connected():
        print(f"ERROR: cannot connect to RPC {rpc}")
        return 1

    usdt = w3.eth.contract(
        address=Web3.to_checksum_address(USDT_MAINNET), abi=ERC20_ABI
    )
    usdc = w3.eth.contract(
        address=Web3.to_checksum_address(USDC_MAINNET), abi=ERC20_ABI
    )

    signing_addr, signing_env = resolve_signing_address()
    rows: list[dict] = []

    for label, meta in TREASURY_CANDIDATES.items():
        addr = Web3.to_checksum_address(meta["address"])
        usdt_bal = usdt.functions.balanceOf(addr).call() / 1e6
        usdc_bal = usdc.functions.balanceOf(addr).call() / 1e6
        eth_bal = w3.eth.get_balance(addr) / 1e18
        rows.append(
            {
                "label": label,
                "address": addr,
                "role": meta["role"],
                "vault_id": meta["vault_id"],
                "eth": eth_bal,
                "usdt": usdt_bal,
                "usdc": usdc_bal,
                "funds_transfer": usdt_bal >= required_usdt,
            }
        )

    if signing_addr:
        addr = Web3.to_checksum_address(signing_addr)
        usdt_bal = usdt.functions.balanceOf(addr).call() / 1e6
        usdc_bal = usdc.functions.balanceOf(addr).call() / 1e6
        eth_bal = w3.eth.get_balance(addr) / 1e18
        rows.append(
            {
                "label": "cluster_signing_wallet",
                "address": addr,
                "role": f"Derived from {signing_env} (API + on-chain fallback signer)",
                "vault_id": "ETHEREUM_PRIVATE_KEY",
                "eth": eth_bal,
                "usdt": usdt_bal,
                "usdc": usdc_bal,
                "funds_transfer": usdt_bal >= required_usdt,
            }
        )
    else:
        print("WARN: no valid signing private key in environment")

    print("=" * 72)
    print("HOT WALLET TREASURY PREFLIGHT (Ethereum mainnet)")
    print("=" * 72)
    print(f"RPC: {rpc}")
    print(f"Required USDT: {required_usdt:,.2f}")
    print("Master wallet JSON (MASTER-WALLET-PROD-20250923) is ledger-only, not on-chain")
    print("-" * 72)

    funded = [r for r in rows if r["funds_transfer"]]
    for row in rows:
        flag = "OK" if row["funds_transfer"] else "LOW"
        print(
            f"[{flag}] {row['label']}\n"
            f"  address: {row['address']}\n"
            f"  role:    {row['role']}\n"
            f"  balances: ETH={row['eth']:.6f}  USDT={row['usdt']:,.2f}  USDC={row['usdc']:,.2f}"
        )

    print("-" * 72)
    print("API payout: POST /api/Transfer/liquidity-bridge-crypto-transfer")
    print("  OVEX attempt, then ETHEREUM_PRIVATE_KEY direct ERC-20")
    print("  Needs dotnetPrimary /api/Transfer in unified-api-rollout.yaml + API deploy")

    if funded:
        best = max(funded, key=lambda r: r["usdt"])
        print(f"FUNDED: {best['label']} has {best['usdt']:,.2f} USDT at {best['address']}")
        exit_code = 0
    else:
        print(f"BLOCKED: no probed address holds >= {required_usdt:,.2f} USDT on mainnet")
        print("Next: deploy API rollout fix, verify OVEX_JWT_TOKEN, or fund signing wallet")
        exit_code = 2

    print("=" * 72)
    print(json.dumps({"requiredUsdt": required_usdt, "candidates": rows, "funded": funded}, indent=2))
    return exit_code


def main() -> int:
    amount = float(os.environ.get("USDT_AMOUNT", "10000"))
    return probe(amount)


if __name__ == "__main__":
    raise SystemExit(main())
