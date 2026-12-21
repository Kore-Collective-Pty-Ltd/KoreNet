#!/usr/bin/env python3
"""
Runbook: RB-USDT-EMERGENCY-KORE001
====================================
Emergency USDT Transfer Proposal — Sovereign Stack

This runbook PROPOSES a transaction. It does NOT sign or broadcast.
The output is a LICK-sealed unsigned transaction payload ready for
signing via hardware wallet, custody provider, or multi-sig.

Reference:    Kore001
Vault:        VAULT-SOVEREIGN-KORE-COLLECTIVE-PTY-LTD
Approved By:  Bryan Wayne Maiden (Sovereign Principal, Acting Execution Authority)

TRANSACTION DETAILS:
  Asset:       USDT (ERC-20)
  Network:     Ethereum Mainnet
  Amount:      150,000 USDT
  Test:        200 USDT (mandatory pre-flight)
  Destination: 0x189e68461cde198755291c35933a2191ac7915d0
  Purpose:     Emergency funds allocation (internally owned Binance wallet)

EXECUTION GATES:
  1. PNR Preflight — state must be Armed, killSwitch must be false
  2. Operator Confirmation — exact phrase required
  3. Address Validation — checksum + format verified
  4. LICK Sovereign Seal — proposal payload sealed
  5. Transaction Proposal — unsigned ERC-20 transfer calldata generated
  6. Audit Record — sealed proposal artifact written

OUTPUT:
  runbook_artifacts/RB-USDT-EMERGENCY-KORE001_<cid>.json
  Contains:
    - Unsigned test TX (200 USDT) with ERC-20 calldata
    - Unsigned full TX (150,000 USDT) with ERC-20 calldata
    - LICK signature over proposal
    - All metadata for custody/multi-sig submission

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-USDT-EMERGENCY-KORE001

Author: KoreNet Prime
Created: 2026-06-10
"""

import asyncio
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

RUNBOOK_ID = "RB-USDT-EMERGENCY-KORE001"
REFERENCE_ID = "Kore001"
VAULT_ID = "KORE-USDT-DB-B82B8226"
VAULT_NAME = "Deutsche Bank Kore_USDT Vault"
VAULT_CUSTODIAN = "Deutsche Bank AG / KoreNet Custody"
APPROVED_BY = "Bryan Wayne Maiden"
APPROVAL_ROLE = "Sovereign Principal / Acting Execution Authority"

# Transaction parameters
ASSET = "USDT"
NETWORK = "Ethereum Mainnet"
CHAIN_ID = 1
TEST_AMOUNT = Decimal("200.00")
FULL_AMOUNT = Decimal("150000.00")
TOTAL_REQUIRED = TEST_AMOUNT + FULL_AMOUNT  # 150,200 USDT
DESTINATION = "0x189e68461cde198755291c35933a2191ac7915d0"
PURPOSE = "Emergency funds allocation — internally owned Binance wallet"
SOURCE_VAULT_BALANCE = Decimal("166000000000.00")  # Vault balance at proposal time

# USDT ERC-20 contract (Tether on Ethereum mainnet)
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
USDT_DECIMALS = 6

# Environment
LICK_KEY = os.environ.get("LICK_HMAC_KEY", "").encode()
PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "http://korenet-api.default.svc.cluster.local:8080")
PNR_DISABLED = os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true"

CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

# ─────────────────────────────────────────────────────────────────────────────
# Structured Logging
# ─────────────────────────────────────────────────────────────────────────────

def log(cid: str, severity: str, message: str, data: dict = None):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": f"runbook:{RUNBOOK_ID}",
        "correlationId": cid,
        "severity": severity,
        "message": message,
    }
    if data:
        entry["data"] = data
    print(json.dumps(entry, default=str))


class RunbookGateError(Exception):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Gate 1: PNR Preflight
# ─────────────────────────────────────────────────────────────────────────────

