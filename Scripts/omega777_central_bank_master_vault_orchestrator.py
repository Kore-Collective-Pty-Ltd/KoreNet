#!/usr/bin/env python3
"""Omega777 Central Bank Master Vault Orchestrator.

Owner-directed orchestration for the four CSRB Sovereign Perpetual Grant
Vaults in amendment v1.27. Produces LICK-sealed vault orchestration evidence.

Truth contract: entries emitted by korenet_infrastructure.sovereign.vault_orchestrator
are evidence-level records only. They are not bank-rail settlement and do not
establish spendable bank balances.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator  # noqa: E402

OUT = REPO / "artifacts" / "csrb_allocations" / "sovereign-perpetual-grant-vaults"
EVIDENCE = OUT / "omega777-lick-evidence"

ALLOCATIONS = [
    {
        "allocationId": "ALLOC-210",
        "beneficiary": "Marine Foundation Account",
        "bankNodeId": "smbc",
        "bank": "Sumitomo Mitsui Banking Corporation",
        "bic": "SMBCJPJT",
        "amount": 45_000_000_000_000,
        "vault": "CSRB-USD-ALLOC-210",
        "wallet": "SMBCJPJT-PAIRED-ALLOC-210",
        "crossingId": "XNG-MX08XECX-44319B62",
        "settlementRef": "SETTLE-CSRB-ALLOC210-SMBC-USD45T-SPGV-20261128",
        "bankPostingId": "POST-20261128101043-534C5051",
    },
    {
        "allocationId": "ALLOC-211",
        "beneficiary": "Marine Foundation Account",
        "bankNodeId": "smbc",
        "bank": "Sumitomo Mitsui Banking Corporation",
        "bic": "SMBCJPJT",
        "amount": 45_000_000_000_000,
        "vault": "CSRB-USD-ALLOC-211",
        "wallet": "SMBCJPJT-PAIRED-ALLOC-211",
        "crossingId": "XNG-MX08XHFC-4DB26B9A",
        "settlementRef": "SETTLE-CSRB-ALLOC211-SMBC-USD45T-SPGV-20261128",
        "bankPostingId": "POST-20261128101143-1D1614AA",
    },
    {
        "allocationId": "ALLOC-212",
        "beneficiary": "Bank of Japan",
        "bankNodeId": "boj",
        "bank": "Bank of Japan",
        "bic": "BOJPJPJT",
        "amount": 100_000_000_000_000,
        "vault": "CSRB-USD-BOJ-ALLOC-212",
        "wallet": "BOJPJPJT-PAIRED-ALLOC-212",
        "crossingId": "XNG-MX08XK5D-0F66DFF6",
        "settlementRef": "SETTLE-CSRB-ALLOC212-BOJ-USD100T-SPGV-20261128",
        "bankPostingId": "POST-20261128101153-4244AA62",
    },
    {
        "allocationId": "ALLOC-213",
        "beneficiary": "Bank of Japan",
        "bankNodeId": "boj",
        "bank": "Bank of Japan",
        "bic": "BOJPJPJT",
        "amount": 100_000_000_000_000,
        "vault": "CSRB-USD-BOJ-ALLOC-213",
        "wallet": "BOJPJPJT-PAIRED-ALLOC-213",
        "crossingId": "XNG-MX08XNVN-D3CFA801",
        "settlementRef": "SETTLE-CSRB-ALLOC213-BOJ-USD100T-SPGV-20261128",
        "bankPostingId": "POST-20261128101200-513839C4",
    },
]


def main() -> int:
    os.environ.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(EVIDENCE))
    orch = VaultOrchestrator(evidence_root=EVIDENCE)
    operations = []
    for item in ALLOCATIONS:
        deposit = orch.deposit(item["vault"], item["amount"], "USD")
        settlement = orch.settle("KCSA-MASTER-VAULT-OMEGA777", item["vault"], item["amount"], "USD")
        operations.append({
            **item,
            "currency": "USD",
            "vaultState": "SEEDED_PAIRED_INITIALIZED_PEERED_SYNCED_RECORDED",
            "depositEvidence": asdict(deposit),
            "settlementEvidence": asdict(settlement),
            "externalPostingTruth": "CONNECTOR_LEDGER_ONLY where posted; bankConfirmed=false; railDispatch=NOT_DISPATCHED",
        })
    audit = orch.audit()
    result = {
        "orchestrator": "OMEGA777_CENTRAL_BANK_MASTER_VAULT_ORCHESTRATOR",
        "version": "7.7.7",
        "runAt": datetime.now(timezone.utc).isoformat(),
        "registerRef": "config/blockchain/csrb-allocation-register.v1.27-amendments.json",
        "sourceVault": "KCSA-MASTER-VAULT-OMEGA777",
        "operations": operations,
        "audit": asdict(audit),
        "truth": {
            "localNodeDeskSettled": True,
            "connectorLedgerPosted": True,
            "bankConfirmed": False,
            "railDispatched": False,
            "sourceDebitExternalPosting": "BLOCKED_INSUFFICIENT_BALANCE on STANDARDBANK-SETTLEMENT; local node-desk debit entries exist",
            "spendableFundsClaimed": False,
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "omega777-central-bank-master-vault-orchestration.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"status": "COMPLETED_RECORDED", "output": str(path), "operations": len(operations)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
