"""PaymentInfinityEMLEngineR302 - Ithala SOC Ltd (EML Mutual) Infinity pre-settlement engine (real readiness wiring).

Shared implementation: korenet_infrastructure.engines.bank_infinity_engine.
Evaluates liquidity / corridor / rail / nostro / prefunding against the
committed corridor vault pairing and the SA Infinity prefunding registry.
Only a live rail signal and a BANK_CONFIRMED prefunding attestation can
raise this engine to INFINITY_READY.
"""

from __future__ import annotations

from korenet_infrastructure.engines.bank_infinity_engine import (
    BankInfinityEngine,
    BankProfile,
)


class PaymentInfinityEMLEngineR302(BankInfinityEngine):
    """Ithala SOC Ltd (EML Mutual) Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Ithala SOC Ltd (EML Mutual)",
        bic="EMLMZAJJ",
        currency="ZAR",
        corridor_vault_id="EMLMZAJJ_CORRIDOR",
        ssi_ref="KORE-EML-MUTUAL-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-EML-ZAR-001",
        rail_subscription="eml-mutual-ledger-sync",
        prefund_id="PREFUND-ZAR-EML-001",
    )