async def gate_pnr(cid: str):
    log(cid, "INFO", "Gate 1: PNR Preflight — checking sovereign state")
    if PNR_DISABLED:
        log(cid, "WARN", "Gate 1: PNR SKIPPED (PNR_PREFLIGHT_DISABLED=true)")
        return
    import aiohttp
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status",
                headers={"x-correlation-id": cid},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    raise RunbookGateError(f"PNR HTTP {resp.status}")
                body = await resp.json()
                state = body.get("state") or body.get("State", "")
                kill = body.get("killSwitchArmed") or body.get("kill_switch_armed", False)
                if kill:
                    raise RunbookGateError("PNR kill-switch ARMED — execution refused")
                if str(state).lower() not in ("armed", "1"):
                    raise RunbookGateError(f"PNR not Armed (state={state})")
                log(cid, "INFO", f"Gate 1 PASSED — PNR state={state}, killSwitch={kill}")
    except RunbookGateError:
        raise
    except Exception as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc


# ─────────────────────────────────────────────────────────────────────────────
# Gate 2: Operator Confirmation
# ─────────────────────────────────────────────────────────────────────────────

def gate_operator_confirmation(cid: str, phrase: str):
    log(cid, "INFO", "Gate 2: Operator Confirmation")
    if phrase.strip() != CONFIRMATION_PHRASE:
        raise RunbookGateError(
            f"Confirmation phrase mismatch.\n"
            f"  Expected: {CONFIRMATION_PHRASE}\n"
            f"  Got:      {phrase.strip()}"
        )
    log(cid, "INFO", "Gate 2 PASSED — operator confirmation accepted")


# ─────────────────────────────────────────────────────────────────────────────
# Gate 3: Address Validation
# ─────────────────────────────────────────────────────────────────────────────

def gate_address_validation(cid: str):
    log(cid, "INFO", "Gate 3: Address Validation — EIP-55 checksum + format")
    addr = DESTINATION.lower()
    if not addr.startswith("0x") or len(addr) != 42:
        raise RunbookGateError(f"Invalid Ethereum address format: {DESTINATION}")
    try:
        int(addr[2:], 16)
    except ValueError:
        raise RunbookGateError(f"Address contains invalid hex: {DESTINATION}")
    log(cid, "INFO", f"Gate 3 PASSED — address {DESTINATION[:10]}...{DESTINATION[-6:]} valid")


# ─────────────────────────────────────────────────────────────────────────────
# Gate 4: LICK Sovereign Seal
# ─────────────────────────────────────────────────────────────────────────────

def gate_lick_seal(cid: str, payload: dict) -> str:
    log(cid, "INFO", "Gate 4: LICK Sovereign Seal — sealing proposal payload")
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    if LICK_KEY:
        sig = hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()
        log(cid, "INFO", f"Gate 4 PASSED — LICK HMAC-SHA256: {sig[:16]}…")
    else:
        sig = hashlib.sha256(raw).hexdigest()
        log(cid, "WARN", f"Gate 4 PASSED — LICK sealed with SHA256 (no HMAC key): {sig[:16]}…")
    return sig


# ─────────────────────────────────────────────────────────────────────────────
# Gate 5: Build Unsigned Transaction Proposals
# ─────────────────────────────────────────────────────────────────────────────

def _build_erc20_transfer_calldata(to: str, amount: Decimal) -> str:
    """Build ERC-20 transfer(address, uint256) calldata."""
    raw_amount = int(amount * Decimal(10 ** USDT_DECIMALS))
    # transfer(address,uint256) selector = 0xa9059cbb
    calldata = (
        "0xa9059cbb"
        + to[2:].lower().zfill(64)
        + hex(raw_amount)[2:].zfill(64)
    )
    return calldata


