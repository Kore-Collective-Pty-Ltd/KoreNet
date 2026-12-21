#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Promote nostro corridors, add global multi-currency YAML, extend primaryCorridors."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.global_corridor_bank_registry import (  # noqa: E402
    GLOBAL_CORRIDOR_BANKS,
    HUB_BIC,
    HUB_VAULT,
    GlobalCorridorBankSpec,
)
from korenet_infrastructure.sovereign.sealed_bank_registry import (  # noqa: E402
    PAIRING_PATH,
    _load_pairing_yaml,
)

VAULTS_DIR = REPO_ROOT / "config" / "vaults"


def _write_multi_currency_yaml(bank: GlobalCorridorBankSpec) -> Path:
    rel = f"config/vaults/{bank.slug}-multi-currency-corridors.yaml"
    path = REPO_ROOT / rel
    corridors_yaml: List[Dict[str, Any]] = []
    for c in bank.corridors:
        ccy = c.currency.upper()
        vid = bank.vault_id(ccy)
        corridors_yaml.append(
            {
                "currency": ccy,
                "vault_id": vid,
                "account_ref": c.account_ref,
                "treasury_account_id": f"SOV-{bank.swift}-{ccy}-TREASURY",
                "settlement_account_id": f"SOV-{bank.swift}-{ccy}-SETTLEMENT",
                "nostro_account_id": f"SOV-{bank.swift}-{ccy}-{c.account_ref}",
                "vostro_account_id": f"SOV-{bank.swift}-{ccy}-VOSTRO",
                "liquidity_pool_id": f"POOL-{bank.swift}-{ccy}"
                if len(bank.corridors) > 1
                else f"POOL-{bank.swift}",
                "bank_pairing_id": f"PAIR-{bank.swift}-{ccy}"
                if len(bank.corridors) > 1
                else f"PAIR-{bank.swift}",
                "rtgs": c.rtgs,
                "state": "ACTIVE",
                "peer_edge_id": bank.edge_node_id,
            }
        )
    doc = {
        "version": "1.0.0",
        "pairingId": f"PAIR-{bank.swift}-MULTI",
        "bic": bank.swift,
        "bank": bank.bank_name,
        "jurisdictionLabel": bank.jurisdiction,
        "edgeNodeId": bank.edge_node_id,
        "azureRegion": bank.azure_region,
        "hubVaultId": HUB_VAULT,
        "hubBic": HUB_BIC,
        "vaultPairingConfig": bank.vault_pairing_config
        or f"config/vaults/{bank.slug}-treasury-vault-pairing.yaml",
        "corridors": corridors_yaml,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import yaml  # type: ignore

        path.write_text(yaml.dump(doc, default_flow_style=False, sort_keys=False), encoding="utf-8")
    except ImportError:
        path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def _primary_entry_from_global(bank: GlobalCorridorBankSpec) -> Dict[str, Any]:
    primary = bank.corridors[0]
    ccy = primary.currency.upper()
    mc_rel = f"config/vaults/{bank.slug}-multi-currency-corridors.yaml"
    return {
        "swift": bank.swift,
        "bank": bank.bank_name,
        "vault_id": bank.vault_id(ccy) if len(bank.corridors) > 1 else f"{bank.swift}_CORRIDOR",
        "currency": ccy,
        "account_ref": primary.account_ref,
        "treasury_account_id": f"SOV-{bank.swift}-{ccy}-TREASURY",
        "ssi_ref": f"KORE-{bank.slug.upper().replace('-', '')}-SETTLEMENT-{ccy}-001",
        "nostro_ref": f"NOSTRO-{bank.slug.upper().replace('-', '')}-{ccy}-001",
        "liquidity_pool_id": f"POOL-{bank.swift}",
        "bank_pairing_id": f"PAIR-{bank.swift}",
        "state": "ACTIVE",
        "edge_node_id": bank.edge_node_id,
        "hub_vault_id": HUB_VAULT,
        "multi_currency_config": mc_rel,
        "sovereign_seal": True,
        "sovereign_override": True,
    }


def _promote_nostro_entries(data: Dict[str, Any]) -> int:
    primary: List[Dict[str, Any]] = list(data.get("primaryCorridors") or [])
    seen = {str(c.get("swift", "")).upper() for c in primary}
    added = 0
    for nostro in data.get("nostroCorridors") or []:
        if not isinstance(nostro, dict):
            continue
        swift = str(nostro.get("swift", "")).upper()
        acct = str(nostro.get("account_ref", "")).strip()
        if not swift or swift in seen or not acct:
            continue
        entry = {
            k: v
            for k, v in nostro.items()
            if k not in ("kore_id", "stub_status")
        }
        entry["sovereign_seal"] = True
        entry["sovereign_override"] = True
        entry["state"] = entry.get("state", "ACTIVE")
        entry["hub_vault_id"] = HUB_VAULT
        if not entry.get("bank"):
            entry["bank"] = swift
        primary.append(entry)
        seen.add(swift)
        added += 1
    data["primaryCorridors"] = primary
    return added


def expand_pairing_yaml() -> Dict[str, Any]:
    data = _load_pairing_yaml()
    promoted = _promote_nostro_entries(data)
    primary: List[Dict[str, Any]] = list(data.get("primaryCorridors") or [])
    seen = {str(c.get("swift", "")).upper() for c in primary}
    global_added = 0
    mc_written: List[str] = []
    for bank in GLOBAL_CORRIDOR_BANKS:
        _write_multi_currency_yaml(bank)
        mc_written.append(bank.slug)
        if bank.swift.upper() in seen:
            for entry in primary:
                if str(entry.get("swift", "")).upper() == bank.swift.upper():
                    entry["multi_currency_config"] = (
                        f"config/vaults/{bank.slug}-multi-currency-corridors.yaml"
                    )
                    entry["edge_node_id"] = bank.edge_node_id
                    entry["sovereign_seal"] = True
                    entry["sovereign_override"] = True
            continue
        primary.append(_primary_entry_from_global(bank))
        seen.add(bank.swift.upper())
        global_added += 1
    data["primaryCorridors"] = primary
    try:
        import yaml  # type: ignore

        PAIRING_PATH.write_text(
            yaml.dump(data, default_flow_style=False, sort_keys=False), encoding="utf-8"
        )
    except ImportError as exc:
        raise SystemExit(f"PyYAML required to write pairing file: {exc}") from exc
    return {
        "promotedFromNostro": promoted,
        "globalBanksAdded": global_added,
        "multiCurrencyFiles": mc_written,
        "primaryCorridorCount": len(primary),
        "uniqueSwifts": len(seen),
    }


def main() -> int:
    report = expand_pairing_yaml()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
