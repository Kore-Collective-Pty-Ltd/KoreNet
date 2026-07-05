"""Shared bank-profile headers for bank-issued TXT documents."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from datetime import datetime, timezone
from typing import Optional

from korenet_infrastructure.services.bank_brand_profiles import (
    BankIssuerProfile,
    INVESTEC,
    resolve_bank_profile,
)


def resolve_issuer(bank_brand: Optional[str]) -> BankIssuerProfile:
    if not bank_brand:
        return INVESTEC
    return resolve_bank_profile(bank_brand)


def issuer_header_block(
    profile: BankIssuerProfile,
    title: str,
    *,
    doc_type: str = "",
    extra_lines: Optional[list[str]] = None,
) -> str:
    now = datetime.now(timezone.utc)
    lines = [
        "=" * 80,
        f"{profile.legal_name.upper()} - {title}",
        "Bank-Issued Official Document",
        "=" * 80,
    ]
    if doc_type:
        lines.append(f"Document Type:        {doc_type}")
    lines.extend(
        [
            f"Issuing Bank:         {profile.display_name}",
            f"BIC:                  {profile.bic}",
            f"Branch Code:          {profile.branch}",
            f"Date/Time Generated:  {now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            "=" * 80,
        ]
    )
    if extra_lines:
        lines.extend(extra_lines)
    return "\n".join(lines)


def issuer_footer_block(profile: BankIssuerProfile, *, seal_line: str = "") -> str:
    lines = [
        "=" * 80,
        f"{profile.legal_name} | Reg No. {profile.registration_number}",
    ]
    if profile.footer_line:
        lines.append(profile.footer_line)
    if seal_line:
        lines.append(seal_line)
    lines.append("=" * 80)
    return "\n".join(lines)
