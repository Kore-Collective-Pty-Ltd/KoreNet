"""PaymentInfinityTymeBankEngineR223 - TymeBank Limited Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityTymeBankEngineR223(BankInfinityEngine):
    """TymeBank Limited Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="TymeBank Limited",
        bic="CBZAZAJJ",
        currency="ZAR",
        corridor_vault_id="CBZAZAJJ_CORRIDOR",
        ssi_ref="KORE-TYMEBANK-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-TYME-ZAR-001",
        rail_subscription="tymebank-ledger-sync",
        prefund_id="PREFUND-ZAR-TYME-001",
    )
