#!/usr/bin/env python3
"""
Runbook: RB-TOKEN-MINT-SUPPLY-UPLIFT-001

Purpose:
- Mint each configured token to at least 10M, ideally 1B, where mint is permitted.
- Writes snapshot report with success/failure per token.

Confirmation phrase (exact):
  CONFIRM RUNBOOK EXECUTION: RB-TOKEN-MINT-SUPPLY-UPLIFT-001
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from web3 import Web3

RUNBOOK_ID = "RB-TOKEN-MINT-SUPPLY-UPLIFT-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "docs" / "reports"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TOKENS = [
    {"symbol": "KUSDV2", "address": "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512", "decimals": 6},
    {"symbol": "KUSD", "address": "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1", "decimals": 6},
    {"symbol": "KSOVV2", "address": "0x5FC8d32690cc91D4c39d9d3abcBD16989F875707", "decimals": 18},
    {"symbol": "KBOND", "address": "0x809d550fca64d94Bd9F66E60752A544199cfAC3D", "decimals": 6},
    {"symbol": "KUBI", "address": "0x1291Be112d480055DaFd8a610b7d1e203891C274", "decimals": 18},
    {"symbol": "KCARD", "address": "0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575", "decimals": 6},
    {"symbol": "KORE", "address": "0x82e01223d51Eb87e16A03E24687EDF0F294da6f1", "decimals": 18},
    {"symbol": "KSILVER", "address": "0x7969c5eD335650692Bc04293B07F5BF2e7A673C0", "decimals": 8},
    {"symbol": "KSOV", "address": "0xc351628EB244ec633d5f21fBD6621e1a683B1181", "decimals": 18},
    {"symbol": "KMIRROR", "address": "0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc", "decimals": 6},
    {"symbol": "KDAO", "address": "0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07", "decimals": 18},
    {"symbol": "wKBTC", "address": "0x922D6956C99E12DFeB3224DEA977D0939758A1Fe", "decimals": 8},
    {"symbol": "KGOLD", "address": "0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d", "decimals": 8},
    {"symbol": "KTLOCK", "address": "0x04C89607413713Ec9775E14b954286519d836FEf", "decimals": 18},
]

ERC20_ABI = [
    {"constant": True, "inputs": [{"name": "account", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
]
MINT_ABI_SIMPLE = [
    {"inputs": [{"name": "to", "type": "address"}, {"name": "amount", "type": "uint256"}], "name": "mint", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
]
MINT_ABI_REASON = [
    {"inputs": [{"name": "to", "type": "address"}, {"name": "amount", "type": "uint256"}, {"name": "reason", "type": "string"}], "name": "mint", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_raw(amount_whole: int, decimals: int) -> int:
    return int(Decimal(amount_whole) * (Decimal(10) ** decimals))


def to_whole(raw: int, decimals: int) -> Decimal:
    return Decimal(raw) / (Decimal(10) ** decimals)


def must_confirm() -> None:
    user_input = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    if user_input != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch. Expected '{CONFIRMATION_PHRASE}', got '{user_input}'"
        )


def main() -> int:
    must_confirm()

    rpc_url = os.environ.get("KORECHAIN_RPC_URL", "https://rpc.korenet.cloud")
    pk = os.environ.get("ETHEREUM_PRIVATE_KEY") or os.environ.get("KORENET_HOT_WALLET_KEY")
    if not pk or "__REPLACE" in pk:
        raise RuntimeError("Private key not configured in ETHEREUM_PRIVATE_KEY or KORENET_HOT_WALLET_KEY")

    recipient = Web3.to_checksum_address(
        os.environ.get("MINT_RECIPIENT", "0x5b73C48d5829F8454B4f7087535480B55EA1Fc25")
    )
    min_target = int(os.environ.get("MINT_MIN_TARGET", "10000000"))
    ideal_target = int(os.environ.get("MINT_TARGET", "1000000000"))
    target = max(min_target, ideal_target)

    token_filter_raw = os.environ.get("MINT_TOKEN_FILTER", "").strip()
    token_filter = {
        symbol.strip().upper()
        for symbol in token_filter_raw.split(",")
        if symbol.strip()
    }
    selected_tokens = [
        t for t in TOKENS if not token_filter or t["symbol"].upper() in token_filter
    ]
    if token_filter and not selected_tokens:
        raise RuntimeError(
            f"MINT_TOKEN_FILTER set but no symbols matched: {sorted(token_filter)}"
        )

    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        raise RuntimeError(f"Cannot connect to RPC: {rpc_url}")

    account = w3.eth.account.from_key(pk)
    chain_id = w3.eth.chain_id
    nonce = w3.eth.get_transaction_count(account.address)
    gas_price_env = os.environ.get("MINT_GAS_PRICE_WEI", "").strip()
    gas_price = int(gas_price_env) if gas_price_env else w3.eth.gas_price

    results = {
        "runbook": RUNBOOK_ID,
        "timestamp": now_iso(),
        "rpc": rpc_url,
        "chainId": chain_id,
        "executor": account.address,
        "recipient": recipient,
        "target": target,
        "minTarget": min_target,
        "tokenFilter": sorted(token_filter),
        "tokens": [],
    }

    print(f"Runbook: {RUNBOOK_ID}")
    print(f"Executor: {account.address}")
    print(f"Recipient: {recipient}")
    print(f"Target: {target:,}")
    print(f"Gas price (wei): {gas_price}")
    if token_filter:
        print(f"Token filter: {', '.join(sorted(token_filter))}")

    for t in selected_tokens:
        symbol = t["symbol"]
        addr = Web3.to_checksum_address(t["address"])
        decimals = int(t["decimals"])

        row = {"symbol": symbol, "address": addr, "decimals": decimals}
        try:
            token_ro = w3.eth.contract(address=addr, abi=ERC20_ABI)
            current_raw = token_ro.functions.balanceOf(recipient).call()
            current_whole = to_whole(current_raw, decimals)
            row["current"] = str(current_whole)

            target_raw = to_raw(target, decimals)
            if current_raw >= target_raw:
                row["status"] = "SKIPPED_ALREADY_AT_TARGET"
                row["minted"] = "0"
                print(f"- {symbol}: already >= target ({current_whole})")
                results["tokens"].append(row)
                continue

            delta_raw = target_raw - current_raw
            delta_whole = to_whole(delta_raw, decimals)

            sent = False
            tx_hash = None
            err_simple = None
            err_reason = None

            # Try mint(to, amount)
            try:
                c_simple = w3.eth.contract(address=addr, abi=MINT_ABI_SIMPLE)
                tx = c_simple.functions.mint(recipient, delta_raw).build_transaction({
                    "from": account.address,
                    "nonce": nonce,
                    "chainId": chain_id,
                    "gas": 500000,
                    "gasPrice": gas_price,
                })
                signed = w3.eth.account.sign_transaction(tx, pk)
                tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction).hex()
                nonce += 1
                sent = True
            except Exception as e:
                err_simple = str(e)

            # Fallback: mint(to, amount, reason)
            if not sent:
                try:
                    c_reason = w3.eth.contract(address=addr, abi=MINT_ABI_REASON)
                    tx = c_reason.functions.mint(recipient, delta_raw, RUNBOOK_ID).build_transaction({
                        "from": account.address,
                        "nonce": nonce,
                        "chainId": chain_id,
                        "gas": 700000,
                        "gasPrice": gas_price,
                    })
                    signed = w3.eth.account.sign_transaction(tx, pk)
                    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction).hex()
                    nonce += 1
                    sent = True
                except Exception as e:
                    err_reason = str(e)

            if not sent:
                row["status"] = "FAILED_NO_MINT_PATH"
                row["minted"] = "0"
                row["errorSimple"] = err_simple
                row["errorReason"] = err_reason
                print(f"- {symbol}: FAILED (no mint path)")
                results["tokens"].append(row)
                continue

            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
            ok = receipt.status == 1
            post_raw = token_ro.functions.balanceOf(recipient).call()
            post_whole = to_whole(post_raw, decimals)

            row["txHash"] = tx_hash
            row["status"] = "MINTED" if ok else "FAILED_TX_REVERTED"
            row["minted"] = str(delta_whole if ok else Decimal(0))
            row["post"] = str(post_whole)
            row["blockNumber"] = receipt.blockNumber
            row["gasUsed"] = receipt.gasUsed
            print(f"- {symbol}: {row['status']} tx={tx_hash}")

        except Exception as e:
            row["status"] = "FAILED"
            row["error"] = str(e)
            print(f"- {symbol}: FAILED {e}")

        results["tokens"].append(row)

    out = OUTPUT_DIR / f"token-mint-runbook-result-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nResult written: {out}")

    minted_count = sum(1 for r in results["tokens"] if r.get("status") == "MINTED")
    failed_count = sum(1 for r in results["tokens"] if str(r.get("status", "")).startswith("FAILED"))
    print(f"Minted: {minted_count}, Failed: {failed_count}, Total: {len(results['tokens'])}")

    return 0 if failed_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
