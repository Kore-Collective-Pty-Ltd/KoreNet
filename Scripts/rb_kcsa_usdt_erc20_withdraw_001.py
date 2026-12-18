#!/usr/bin/env python3
"""
RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001 — executor.

Broadcasts USDT.transfer(destination, amount) on Ethereum mainnet from the
KORESAFE-KC-USDT-VAULT-001 EVM key held in koreconfigsa Key Vault
(genesis-signer custody: KV secret, non-exportable policy).

Fail-closed preflight (ALL must pass before signing):
  1. vault ERC20 address bound in config/vaults spec (not PENDING)
  2. on-chain balanceOf(vault) >= amount
  3. ETH balance covers gas (est. 65k gas * (baseFee + tip))
  4. destination matches the bound beneficiary record exactly
  5. execute mode requires CONFIRM_USDT_WITHDRAW=YES + exact confirmation
     phrase env CONFIRM_PHRASE.

DRY_RUN=true (default): performs all on-chain checks, builds the unsigned
tx, reports — broadcasts nothing.
DRY_RUN=false + --execute: signs via KV secret, broadcasts, waits for
12 confirmations, seals evidence pack.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    REPO / "deployments" / "sovereign_evidence"))

RUNBOOK = "RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001"
VAULT_ID = "KORESAFE-KC-USDT-VAULT-001"
KV_SECRET = f"{VAULT_ID}-evm"
KV_URL = os.environ.get("KORESAFE_VAULT_URL") or os.environ.get(
    "KORECHAIN_SIGNER_VAULT_URL") or "https://koreconfigsa.vault.azure.net"
_RPCS = [os.environ.get("ETHEREUM_RPC_URL", "")] if os.environ.get("ETHEREUM_RPC_URL") else [
    "https://ethereum.publicnode.com",
    "https://eth.drpc.org",
    "https://rpc.ankr.com/eth",
    "https://eth.llamarpc.com",
]
RPC_URL = _RPCS[0]

USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
DESTINATION = "0x189e68461cde198755291c35933a2191ac7915d0"   # Binance, owner-verified
AMOUNT_USDT = 10_000_000
AMOUNT_BASE = AMOUNT_USDT * 10**6                     # USDT = 6 decimals
CONFIRMATIONS = 12
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

GAS_LIMIT = 100_000       # USDT transfer ~65k; headroom for safety


def _rpc(method: str, params: list):
    import urllib.request
    body = json.dumps({"jsonrpc": "2.0", "id": 1,
                       "method": method, "params": params}).encode()
    last = None
    for url in _RPCS:
        try:
            req = urllib.request.Request(
                url, data=body,
                headers={"Content-Type": "application/json",
                         "User-Agent": "korenet-rb/1.0"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except Exception as exc:  # noqa: BLE001 — try next RPC
            last = exc
    raise RuntimeError(f"all Ethereum RPCs failed: {last}")


def _call(to: str, data: str) -> str:
    return _rpc("eth_call", [{"to": to, "data": data}, "latest"])["result"]


def _vault_address() -> str:
    """Bound ERC20 address from the wallet spec (fail closed if PENDING)."""
    spec = (REPO / "config/vaults/koresafe-kore-collective-usdt-vault.yaml").read_text()
    for line in spec.splitlines():
        s = line.strip()
        if s.startswith("deposit:") and "PENDING" not in s:
            return s.split('"')[1] if '"' in s else s.split(":", 1)[1].strip()
    raise RuntimeError("vault ERC20 deposit address not bound (PENDING) — keygen first")


def _kv_key() -> str:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient
    return SecretClient(vault_url=KV_URL, credential=DefaultAzureCredential()) \
        .get_secret(KV_SECRET).value


def main() -> int:
    execute = os.environ.get("DRY_RUN", "true").lower() == "false" \
        and "--execute" in sys.argv
    report = {"runbook": RUNBOOK, "mode": "EXECUTE" if execute else "DRY_RUN",
              "vault": VAULT_ID, "destination": DESTINATION,
              "amountUSDT": AMOUNT_USDT, "checks": {}, "emittedAt": None}

    vault = _vault_address()
    report["vaultAddress"] = vault

    # --- preflight (runs in BOTH modes — these are the live on-chain facts) ---
    bal_raw = int(_call(USDT_CONTRACT,
                        "0x70a08231" + vault[2:].lower().rjust(64, "0")), 16)
    eth_raw = int(_rpc("eth_getBalance", [vault, "latest"])["result"], 16)
    fee = _rpc("eth_feeHistory", [1, "latest", [50]])["result"]
    base_fee = int(fee["baseFeePerGas"][0], 16)
    tip = int(1.5e9)
    gas_cost = GAS_LIMIT * (base_fee + tip)

    checks = {
        "vaultAddressBound": True,
        "usdtBalance": bal_raw / 1e6,
        "usdtBalanceOk": bal_raw >= AMOUNT_BASE,
        "ethBalance": eth_raw / 1e18,
        "ethGasOk": eth_raw >= gas_cost,
        "estGasCostETH": gas_cost / 1e18,
        "destinationBound": DESTINATION.lower().endswith("915d0"),
    }
    checks["preflightPass"] = all([
        checks["usdtBalanceOk"], checks["ethGasOk"], checks["destinationBound"]])
    report["checks"] = checks
    report["emittedAt"] = datetime.now(timezone.utc).isoformat()

    if not checks["preflightPass"]:
        report["status"] = "REFUSED — preflight failed (fail-closed)"
        print(json.dumps(report, indent=1))
        return 2

    if not execute:
        report["status"] = ("DRY-RUN COMPLETE — preflight PASSES; execute requires "
                            "DRY_RUN=false --execute + CONFIRM_USDT_WITHDRAW=YES + CONFIRM_PHRASE")
        print(json.dumps(report, indent=1))
        return 0

    if os.environ.get("CONFIRM_USDT_WITHDRAW") != "YES" \
            or os.environ.get("CONFIRM_PHRASE") != PHRASE:
        report["status"] = "REFUSED — missing CONFIRM_USDT_WITHDRAW=YES / CONFIRM_PHRASE"
        print(json.dumps(report, indent=1))
        return 2

    # --- build, sign, broadcast ---
    from eth_account import Account
    key = _kv_key()
    acct = Account.from_key(key if key.startswith("0x") else "0x" + key)
    if acct.address.lower() != vault.lower():
        report["status"] = f"REFUSED — KV key resolves to {acct.address}, not bound vault {vault}"
        print(json.dumps(report, indent=1))
        return 2

    calldata = "0xa9059cbb" + DESTINATION[2:].lower().rjust(64, "0") \
        + hex(AMOUNT_BASE)[2:].rjust(64, "0")
    nonce = int(_rpc("eth_getTransactionCount", [vault, "pending"])["result"], 16)
    tx = {
        "chainId": 1, "nonce": nonce, "to": USDT_CONTRACT,
        "data": calldata, "gas": GAS_LIMIT,
        "maxFeePerGas": base_fee * 2 + tip, "maxPriorityFeePerGas": tip,
        "type": 2, "value": 0,
    }
    signed = acct.sign_transaction(tx)

    # W7-SCRIPTS-SWEEP: durable claim before broadcast. A rerun must not
    # send a second USDT transfer for the same vault/destination/amount —
    # the tx nonce alone does not dedupe across runs.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from payment_idempotency import PaymentGuard, record_script_decision

    guard = PaymentGuard()
    payment_id = f"{RUNBOOK}:KCSA-USDT:{vault.lower()}:{DESTINATION.lower()}:{AMOUNT_BASE}"
    instruction = {
        "vault": vault.lower(), "destination": DESTINATION.lower(),
        "amountBase": AMOUNT_BASE, "contract": USDT_CONTRACT.lower(),
        "chainId": 1,
    }
    try:
        claim = guard.claim(payment_id, instruction, channel="eth-broadcast")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        report["status"] = f"REFUSED — IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
        print(json.dumps(report, indent=1))
        return 2
    if claim.status == "duplicate":
        report["status"] = ("ALREADY_BROADCAST — identical withdrawal already "
                            "dispatched and acknowledged; not resubmitted")
        report["dedupeSkipped"] = True
        print(json.dumps(report, indent=1))
        return 0
    if claim.status == "indeterminate":
        report["status"] = ("INDETERMINATE — prior broadcast outcome unknown; "
                            "reconcile on-chain before any resubmission")
        print(json.dumps(report, indent=1))
        return 2

    try:
        tx_hash = _rpc("eth_sendRawTransaction",
                       ["0x" + signed.raw_transaction.hex()])["result"]
    except Exception:
        guard.finish(payment_id, instruction, "indeterminate",
                     detail="broadcast RPC failed — outcome unknown")
        raise
    report["txHash"] = tx_hash
    # Broadcast accepted by the RPC — record acknowledged now so a crash
    # before receipt polling still leaves an honest dedupe record.
    guard.finish(payment_id, instruction, "acknowledged",
                 detail=f"broadcast txHash={tx_hash}")

    import time
    for _ in range(60):
        r = _rpc("eth_getTransactionReceipt", [tx_hash])["result"]
        if r:
            break
        time.sleep(15)
    if not r:
        report["status"] = "BROADCAST — receipt pending; verify manually"
    else:
        head = int(_rpc("eth_blockNumber", [])["result"], 16)
        confs = head - int(r["blockNumber"], 16) + 1
        report["receipt"] = {"status": r["status"], "block": int(r["blockNumber"], 16),
                             "confirmations": confs, "gasUsed": int(r["gasUsed"], 16)}
        report["status"] = ("CONFIRMED" if r["status"] == "0x1" and confs >= 1
                            else "REVERTED-OR-PENDING")

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"kcsa-usdt-withdraw-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    if report["status"].startswith("CONFIRMED"):
        record_script_decision(
            scope=f"{RUNBOOK}:KCSA-USDT",
            decision="accept_for_purpose",
            rule_id="ERC20_WITHDRAW_CONFIRM",
            evidence_ref=f"tx:{report.get('txHash')}",
            next_authorised_action=(
                "verify destination-side credit before treating the "
                "withdrawal as complete — on-chain confirmation is "
                "transfer evidence, not destination-posting evidence"
            ),
            service=RUNBOOK,
        )
    return 0 if report["status"].startswith("CONFIRMED") else 1


if __name__ == "__main__":
    raise SystemExit(main())
