#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Treasury fund signing wallet - path evaluation and balance evidence (no secrets logged)."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import requests

CORRELATION_ID = "SOV-TREASURY-FUND-20260521"
PROCEED_CORRELATION_ID = "SOV-USDT-KRAKEN-PROCEED-20260521"
RUNBOOK_KRAKEN = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
OPERATOR_DIRECTIVE = "please action treasury funds"
CONFIRMATION_KRAKEN = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_KRAKEN}"
SIGNING_WALLET_EXPECTED = "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524"
KRAKEN_DEPOSIT = "0x365a49ce18f1aea1e883c8b50695589211055787"
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
REQUIRED_USDT = 10000
EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE = os.getenv("KORENET_API_URL", "http://127.0.0.1:18080")

VAULTS = [
    "KORE-USDT-VAULT-20B-DEUTSCHE",
    "KORE-USDT-DB-8D00FCAF",
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def on_chain_balances() -> dict:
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
    derived = account.address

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

    def bal(addr: str) -> dict:
        checksum = Web3.to_checksum_address(addr)
        usdt_raw = usdt.functions.balanceOf(checksum).call()
        eth_wei = w3.eth.get_balance(checksum)
        return {
            "address": checksum,
            "usdtBalance": usdt_raw / 1_000_000,
            "ethBalance": float(w3.from_wei(eth_wei, "ether")),
            "fundedFor10kUsdt": (usdt_raw / 1_000_000) >= REQUIRED_USDT,
        }

    return {
        "signingKeyDerivedAddress": derived,
        "expectedSigningWallet": SIGNING_WALLET_EXPECTED,
        "addressMatch": derived.lower() == SIGNING_WALLET_EXPECTED.lower(),
        "signingWallet": bal(SIGNING_WALLET_EXPECTED),
        "krakenDeposit": bal(KRAKEN_DEPOSIT),
        "rpcConnected": w3.is_connected(),
        "checkedAt": _utcnow(),
    }


def vault_snapshot() -> list:
    out = []
    for vault_id in VAULTS:
        row = {"vaultId": vault_id, "timestamp": _utcnow()}
        for suffix in ("aggregated-balance", "paired-wallet-balances"):
            url = f"{BASE}/api/vault/{vault_id}/{suffix}"
            try:
                r = requests.get(url, timeout=45)
                row[suffix] = {"status": r.status_code, "body": r.json() if r.ok else r.text[:500]}
            except Exception as ex:
                row[suffix] = {"status": 0, "error": str(ex)}
        out.append(row)
    return out


def path_evaluation() -> dict:
    return {
        "correlationId": CORRELATION_ID,
        "operatorDirective": OPERATOR_DIRECTIVE,
        "krakenRunbookConfirmationPhrase": CONFIRMATION_KRAKEN,
        "evaluatedAt": _utcnow(),
        "paths": [
            {
                "id": "vault-transfer-usdt",
                "endpoint": "POST /api/vault/{vaultId}/transfer-usdt",
                "verdict": "REJECTED",
                "reason": "Ledger audit only; does not move on-chain USDT. Prior runs debited 20k ledger - must not triple-debit.",
            },
            {
                "id": "internal-ledger-to-web3",
                "verdict": "NOT_AVAILABLE",
                "reason": "ULL bridge does not credit signing wallet; pairedWalletBalances empty.",
            },
            {
                "id": "liquidity-bridge-prefund-signing",
                "endpoint": "POST /api/transfer/liquidity-bridge-crypto-transfer",
                "verdict": "BLOCKED_PREREQUISITE",
                "reason": "CreateDirectUsdtErc20TransferAsync debits ETHEREUM_PRIVATE_KEY wallet; needs >=10k USDT on-chain first.",
            },
            {
                "id": "ovex-withdraw-to-signing",
                "verdict": "REQUIRES_EXTERNAL_CUSTODY",
                "reason": "OVEX path documented but TransferHandler uses direct ERC20; no RB-TREASURY-FUND runbook in runbook-mcp.js.",
            },
            {
                "id": "external-mainnet-deposit",
                "verdict": "REQUIRED_FOR_SUCCESS",
                "reason": "Deposit >=10000 USDT ERC20 to signing wallet from real custody outside KoreNet ledger.",
            },
        ],
        "treasuryFundRunbookRegistered": False,
    }


def main() -> int:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    on_chain = on_chain_balances()
    funded = on_chain["signingWallet"]["fundedFor10kUsdt"]

    report = {
        "correlationId": CORRELATION_ID,
        "proceedCorrelationId": PROCEED_CORRELATION_ID,
        "executedAt": _utcnow(),
        "operatorDirective": OPERATOR_DIRECTIVE,
        "confirmationPhraseDocumented": CONFIRMATION_KRAKEN,
        "pathEvaluation": path_evaluation(),
        "vaultSnapshots": vault_snapshot(),
        "onChainBefore": on_chain,
        "onChainAfter": on_chain,
        "fundingExecuted": False,
        "txHash": None,
        "fundingOutcome": "ALREADY_FUNDED" if funded else "NOT_EXECUTED_NO_ONCHAIN_SOURCE",
    }

    with open(os.path.join(EVIDENCE_DIR, "treasury_fund_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(EVIDENCE_DIR, "path_evaluation.json"), "w", encoding="utf-8") as f:
        json.dump(report["pathEvaluation"], f, indent=2)
    with open(os.path.join(EVIDENCE_DIR, "signing_wallet_balance_before.json"), "w", encoding="utf-8") as f:
        json.dump(on_chain, f, indent=2)
    with open(os.path.join(EVIDENCE_DIR, "signing_wallet_balance_after.json"), "w", encoding="utf-8") as f:
        json.dump(on_chain, f, indent=2)

    print(json.dumps(
        {
            "correlationId": CORRELATION_ID,
            "fundingOutcome": report["fundingOutcome"],
            "signingWalletUsdt": on_chain["signingWallet"]["usdtBalance"],
            "fundedFor10k": funded,
        },
        indent=2,
    ))
    return 0 if funded else 2


if __name__ == "__main__":
    sys.exit(main())
