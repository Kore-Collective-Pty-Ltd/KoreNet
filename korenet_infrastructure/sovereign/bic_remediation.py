# -*- coding: utf-8 -*-
"""Canonical BIC remediation map (replaces INVALID_BIC_PATTERN ABOR substring codes)."""

from __future__ import annotations

from typing import Dict, Optional

BIC_REMEDIATION: Dict[str, str] = {
    "AABORAZJ": "AFRCZAJJ",
    "TABORAZJ": "CBZAZAJJ",
    "CABORAJJ": "CABLZAJJ",
    "CABORJHJ": "CABLZAJJ",
    "CABORPPXXX": "CABLZAJJ",
    "CABORBJJ": "CABLZAJJ",
    "AFRIZAJJ": "AFRCZAJJ",
    "AABORERZAXXX": "AFRCZAJJ",
    "AABORPPXXX": "AFRCZAJJ",
    "TYMBZAJJXXX": "CBZAZAJJ",
    "EABORAED": "EBILAEAD",
    "ABORAEAD": "EBILAEAD",
    "EABORPPXXX": "EBILAEAD",
    "GABORUMM": "GOLDUS33",
    "ABORUMM": "GTBINGLA",
    "KOABORERAAYYY": "SBZAZAJJ",
    "ABORMETROBANK": "SBZAZAJJ",
    "BABOROBB": "ABSAZAJJ",
}

VAULT_ID_REMEDIATION: Dict[str, str] = {
    "AABORAZJ": "AFRCZAJJ",
    "TABORAZJ": "CBZAZAJJ",
    "EABORAED": "EBILAEAD",
}


def remediate_bic(bic: Optional[str]) -> str:
    if not bic:
        return ""
    raw = bic.strip().upper()
    if raw in BIC_REMEDIATION:
        return BIC_REMEDIATION[raw]
    if "ABOR" in raw and len(raw) >= 8:
        base = raw[:8]
        if base in BIC_REMEDIATION:
            return BIC_REMEDIATION[base]
    return raw


def remediate_vault_id(vault_id: str) -> str:
    if not vault_id:
        return vault_id
    for old, new in VAULT_ID_REMEDIATION.items():
        if old in vault_id:
            return vault_id.replace(old, new)
    return vault_id


def is_invalid_bic_pattern(bic: str) -> bool:
    return "ABOR" in (bic or "").upper()
