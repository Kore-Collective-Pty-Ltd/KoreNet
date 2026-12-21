# -*- coding: utf-8 -*-
"""Load sovereign activated corridor vault pairing definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.bic_remediation import remediate_bic, remediate_vault_id
from korenet_infrastructure.sovereign.emergency_payroll_config import _parse_minimal_yaml


@dataclass
class CorridorRecord:
    swift: str
    bank: str
    vault_id: str
    currency: str
    account_ref: str
    kore_id: str = ""
    nostro_ref: str = ""
    ssi_ref: str = ""
    liquidity_pool_id: str = ""
    bank_pairing_id: str = ""
    treasury_account_id: str = ""
    section: str = ""
    source_path: str = ""
    stub_status: str = ""

    @property
    def canonical_swift(self) -> str:
        return remediate_bic(self.swift)

    @property
    def canonical_vault_id(self) -> str:
        return remediate_vault_id(self.vault_id)


def _load_yaml(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except ImportError:
        return _parse_minimal_yaml(text)


def _entry_from_raw(raw: Dict[str, Any], section: str, path: Path) -> CorridorRecord:
    swift = remediate_bic(str(raw.get("swift", "")))
    vault_id = remediate_vault_id(str(raw.get("vault_id", "")))
    kore_id = str(raw.get("kore_id", ""))
    if kore_id and any(k in kore_id for k in ("AABORAZJ", "TABORAZJ", "EABORAED")):
        kore_id = remediate_vault_id(kore_id)
    pool = str(raw.get("liquidity_pool_id", ""))
    if pool:
        pool = remediate_vault_id(pool)
    pairing = str(raw.get("bank_pairing_id", ""))
    if pairing:
        pairing = remediate_vault_id(pairing)
    return CorridorRecord(
        swift=swift,
        bank=str(raw.get("bank", "")),
        vault_id=vault_id,
        currency=str(raw.get("currency", "")),
        account_ref=str(raw.get("account_ref", "")).strip(),
        kore_id=kore_id,
        nostro_ref=str(raw.get("nostro_ref", "")),
        ssi_ref=str(raw.get("ssi_ref", "")),
        liquidity_pool_id=pool,
        bank_pairing_id=pairing,
        treasury_account_id=str(raw.get("treasury_account_id", "")),
        section=section,
        source_path=str(path),
    )


def load_corridor_records(pairing_path: Path) -> List[CorridorRecord]:
    data = _load_yaml(pairing_path)
    records: List[CorridorRecord] = []
    for section in ("hubVault",):
        hub = data.get(section) or data.get("hub_vault")
        if isinstance(hub, dict) and hub.get("bic"):
            records.append(
                CorridorRecord(
                    swift=remediate_bic(str(hub.get("bic", ""))),
                    bank="FNB Payroll Hub",
                    vault_id=str(hub.get("vault_id", "")),
                    currency=str(hub.get("currency", "ZAR")),
                    account_ref=str(hub.get("account_ref", "")).strip(),
                    section=section,
                    source_path=str(pairing_path),
                )
            )
    for key in ("primaryCorridors", "nostroCorridors"):
        for raw in data.get(key) or []:
            if isinstance(raw, dict):
                records.append(_entry_from_raw(raw, key, pairing_path))
    return records


def corridors_by_swift(records: List[CorridorRecord]) -> Dict[str, CorridorRecord]:
    merged: Dict[str, CorridorRecord] = {}
    for rec in records:
        key = rec.canonical_swift
        if not key:
            continue
        if key not in merged or (not merged[key].account_ref and rec.account_ref):
            merged[key] = rec
    return merged
