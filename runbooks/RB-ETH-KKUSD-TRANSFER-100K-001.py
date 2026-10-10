#!/usr/bin/env python3
"""
Runbook: RB-ETH-KKUSD-TRANSFER-100K-001
======================================
Transfer kKUSD (Kore Bridged KUSD) on Ethereum mainnet via ERC-20 transfer.

Network:      Ethereum Mainnet (chainId 1)
Token:        kKUSD @ 0x144319b2c2c150DC1702086ec591c171Bcd487bB (6 decimals)
Default:      100,000 kKUSD
Source:       KoreNet Ethereum treasury hot wallet

EXECUTION GATES:
  1. PNR Preflight - state must be Armed, killSwitch must be false
  2. Operator Confirmation - exact phrase required
  3. Recipient validation - must not be token contract or null address
  4. Balance Check - source wallet must hold sufficient kKUSD + ETH for gas
  5. LICK Signature - transfer payload sealed before broadcast
  6. On-Chain Broadcast - ERC-20 transfer (skipped when dryRun=true)

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001

Parameters (KORENET_RUNBOOK_PARAMETERS JSON or CLI env):
  {
    "to_address": "0x...",
    "amount_kkusd": 100000,
    "correlationId": "optional-uuid",
    "dryRun": false
  }
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

RUNBOOK_ID = "RB-ETH-KKUSD-TRANSFER-100K-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

KKUSD_CONTRACT = "0x144319b2c2c150DC1702086ec591c171Bcd487bB"
KKUSD_DECIMALS = 6
DEFAULT_AMOUNT = Decimal("100000")
CURRENCY = "kKUSD"
NETWORK = "ethereum"
CHAIN_ID = 1
CORRIDOR = "ETHEREUM-TREASURY-KKUSD"
RAIL = "ERC20-MAINNET"

DEFAULT_TREASURY = "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524"


# Key Vault may store hex (64 chars) or base64-wrapped hex
def _normalize_private_key(raw: str) -> str:
    import base64

    raw = (raw or "").strip()
    if raw.startswith("0x") and len(raw) == 66:
        return raw
    if len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw):
        return raw
    try:
        dec = base64.b64decode(raw)
        if len(dec) == 32:
            return dec.hex()
        if len(dec) == 64:
            txt = dec.decode("ascii", errors="ignore")
            if len(txt) == 64 and all(c in "0123456789abcdefABCDEF" for c in txt):
                return txt
    except Exception:
        pass
    return raw


def _resolved_hot_wallet_key() -> str:
    candidates = [
        os.environ.get("KORENET_HOT_WALLET_KEY", ""),
        os.environ.get("OPERATOR_PRIVATE_KEY", ""),
        os.environ.get("ETHEREUM_TREASURY_PRIVATE_KEY", ""),
        os.environ.get("ETHEREUM_PRIVATE_KEY", ""),
    ]
    try:
        from eth_account import Account
    except ImportError:
        Account = None

    for raw in candidates:
        if not raw:
            continue
        normalized = _normalize_private_key(raw)
        if Account is None:
            return normalized
        try:
            Account.from_key(normalized)
            return normalized
        except Exception:
            continue
    return _normalize_private_key(candidates[0] if candidates else "")


HOT_WALLET_KEY = _resolved_hot_wallet_key()

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
LICK_KEY = os.environ.get("LICK_HMAC_KEY", "").encode()
INFURA_API_KEY = os.environ.get("INFURA_API_KEY", "")
ETH_RPC_URL = os.environ.get(
    "ETH_RPC_URL",
    f"https://mainnet.infura.io/v3/{INFURA_API_KEY}" if INFURA_API_KEY else "",
)
HOT_WALLET_KEY = (
    os.environ.get("KORENET_HOT_WALLET_KEY", "")
    or os.environ.get("OPERATOR_PRIVATE_KEY", "")
    or os.environ.get("ETHEREUM_TREASURY_PRIVATE_KEY", "")
)

ERC20_ABI = [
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
]

BLOCKED_DESTINATIONS = frozenset(
    {
        "0x0000000000000000000000000000000000000000",
        KKUSD_CONTRACT.lower(),
    }
)


class RunbookGateError(Exception):
    """Raised when a preflight gate fails."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def correlation_id() -> str:
    return str(uuid.uuid4())


def load_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError as exc:
        raise RunbookGateError(
            f"Invalid KORENET_RUNBOOK_PARAMETERS JSON: {exc}"
        ) from exc
    if not isinstance(params, dict):
        raise RunbookGateError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return params


def resolve_transfer_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    to_address = str(params.get("to_address", "")).strip()
    amount_raw = params.get("amount_kkusd", DEFAULT_AMOUNT)
    amount = Decimal(str(amount_raw))
    corr_id = str(params.get("correlationId") or correlation_id())
    # Fail-closed: broadcast only when dryRun is explicitly false.
    dry_run = params.get("dryRun") is not False
    return {
        "to_address": to_address,
        "amount": amount,
        "correlation_id": corr_id,
        "dry_run": dry_run,
    }


