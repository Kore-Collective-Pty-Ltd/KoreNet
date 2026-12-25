"""PaymentInfinityAfricanBankEngineR224 - African Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityAfricanBankEngineR224(BankInfinityEngine):
    """African Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="African Bank Limited",
        bic="AFRCZAJJ",
        currency="ZAR",
        corridor_vault_id="AFRCZAJJ_CORRIDOR",
        ssi_ref="KORE-AFRICAN-BANK-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-AFR-ZAR-001",
        rail_subscription="african-bank-ledger-sync",
        prefund_id="PREFUND-ZAR-AFRICAN-001",
        stub_status="PENDING_ONBOARDING",
    )
