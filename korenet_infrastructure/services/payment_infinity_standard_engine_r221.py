"""PaymentInfinityStandardBankEngineR221 - Standard Bank of South Africa Infinity pre-settlement engine (real readiness wiring).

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


class PaymentInfinityStandardBankEngineR221(BankInfinityEngine):
    """Standard Bank of South Africa Infinity pre-settlement engine."""

    profile = BankProfile(
        bank_name="Standard Bank of South Africa",
        bic="SBZAZAJJ",
        currency="ZAR",
        corridor_vault_id="STANDBANK_ZAR_CORRIDOR",
        ssi_ref="KORE-STD-SETTLEMENT-ZAR-001",
        nostro_ref="NOSTRO-STD-ZAR-001",
        rail_subscription="standard-bank-ledger-sync",
        prefund_id="PREFUND-ZAR-STANDARD-001",
    )
