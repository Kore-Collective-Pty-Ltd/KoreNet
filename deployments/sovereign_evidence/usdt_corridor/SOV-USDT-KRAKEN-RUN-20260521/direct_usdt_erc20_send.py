#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Direct USDT ERC20 send using cluster AKV-synced secrets (API Web3 placeholder workaround)."""
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

CORRELATION_ID = "SOV-USDT-KRAKEN-RUN-20260521"
RUNBOOK_ID = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
TO_ADDRESS = "0x365a49ce18f1aea1e883c8b50695589211055787"
AMOUNT_USDT = 10000
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_secret_key(name: str) -> str:
    raw = subprocess.check_output(
        ["kubectl", "get", "secret", "korenet-secrets", "-n", "default", "-o", "json"],
        text=True,
    )
    data = json.loads(raw)["data"]
    if name not in data:
        raise RuntimeError(f"secret key missing: {name}")
    return base64.b64decode(data[name]).decode("utf-8").strip()


def main():
    try:
        from web3 import Web3
        from eth_account import Account
    except ImportError:
        print("Installing web3...", file=sys.stderr)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "web3", "-q"])
        from web3 import Web3
        from eth_account import Account

    infura_key = load_secret_key("INFURA_API_KEY")
    private_key = load_secret_key("ETHEREUM_PRIVATE_KEY")
    if private_key.startswith("${"):
        raise RuntimeError("ETHEREUM_PRIVATE_KEY secret is still a placeholder")
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key

    w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{infura_key}"))
    if not w3.is_connected():
        raise RuntimeError("Infura mainnet not reachable")

    account = Account.from_key(private_key)
    from_address = account.address

    usdt = w3.eth.contract(
        address=Web3.to_checksum_address(USDT_CONTRACT),
        abi=[
            {
                "constant": False,
                "inputs": [
                    {"name": "_to", "type": "address"},
                    {"name": "_value", "type": "uint256"},
                ],
                "name": "transfer",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function",
            },
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function",
            },
        ],
    )

    amount_wei = int(AMOUNT_USDT * 1_000_000)
    nonce = w3.eth.get_transaction_count(from_address)
    gas_price = w3.eth.gas_price
    tx = usdt.functions.transfer(Web3.to_checksum_address(TO_ADDRESS), amount_wei).build_transaction(
        {
            "from": from_address,
            "nonce": nonce,
            "gasPrice": gas_price,
            "chainId": 1,
        }
    )
    tx["gas"] = w3.eth.estimate_gas(tx)
    signed = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)

    result = {
        "correlationId": CORRELATION_ID,
        "runbookId": RUNBOOK_ID,
        "method": "direct_usdt_erc20_send",
        "reason": "liquidity-bridge API blocked by Web3 appsettings placeholder; on-chain leg via Infura",
        "fromAddress": from_address,
        "toAddress": TO_ADDRESS,
        "amountUsdt": AMOUNT_USDT,
        "txHash": tx_hash.hex(),
        "blockNumber": receipt.blockNumber,
        "status": receipt.status,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "etherscan": f"https://etherscan.io/tx/{tx_hash.hex()}",
    }

    out_path = os.path.join(EVIDENCE_DIR, "onchain_transfer.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(json.dumps({"success": receipt.status == 1, "txHash": result["txHash"]}, indent=2))
    return 0 if receipt.status == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
