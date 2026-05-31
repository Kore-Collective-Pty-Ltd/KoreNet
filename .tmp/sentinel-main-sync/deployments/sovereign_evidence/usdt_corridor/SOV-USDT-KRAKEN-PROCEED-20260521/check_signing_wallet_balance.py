#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Report signing wallet USDT/ETH balance without logging secrets."""
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"


def load_secret_key(name: str) -> str:
    raw = subprocess.check_output(
        ["kubectl", "get", "secret", "korenet-secrets", "-n", "default", "-o", "json"],
        text=True,
    )
    data = json.loads(raw)["data"]
    if name not in data:
        raise RuntimeError(f"secret key missing: {name}")
    val = base64.b64decode(data[name]).decode("utf-8").strip()
    if val.startswith("${") or val.startswith("#{"):
        raise RuntimeError(f"{name} is still a placeholder in korenet-secrets")
    return val


def main():
    try:
        from web3 import Web3
        from eth_account import Account
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "web3", "-q"])
        from web3 import Web3
        from eth_account import Account

    infura_key = load_secret_key("INFURA_API_KEY")
    private_key = load_secret_key("ETHEREUM_PRIVATE_KEY")
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key

    w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{infura_key}"))
    account = Account.from_key(private_key)
    address = account.address

    usdt = w3.eth.contract(
        address=Web3.to_checksum_address(USDT_CONTRACT),
        abi=[
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function",
            }
        ],
    )
    usdt_raw = usdt.functions.balanceOf(address).call()
    usdt_balance = usdt_raw / 1_000_000
    eth_balance = float(w3.from_wei(w3.eth.get_balance(address), "ether"))

    report = {
        "correlationId": "SOV-USDT-KRAKEN-PROCEED-20260521",
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "signingWalletAddress": address,
        "usdtBalance": usdt_balance,
        "ethBalance": eth_balance,
        "fundedFor10kUsdt": usdt_balance >= 10000,
        "treasuryActionRequired": usdt_balance < 10000,
        "note": (
            "Hot wallet has no USDT; fund signing wallet before on-chain liquidity-bridge."
            if usdt_balance < 10000
            else "Hot wallet funded for 10k USDT transfer."
        ),
    }
    out_path = os.path.join(EVIDENCE_DIR, "signing_wallet_balance.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