def lick_sign(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    if LICK_KEY:
        return hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()
    return hashlib.sha256(raw).hexdigest()


def gate_confirmation(phrase: Optional[str] = None) -> None:
    provided = (phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")).strip()
    if len(sys.argv) > 1 and not provided:
        provided = sys.argv[1].strip()
    if provided != CONFIRMATION_PHRASE:
        raise RunbookGateError(
            f"Confirmation mismatch. Expected: '{CONFIRMATION_PHRASE}' Got: '{provided}'"
        )


async def gate_pnr_preflight() -> None:
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        print("  ? PNR_PREFLIGHT_DISABLED=true - gate skipped")
        return
    if not PNR_PREFLIGHT_URL:
        raise RunbookGateError(
            "PNR_PREFLIGHT_URL not configured - fail-CLOSED. "
            "Cannot execute without PNR preflight."
        )

    import urllib.error
    import urllib.request

    headers = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get(
        "SENTINEL_BEARER", ""
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        req = urllib.request.Request(
            f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status",
            headers=headers,
            method="GET",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read())
        if data.get("killSwitchArmed"):
            raise RunbookGateError("PNR killSwitch is ARMED - execution blocked")
        state = data.get("state")
        armed = state is True or state == 1 or str(state).lower() == "armed"
        if not armed:
            raise RunbookGateError(f"PNR state={state!r} - must be Armed")
    except urllib.error.HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc

    print("  ? PNR Preflight: Armed, killSwitch=false")


def gate_recipient(to_address: str) -> None:
    if not (to_address.startswith("0x") and len(to_address) == 42):
        raise RunbookGateError(f"Invalid Ethereum address: {to_address}")
    if to_address.lower() in BLOCKED_DESTINATIONS:
        raise RunbookGateError(
            f"Destination {to_address} is blocked. "
            f"The kKUSD token contract cannot be used as a transfer recipient."
        )
    print(f"  ? Recipient: {to_address[:10]}...{to_address[-6:]} - valid wallet")


def gate_amount(amount: Decimal) -> None:
    if amount <= 0:
        raise RunbookGateError(f"amount_kkusd must be positive, got {amount}")
    print(f"  ? Amount: {amount:,.6f} {CURRENCY}")


async def gate_balance(amount: Decimal, *, dry_run: bool) -> str:
    hot_key = _resolved_hot_wallet_key()
    if dry_run or not ETH_RPC_URL or not hot_key:
        missing = []
        if not ETH_RPC_URL:
            missing.append("ETH_RPC_URL")
        if not hot_key:
            missing.append("KORENET_HOT_WALLET_KEY/OPERATOR_PRIVATE_KEY")
        if missing:
            print(f"  ? Balance check skipped - missing: {', '.join(missing)}")
        return DEFAULT_TREASURY

    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(ETH_RPC_URL))
    if not w3.is_connected():
        raise RunbookGateError("Cannot connect to Ethereum RPC")

    account = w3.eth.account.from_key(HOT_WALLET_KEY)
    token = w3.eth.contract(
        address=Web3.to_checksum_address(KKUSD_CONTRACT), abi=ERC20_ABI
    )
    balance_raw = token.functions.balanceOf(account.address).call()
    balance = Decimal(balance_raw) / Decimal(10**KKUSD_DECIMALS)
    eth_balance = w3.eth.get_balance(account.address)

    print(f"  Source wallet: {account.address}")
    print(f"  kKUSD balance: {balance:,.6f}")
    print(f"  ETH balance:   {eth_balance / 10**18:.6f}")

    amount_raw = int(amount * Decimal(10**KKUSD_DECIMALS))
    if balance_raw < amount_raw:
        raise RunbookGateError(
            f"Insufficient kKUSD: {balance:,.6f} < {amount:,.6f} required"
        )
    if eth_balance < 50_000 * w3.eth.gas_price:
        raise RunbookGateError("Insufficient ETH for gas on source wallet")

    return account.address


def build_transfer_payload(
    *,
    corr_id: str,
    to_address: str,
    amount: Decimal,
    source_wallet: str,
    dry_run: bool,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "runbook_id": RUNBOOK_ID,
        "correlation_id": corr_id,
        "timestamp": now_iso(),
        "amount": str(amount),
        "currency": CURRENCY,
        "network": NETWORK,
        "chain_id": CHAIN_ID,
        "token_contract": KKUSD_CONTRACT,
        "destination": to_address,
        "source_wallet": source_wallet,
        "corridor": CORRIDOR,
        "rail": RAIL,
        "dry_run": dry_run,
    }
    payload["lick_signature"] = lick_sign(payload)
    return payload


async def execute_transfer(
    *,
    corr_id: str,
    to_address: str,
    amount: Decimal,
    source_wallet: str,
    dry_run: bool,
) -> Dict[str, Any]:
    payload = build_transfer_payload(
        corr_id=corr_id,
        to_address=to_address,
        amount=amount,
        source_wallet=source_wallet,
        dry_run=dry_run,
    )

    if dry_run:
        payload["status"] = "DRY_RUN"
        print("  ? Dry run - no on-chain broadcast")
        return payload

    hot_key = _resolved_hot_wallet_key()
    if not ETH_RPC_URL or not hot_key:
        missing = []
        if not ETH_RPC_URL:
            missing.append("ETH_RPC_URL")
        if not hot_key:
            missing.append("KORENET_HOT_WALLET_KEY/OPERATOR_PRIVATE_KEY")
        raise RunbookGateError(f"Cannot broadcast - missing: {', '.join(missing)}")

    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(ETH_RPC_URL))
    account = w3.eth.account.from_key(HOT_WALLET_KEY)
    token = w3.eth.contract(
        address=Web3.to_checksum_address(KKUSD_CONTRACT), abi=ERC20_ABI
    )

    amount_raw = int(amount * Decimal(10**KKUSD_DECIMALS))
    dest = Web3.to_checksum_address(to_address)
    nonce = w3.eth.get_transaction_count(account.address)
    tx = token.functions.transfer(dest, amount_raw).build_transaction(
        {
            "from": account.address,
            "nonce": nonce,
            "gas": 120_000,
            "gasPrice": w3.eth.gas_price,
            "chainId": CHAIN_ID,
        }
    )
    signed = w3.eth.account.sign_transaction(tx, HOT_WALLET_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    tx_hash_hex = tx_hash.hex()

    print(f"  ? ON-CHAIN BROADCAST: {tx_hash_hex}")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    print(f"  ? Confirmed in block {receipt['blockNumber']}")
    print(f"  ? Gas used: {receipt['gasUsed']}")
    print(f"  ? Status: {'SUCCESS' if receipt['status'] == 1 else 'FAILED'}")

    payload["onchain_tx_hash"] = tx_hash_hex
    payload["block_number"] = receipt["blockNumber"]
    payload["onchain_status"] = "CONFIRMED" if receipt["status"] == 1 else "FAILED"
    payload["status"] = "EXECUTED_ONCHAIN" if receipt["status"] == 1 else "FAILED"
    return payload


def build_readiness_summary(corr_id: str, *, dry_run: bool = True) -> Dict[str, Any]:
    return {
        "status": "READY",
        "correlationId": corr_id,
        "dryRun": dry_run,
        "runbookId": RUNBOOK_ID,
        "tokenContract": KKUSD_CONTRACT,
        "defaultAmount": str(DEFAULT_AMOUNT),
        "currency": CURRENCY,
        "network": NETWORK,
        "timestamp": now_iso(),
    }


async def run(phrase: Optional[str] = None) -> Dict[str, Any]:
    params = load_parameters()
    fields = resolve_transfer_fields(params)
    corr_id = fields["correlation_id"]
    to_address = fields["to_address"]
    amount = fields["amount"]
    dry_run = fields["dry_run"]

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" Transfer {amount:,.6f} {CURRENCY} ? {to_address or '<missing>'}")
    print(f" Corridor: {CORRIDOR} | Rail: {RAIL}")
    print(f" CorrelationId: {corr_id}")
    print(f" Dry run: {dry_run}")
    print(f" Timestamp: {now_iso()}")
    print("=" * 70)

    print("\n[Gate 1/4] PNR Preflight...")
    await gate_pnr_preflight()

    print("\n[Gate 2/4] Operator Confirmation...")
    gate_confirmation(phrase)

    print("\n[Gate 3/4] Recipient + Amount...")
    if not to_address:
        raise RunbookGateError("to_address is required in KORENET_RUNBOOK_PARAMETERS")
    gate_recipient(to_address)
    gate_amount(amount)

    print("\n[Gate 4/4] Balance Check...")
    source_wallet = await gate_balance(amount, dry_run=dry_run)

    print("\n[EXECUTE] Submitting transfer...")
    result = await execute_transfer(
        corr_id=corr_id,
        to_address=to_address,
        amount=amount,
        source_wallet=source_wallet,
        dry_run=dry_run,
    )

    print(f"\n{'=' * 70}")
    print(" EXECUTION RESULT")
    print(f"{'=' * 70}")
    print(json.dumps(result, indent=2, default=str))
    print(f"{'=' * 70}")
    return result


def main() -> int:
    try:
        asyncio.run(run())
        return 0
    except RunbookGateError as exc:
        print(f"REFUSED: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
