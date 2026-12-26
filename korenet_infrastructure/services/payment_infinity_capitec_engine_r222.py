"""PaymentInfinityCapitecEngineR222 - Capitec Bank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityCapitecEngineR222(BankInfinityEngine):
    """Capitec Bank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Capitec Bank Limited",
        bic="CABLZAJJ",
        currency="ZAR",
        corridor_vault_id="CAPITEC_RETAIL_CORRIDOR",
        ssi_ref="KORE-CAPITEC-RETAIL-ZAR-001",
        nostro_ref="NOSTRO-CAP-RETAIL-ZAR-001",
        rail_subscription="capitec-ledger-sync",
        prefund_id="PREFUND-ZAR-CAPITEC-001",
    )
