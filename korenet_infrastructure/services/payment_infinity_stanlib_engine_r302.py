"""PaymentInfinityStanlibEngineR302 - STANLIB Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityStanlibEngineR302(BankInfinityEngine):
    """STANLIB Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="STANLIB",
        bic="SLIBZAJJ",
        currency="ZAR",
        corridor_vault_id="SLIBZAJJ_CORRIDOR",
        ssi_ref="KORE-STANLIB-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-STANLIB-ZAR-001",
        rail_subscription="stanlib-ledger-sync",
        prefund_id="PREFUND-ZAR-STANLIB-001",
    )
