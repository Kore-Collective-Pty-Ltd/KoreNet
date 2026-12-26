"""PaymentInfinityUbankEngineR301 - Ubank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityUbankEngineR301(BankInfinityEngine):
    """Ubank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Ubank Limited",
        bic="UBANZAJJ",
        currency="ZAR",
        corridor_vault_id="UBANZAJJ_CORRIDOR",
        ssi_ref="KORE-UBANK-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-UBANK-ZAR-001",
        rail_subscription="ubank-ledger-sync",
        prefund_id="PREFUND-ZAR-UBANK-001",
    )