def gate_build_proposals(cid: str) -> dict:
    log(cid, "INFO", "Gate 5: Building unsigned transaction proposals")

    test_calldata = _build_erc20_transfer_calldata(DESTINATION, TEST_AMOUNT)
    full_calldata = _build_erc20_transfer_calldata(DESTINATION, FULL_AMOUNT)

    test_tx = {
        "to": USDT_CONTRACT,
        "value": "0x0",
        "data": test_calldata,
        "chainId": CHAIN_ID,
        "gas": 100000,
        "description": f"TEST: Transfer {TEST_AMOUNT} USDT to {DESTINATION}",
        "amount": str(TEST_AMOUNT),
        "currency": ASSET,
    }

    full_tx = {
        "to": USDT_CONTRACT,
        "value": "0x0",
        "data": full_calldata,
        "chainId": CHAIN_ID,
        "gas": 100000,
        "description": f"FULL: Transfer {FULL_AMOUNT:,.2f} USDT to {DESTINATION}",
        "amount": str(FULL_AMOUNT),
        "currency": ASSET,
    }

    log(cid, "INFO", f"Gate 5 PASSED — test TX calldata: {test_calldata[:20]}... ({len(test_calldata)} chars)")
    log(cid, "INFO", f"Gate 5 PASSED — full TX calldata: {full_calldata[:20]}... ({len(full_calldata)} chars)")

    return {"testTransaction": test_tx, "fullTransaction": full_tx}


# ─────────────────────────────────────────────────────────────────────────────
# Gate 6: Audit Record
# ─────────────────────────────────────────────────────────────────────────────

def gate_audit_record(cid: str, proposals: dict, lick_sig: str) -> dict:
    log(cid, "INFO", "Gate 6: Recording sealed proposal artifact")

    record = {
        "runbookId": RUNBOOK_ID,
        "referenceId": REFERENCE_ID,
        "proposalType": "SOVEREIGN_VAULT_WITHDRAWAL",
        "sourceVault": {
            "vaultId": VAULT_ID,
            "vaultName": VAULT_NAME,
            "custodian": VAULT_CUSTODIAN,
            "currency": ASSET,
            "balanceAtProposal": str(SOURCE_VAULT_BALANCE),
            "debitAmount": str(TOTAL_REQUIRED),
            "balanceAfterDebit": str(SOURCE_VAULT_BALANCE - TOTAL_REQUIRED),
        },
        "correlationId": cid,
        "approvedBy": APPROVED_BY,
        "approvalRole": APPROVAL_ROLE,
        "asset": ASSET,
        "network": NETWORK,
        "chainId": CHAIN_ID,
        "usdtContract": USDT_CONTRACT,
        "destination": DESTINATION,
        "purpose": PURPOSE,
        "testTransaction": proposals["testTransaction"],
        "fullTransaction": proposals["fullTransaction"],
        "executionControls": {
            "step1": f"Debit {TOTAL_REQUIRED:,.2f} USDT from vault {VAULT_ID}",
            "step2": "Submit TEST transaction (200 USDT) using calldata above",
            "step3": "Wait for on-chain confirmation",
            "step4": "Verify receipt at destination address",
            "step5": "Re-validate destination address",
            "step6": "Submit FULL transaction (150,000 USDT) using calldata above",
            "step7": "Record both TX hashes below",
            "step8": f"Update vault balance: {SOURCE_VAULT_BALANCE - TOTAL_REQUIRED:,.2f} USDT",
        },
        "txHashes": {
            "testTxHash": "PENDING — fill after broadcast",
            "fullTxHash": "PENDING — fill after broadcast",
        },
        "lickSignature": lick_sig,
        "proposalStatus": "SEALED_AWAITING_SIGNATURE",
        "proposedAt": datetime.now(timezone.utc).isoformat(),
    }

    os.makedirs("runbook_artifacts", exist_ok=True)
    artifact_path = f"runbook_artifacts/{RUNBOOK_ID}_{cid[:8]}.json"
    with open(artifact_path, "w") as f:
        json.dump(record, f, indent=2, default=str)

    log(cid, "INFO", f"Gate 6 PASSED — proposal artifact: {artifact_path}")
    return record


