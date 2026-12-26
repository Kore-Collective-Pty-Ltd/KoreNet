"""PaymentInfinityAbsaEngineR221 - Absa Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityAbsaEngineR221(BankInfinityEngine):
    """Absa Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Absa Bank Limited",
        bic="ABSAZAJJ",
        currency="ZAR",
        corridor_vault_id="ABSAZAJJ_CORRIDOR",
        ssi_ref="KORE-ABSA-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-ABSA-ZAR-001",
        rail_subscription="absa-ledger-sync",
        prefund_id="PREFUND-ZAR-ABSA-001",
    )
