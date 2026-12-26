"""PaymentInfinityInvestecEngineR222 - Investec Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityInvestecEngineR222(BankInfinityEngine):
    """Investec Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Investec Bank Limited",
        bic="IVESZAJJ",
        currency="ZAR",
        corridor_vault_id="IVESZAJJ_CORRIDOR",
        ssi_ref="KORE-INV-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-INV-ZAR-001",
        rail_subscription="investec-ledger-sync",
        prefund_id="PREFUND-ZAR-INVESTEC-001",
    )
