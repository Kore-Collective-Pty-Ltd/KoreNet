"""BankDeliveryFinalityProfile registry (spec §17).

One machine-readable finality contract per bank: which legs of the delivery
vector are observable, the minimum evidence authority each leg requires, and
the expected segment latencies (KORENET_INTERNAL_SLO — never fabricated bank
commitments).

Honesty rule: a profile may only declare evidence sources that exist in the
deployed estate for that bank. Where no dedicated feed exists, legs fall back
to the shared estate evidence (settlement.* / railsync.* tables populated by
the ingestor chain) and ``unavailable_evidence`` records exactly what is
missing. ``observable=False`` is the correct answer for a leg with no
authorised source — never invent one.
"""

from __future__ import annotations

import re
from typing import Dict, Mapping, Optional

from .convergence import (
    BankDeliveryFinalityProfile,
    DeliveryLeg,
    EvidenceAuthority,
    LegPolicy,
)

# The shared estate evidence channels every profile may rely on today:
#   settlement.bank_ack / settlement.settlement_confirmation
#   settlement.inward_confirmations / inward_statements(+entries)
#   settlement.posting_visibility / payment_status_view
#   payment_visibility_state / finality.payment_finality
# None of these is bank-specific; they prove legs only when populated by
# bank-originated evidence for that bank's payments.
_SHARED_NOTE = "shared estate evidence (statement/ack/visibility tables)"


def _p(
    bank_key: str,
    name: str,
    bics=(),
    jurisdiction: str = "",
    currencies=(),
    leg_policies: Optional[Mapping[DeliveryLeg, LegPolicy]] = None,
    expected: Optional[Mapping[str, int]] = None,
    unavailable=(),
    notes: str = "",
) -> BankDeliveryFinalityProfile:
    return BankDeliveryFinalityProfile(
        bank_key=bank_key,
        display_name=name,
        bics=tuple(bics),
        jurisdiction=jurisdiction,
        currencies=tuple(currencies),
        leg_policies=dict(leg_policies or {}),
        expected_segment_seconds=dict(expected or {}),
        unavailable_evidence=tuple(unavailable),
        notes=notes or _SHARED_NOTE,
    )


# --------------------------------------------------------------------------
# Registry — the named institutions from the OmegaFinal brief, plus a default.
# Every entry records what is genuinely NOT available today (per the
# 2026-10-01 canonical inventory: no bank streams a live statement/balance
# feed yet — AWAITING_BANK_INPUT is the honest state).
# --------------------------------------------------------------------------
PROFILES: Dict[str, BankDeliveryFinalityProfile] = {
    "default": _p(
        "default",
        "Unprofiled bank",
        notes="Shared estate evidence only; no bank-specific proof contract",
    ),
    "fnb": _p(
        "fnb",
        "First National Bank / FirstRand",
        bics=("FIRNZAJJ",),
        jurisdiction="ZA",
        currencies=("ZAR",),
        expected={"settlementFinal->deliveryFinal": 120},
        unavailable=(
            "account_information_api",
            "available_balance_feed",
            "webhooks",
        ),
        notes="SAMOS/RTGS + statement feed via ingestor; no AIS balance API bound",
    ),
    "standardbank": _p(
        "standardbank",
        "Standard Bank",
        bics=("SBZAZAJJ",),
        jurisdiction="ZA",
        currencies=("ZAR",),
        unavailable=(
            "account_information_api",
            "available_balance_feed",
            "h2h_confirmation",
        ),
        notes="H2H credential intake deployed; posting path unverified end-to-end",
    ),
    "absa": _p(
        "absa",
        "ABSA Bank",
        bics=("ABSAZAJJ",),
        jurisdiction="ZA",
        currencies=("ZAR",),
        unavailable=("account_information_api", "webhooks"),
    ),
    "investec": _p(
        "investec",
        "Investec Bank",
        bics=("IVESZAJJ",),
        jurisdiction="ZA",
        currencies=("ZAR", "GBP"),
        unavailable=("account_information_api", "available_balance_feed"),
    ),
    "jpmorgan": _p(
        "jpmorgan",
        "JPMorgan Chase",
        bics=("CHASUS33", "CHASGB2L"),
        jurisdiction="US",
        currencies=("USD", "EUR", "GBP"),
        unavailable=("account_information_api", "available_balance_feed"),
        notes="Dedicated sb-jpm-module-prod namespace; gpi/UETR tracking expected",
    ),
    "wellsfargo": _p(
        "wellsfargo",
        "Wells Fargo",
        bics=("WFBIUS6S", "PNBPUS3N"),
        jurisdiction="US",
        currencies=("USD",),
        unavailable=("account_information_api", "available_balance_feed"),
    ),
    "bankofamerica": _p(
        "bankofamerica",
        "Bank of America",
        bics=("BOFAUS3N", "BOFAGB22"),
        jurisdiction="US",
        currencies=("USD",),
        unavailable=("account_information_api", "available_balance_feed"),
        notes="Profile registered; no live agent/edge workload (2026-10-01 inventory)",
    ),
}

# BIC → profile key. Institution BIC8/11 prefix match.
_BIC_INDEX: Dict[str, str] = {
    bic: key for key, p in PROFILES.items() for bic in p.bics
}

_NAME_HINTS = {
    "standardbank": ("standard bank", "standardbank", "sbza"),
    "fnb": ("fnb", "first national", "firstrand", "first rand"),
    "absa": ("absa",),
    "investec": ("investec",),
    "jpmorgan": ("jpmorgan", "jpm", "chase"),
    "wellsfargo": ("wells fargo", "wellsfargo"),
    "bankofamerica": ("bank of america", "bofa", "bankofamerica"),
}


def profile_for_payment(payment: Mapping) -> BankDeliveryFinalityProfile:
    """Resolve the bank finality profile for a canonical payment.

    Resolution order: payee/receiver BIC → institution-name hints → default.
    Never returns a profile that asserts unbound evidence sources.
    """
    for key in ("payee_bic", "receiver_institution", "payer_bic"):
        bic = str(payment.get(key) or "").upper().strip()
        bic8 = bic[:8]
        if bic8 in _BIC_INDEX:
            return PROFILES[_BIC_INDEX[bic8]]
        if bic in _BIC_INDEX:
            return PROFILES[_BIC_INDEX[bic]]
    text = " ".join(
        str(payment.get(k) or "")
        for k in ("payee_name", "receiver_institution", "bank", "bank_name")
    ).lower()
    for key, hints in _NAME_HINTS.items():
        if any(h in text for h in hints):
            return PROFILES[key]
    return PROFILES["default"]


def profile_for_bank(bank_key: str) -> BankDeliveryFinalityProfile:
    """Registry lookup by bank key/slug (e.g. 'fnb', 'wells-fargo')."""
    norm = re.sub(r"[^a-z0-9]", "", str(bank_key).lower())
    if norm in PROFILES:
        return PROFILES[norm]
    for key in PROFILES:
        if re.sub(r"[^a-z0-9]", "", key) == norm:
            return PROFILES[key]
    return PROFILES["default"]
