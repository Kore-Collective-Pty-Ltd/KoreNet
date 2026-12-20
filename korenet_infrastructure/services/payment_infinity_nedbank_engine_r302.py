"""PaymentInfinityNedbankEngineR302 - deprecated duplicate of the canonical Nedbank Limited Infinity engine.

Reclassified as an alias of PaymentInfinityNedbankEngineR222: the r302 generator emitted a second
scaffold for a bank already covered by the canonical engine. Kept for
import compatibility; evaluates identical readiness.
"""

from __future__ import annotations

from korenet_infrastructure.services.payment_infinity_ned_engine_r222 import (
    PaymentInfinityNedbankEngineR222,
)


class PaymentInfinityNedbankEngineR302(PaymentInfinityNedbankEngineR222):
    """Alias of PaymentInfinityNedbankEngineR222 — same bank, same readiness wiring."""

    alias_of = "PaymentInfinityNedbankEngineR222"
