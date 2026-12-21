#!/usr/bin/env python3
"""RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.

Generates the KoreChain EVM key and the native Amitis Cosmos secp256k1 key for
the OMEGA777 Barclays tokenisation/M1 vault address pair. Private material is
pushed directly to Azure Key Vault in execute mode. It is never printed,
written to the repository, or included in evidence.

DRY_RUN=true (default) generates ephemeral keys only so the binding-proposal
shape can be validated; those keys are discarded. Execute mode is engaged by
execute=true in the dispatcher parameters (or DRY_RUN=false --execute for a
local manual invocation) and requires the exact runbook confirmation phrase
plus secondary keygen confirmation. In governed executor dispatch that
confirmation is the parameter-bound keygenConfirmation value; manual local execution
may use CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eth_account import Account

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from korenet_infrastructure.cosmos_address import (  # noqa: E402
    derive_cosmos_bech32_address,
)

RUNBOOK_ID = "RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "GENERATE_BARCLAYS_TOKENISATION_ADDRESS_PAIR"
VAULT_ID = "OMEGA777-BARCGB22-TOKENISATION-M1"
WALLET_ID = "OMEGA777-BARCGB22-TOKENISATION-WALLET-001"
DEFAULT_KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net"
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        REPO / "deployments" / "sovereign_evidence",
    )
)


def emit(status: str, reason: str, **extra: Any) -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    print(
        json.dumps(
            {
                "eventType": "vault.omega777.barcgb22.tokenisation.keygen",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsNonZeroBalance": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(reason: str, **extra: Any) -> None:
    emit("FAILED", reason, **extra)
    raise SystemExit(1)


def parameters() -> dict[str, Any]:
    try:
        parsed = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail("invalid runbook parameters", error=str(exc))
    if not isinstance(parsed, dict):
        fail("runbook parameters must be an object")
    return parsed


def validate_common_gate(params: dict[str, Any]) -> None:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail("runbook id mismatch")
    allowed_parameters = {
        "vaultId",
        "execute",
        "dry_run",
        "keygenConfirmation",
        "executionIntentObject",
    }
    unsupported = sorted(set(params) - allowed_parameters)
    if unsupported:
        fail("unsupported runbook parameters", unsupported=unsupported)
    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail("executionIntentObject is required")
    if set(intent) != {"runbookId", "requestedAction"}:
        fail("execution intent shape mismatch")
    if intent.get("runbookId") != RUNBOOK_ID or intent.get("requestedAction") != REQUESTED_ACTION:
        fail("execution intent mismatch")
    if params.get("vaultId", VAULT_ID) != VAULT_ID:
        fail("vaultId mismatch", expected=VAULT_ID, actual=params.get("vaultId"))


def validate_execute_gate(params: dict[str, Any]) -> None:
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail("confirmation phrase mismatch")
    executor_confirmation = (
        params.get("keygenConfirmation")
        == "CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES"
    )
    manual_confirmation = (
        os.environ.get("CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN") == "YES"
    )
    if not (executor_confirmation or manual_confirmation):
        fail("execute requires CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES")


def push_secret(name: str, value: str) -> tuple[bool, str]:
    vault_url = (
        os.environ.get("KORESAFE_VAULT_URL")
        or os.environ.get("KORECHAIN_SIGNER_VAULT_URL")
        or DEFAULT_KEY_VAULT_URL
    )
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        client = SecretClient(
            vault_url=vault_url, credential=DefaultAzureCredential()
        )
        client.set_secret(name, value)
        return True, "PUSHED"
    except Exception as exc:  # noqa: BLE001 - secret value is never included
        return False, f"FAILED:{type(exc).__name__}"


def main() -> int:
    params = parameters()
    validate_common_gate(params)
    requested_execute = params.get("execute") is True
    if requested_execute and params.get("dry_run") is True:
        fail("conflicting execute=true and dry_run=true")
    legacy_execute = (
        os.environ.get("DRY_RUN", "true").lower() == "false"
        and "--execute" in sys.argv
    )
    execute = requested_execute or legacy_execute
    if execute:
        validate_execute_gate(params)

    korechain_key = Account.create()
    amitis_key = Account.create()
    korechain_private = bytes(korechain_key.key)
    amitis_private = bytes(amitis_key.key)

    secrets_plan = {
        "korechain": f"{WALLET_ID}-korechain",
        "amitis": f"{WALLET_ID}-amitis",
    }
    addresses = {
        "korechain": {
            "chain": "korechain-mainnet",
            "chainId": 7777,
            "standard": "EVM secp256k1",
            "address": korechain_key.address,
            "asset": "M1/KUSDv2",
            "kvSecret": secrets_plan["korechain"],
        },
        "amitis": {
            "chain": "amitis-network",
            "chainIdText": "amitis-network",
            "standard": "Cosmos SDK secp256k1 bech32",
            "hrp": "amitis",
            "nativeDenom": "uamts",
            "address": derive_cosmos_bech32_address(amitis_private, hrp="amitis"),
            "asset": "AMTS native counterleg",
            "kvSecret": secrets_plan["amitis"],
        },
    }

    push_results: dict[str, str]
    if execute:
        pushed = {
            "korechain": push_secret(secrets_plan["korechain"], korechain_private.hex()),
            "amitis": push_secret(secrets_plan["amitis"], amitis_private.hex()),
        }
        push_results = {name: result for name, (_, result) in pushed.items()}
        all_pushed = all(ok for ok, _ in pushed.values())
    else:
        push_results = {
            "korechain": "DRY-RUN ephemeral — discarded",
            "amitis": "DRY-RUN ephemeral — discarded",
        }
        all_pushed = False

    binding_status = (
        "BINDING-PROPOSAL — requires owner seal into config/vaults/omega777-barclays-tokenisation-m1-vault.yaml"
        if execute and all_pushed
        else "DRY-RUN-BINDING-SHAPE — ephemeral keys discarded"
        if not execute
        else "REFUSED — key push incomplete; do not bind partial key pair"
    )
    receipt = {
        "runbook": RUNBOOK_ID,
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "vaultId": VAULT_ID,
        "walletId": WALLET_ID,
        "keyCustody": "Azure Key Vault secrets; no key material in evidence",
        "keyPush": push_results,
        "addresses": addresses,
        "status": binding_status,
    }
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
    receipt["bindingProposalSha256"] = hashlib.sha256(canonical).hexdigest()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = EVIDENCE_DIR / (
        f"omega777-barcgb22-tokenisation-keygen-{'exec' if execute else 'dryrun'}-{stamp}.json"
    )
    output.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    emit(
        "EXECUTED" if execute and all_pushed else "DRY_RUN" if not execute else "FAILED",
        "keypair binding proposal emitted",
        evidencePath=str(output),
        keyPush=push_results,
        addresses=addresses,
        bindingStatus=binding_status,
    )
    return 0 if not execute or all_pushed else 2


if __name__ == "__main__":
    raise SystemExit(main())
