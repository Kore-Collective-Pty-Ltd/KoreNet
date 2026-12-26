"""PaymentInfinityRMBEngineR302 - Rand Merchant Bank Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityRMBEngineR302(BankInfinityEngine):
    """Rand Merchant Bank Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Rand Merchant Bank",
        bic="FIRNZAJJ",
        currency="ZAR",
        corridor_vault_id="RMB_ZAR_CORRIDOR",
        ssi_ref="KORE-RMB-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-RMB-ZAR-001",
        rail_subscription="rmb-ledger-sync",
        prefund_id="PREFUND-ZAR-RMB-001",
    )
