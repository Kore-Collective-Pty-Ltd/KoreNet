"""PaymentInfinitySasfinEngineR301 - Sasfin Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinitySasfinEngineR301(BankInfinityEngine):
    """Sasfin Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Sasfin Bank Limited",
        bic="SASFZAJJ",
        currency="ZAR",
        corridor_vault_id="SASFZAJJ_CORRIDOR",
        ssi_ref="KORE-SASFIN-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-SASFIN-ZAR-001",
        rail_subscription="sasfin-ledger-sync",
        prefund_id="PREFUND-ZAR-SASFIN-001",
    )
