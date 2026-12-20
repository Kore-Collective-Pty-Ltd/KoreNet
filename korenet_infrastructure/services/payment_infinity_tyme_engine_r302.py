"""PaymentInfinityTymeEngineR302 - deprecated duplicate of the canonical TymeBank Limited Infinity engine.

Reclassified as an alias of PaymentInfinityTymeBankEngineR223: the r302 generator emitted a second
scaffold for a bank already covered by the canonical engine. Kept for
import compatibility; evaluates identical readiness.
"""

from __future__ import annotations

from korenet_infrastructure.services.payment_infinity_tyme_engine_r223 import (
    PaymentInfinityTymeBankEngineR223,
)


class PaymentInfinityTymeEngineR302(PaymentInfinityTymeBankEngineR223):
    """Alias of PaymentInfinityTymeBankEngineR223 — same bank, same readiness wiring."""

    alias_of = "PaymentInfinityTymeBankEngineR223"