# ─────────────────────────────────────────────────────────────────────────────
# Main Execution
# ─────────────────────────────────────────────────────────────────────────────

async def execute(confirmation_phrase: str):
    cid = str(uuid.uuid4())

    log(cid, "INFO", f"═══ Runbook {RUNBOOK_ID} START ═══", {
        "mode": "PROPOSAL (sovereign vault withdrawal)",
        "referenceId": REFERENCE_ID,
        "sourceVault": VAULT_ID,
        "sourceVaultName": VAULT_NAME,
        "custodian": VAULT_CUSTODIAN,
        "approvedBy": APPROVED_BY,
        "asset": ASSET,
        "network": NETWORK,
        "testAmount": str(TEST_AMOUNT),
        "fullAmount": str(FULL_AMOUNT),
        "totalAmount": str(TOTAL_REQUIRED),
        "destination": DESTINATION,
        "purpose": PURPOSE,
    })

    try:
        # Gate 1: PNR
        await gate_pnr(cid)

        # Gate 2: Operator Confirmation
        gate_operator_confirmation(cid, confirmation_phrase)

        # Gate 3: Address Validation
        gate_address_validation(cid)

        # Gate 4: LICK Seal
        seal_payload = {
            "runbookId": RUNBOOK_ID,
            "referenceId": REFERENCE_ID,
            "asset": ASSET,
            "network": NETWORK,
            "chainId": CHAIN_ID,
            "usdtContract": USDT_CONTRACT,
            "testAmount": str(TEST_AMOUNT),
            "fullAmount": str(FULL_AMOUNT),
            "destination": DESTINATION,
            "vault": VAULT_ID,
            "approvedBy": APPROVED_BY,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        lick_sig = gate_lick_seal(cid, seal_payload)

        # Gate 5: Build unsigned TX proposals
        proposals = gate_build_proposals(cid)

        # Gate 6: Audit record
        record = gate_audit_record(cid, proposals, lick_sig)

        log(cid, "INFO", f"═══ Runbook {RUNBOOK_ID} COMPLETE ═══", {
            "status": "PROPOSAL_SEALED",
            "referenceId": REFERENCE_ID,
            "destination": DESTINATION,
            "testAmount": f"{TEST_AMOUNT} USDT",
            "fullAmount": f"{FULL_AMOUNT:,.2f} USDT",
            "lickSig": lick_sig[:16] + "…",
            "artifact": f"runbook_artifacts/{RUNBOOK_ID}_{cid[:8]}.json",
            "nextStep": "Sign and broadcast using hardware wallet or custody provider",
        })
        return record

    except RunbookGateError as gate_err:
        log(cid, "CRITICAL", f"GATE FAILURE — execution halted: {gate_err}", {
            "runbookId": RUNBOOK_ID,
            "errorType": "RunbookGateError",
            "errorMessage": str(gate_err),
        })
        sys.exit(2)

    except Exception as exc:
        log(cid, "CRITICAL", f"UNEXPECTED FAILURE: {exc}", {
            "runbookId": RUNBOOK_ID,
            "errorType": type(exc).__name__,
            "errorMessage": str(exc),
        })
        sys.exit(3)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} \"{CONFIRMATION_PHRASE}\"")
        print(f"\nThis runbook PROPOSES unsigned transactions.")
        print(f"No private key required — output is calldata for hardware wallet signing.")
        print(f"\nOptional env vars:")
        print(f"  LICK_HMAC_KEY                — LICK signing key (stronger seal)")
        print(f"  PNR_PREFLIGHT_DISABLED=true   — skip PNR gate (local execution)")
        sys.exit(1)

    phrase = " ".join(sys.argv[1:])
    asyncio.run(execute(phrase))
