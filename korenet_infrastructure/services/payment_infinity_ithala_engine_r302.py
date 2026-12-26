"""PaymentInfinityIthalaEngineR302 - Ithala Development Finance Corporation Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityIthalaEngineR302(BankInfinityEngine):
    """Ithala Development Finance Corporation Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Ithala Development Finance Corporation",
        bic="ITHLZAJJ",
        currency="ZAR",
        corridor_vault_id="ITHLZAJJ_CORRIDOR",
        ssi_ref="KORE-ITHALA-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-ITHALA-ZAR-001",
        rail_subscription="ithala-ledger-sync",
        prefund_id="PREFUND-ZAR-ITHALA-001",
    )
