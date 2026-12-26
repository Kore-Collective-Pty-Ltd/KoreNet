"""PaymentInfinityGrindrodEngineR301 - Grindrod Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityGrindrodEngineR301(BankInfinityEngine):
    """Grindrod Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Grindrod Bank Limited",
        bic="GRIDZAJJ",
        currency="ZAR",
        corridor_vault_id="GRIDZAJJ_CORRIDOR",
        ssi_ref="KORE-GRINDROD-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-GRINDROD-ZAR-001",
        rail_subscription="grindrod-ledger-sync",
        prefund_id="PREFUND-ZAR-GRINDROD-001",
    )
