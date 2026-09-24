"""Shared pytest fixtures for the Autonomous Incident Commander tests.

The dev LICK key is enabled BEFORE any ``aic`` import so the module-level
settings singleton picks it up. Signal timestamps are deliberately NAIVE
(no tzinfo) and consistent so correlation-window subtraction never mixes
naive/aware datetimes.
"""

from __future__ import annotations

import os

os.environ.setdefault("AIC_LICK_ALLOW_DEV_KEY", "true")

from datetime import datetime  # noqa: E402
from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402

from aic.config import Settings  # noqa: E402
from aic.models import (  # noqa: E402
    Category,
    IncidentSignal,
    RawSeverity,
    SignalBatch,
)
from aic.security import LickSigner  # noqa: E402

_BASE_TS = datetime(2026, 7, 12, 0, 0, 0)


def _ts(offset_seconds: int) -> datetime:
    from datetime import timedelta

    return _BASE_TS + timedelta(seconds=offset_seconds)


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def financial_signals() -> SignalBatch:
    """A financial (settlement) cluster sharing a correlation id — CRITICAL."""
    corr = "corr-settlement-001"
    signals = [
        IncidentSignal(
            signal_id="SIG-SET-1",
            source="settlement-engine",
            category=Category.SETTLEMENT,
            severity=RawSeverity.HIGH,
            service="settlement-engine",
            correlation_id=corr,
            timestamp=_ts(0),
            message="settlement batch stalled",
            value_at_risk=Decimal("125000.00"),
        ),
        IncidentSignal(
            signal_id="SIG-SET-2",
            source="settlement-engine",
            category=Category.SETTLEMENT,
            severity=RawSeverity.CRITICAL,
            service="settlement-engine",
            correlation_id=corr,
            timestamp=_ts(30),
            message="reconciliation mismatch detected",
            value_at_risk=Decimal("75000.00"),
        ),
        IncidentSignal(
            signal_id="SIG-SET-3",
            source="ledger",
            category=Category.SETTLEMENT,
            severity=RawSeverity.MEDIUM,
            service="settlement-engine",
            correlation_id=corr,
            timestamp=_ts(60),
            message="ledger write retry",
            value_at_risk=Decimal("0"),
        ),
    ]
    return SignalBatch(signals=signals)


@pytest.fixture()
def infra_signals() -> SignalBatch:
    """A non-financial infrastructure cluster — MEDIUM only (SEV3)."""
    signals = [
        IncidentSignal(
            signal_id="SIG-INF-1",
            source="aks-node-pool",
            category=Category.INFRASTRUCTURE,
            severity=RawSeverity.MEDIUM,
            service="platform",
            correlation_id="corr-infra-001",
            timestamp=_ts(0),
            message="node memory pressure",
        ),
        IncidentSignal(
            signal_id="SIG-INF-2",
            source="aks-node-pool",
            category=Category.INFRASTRUCTURE,
            severity=RawSeverity.MEDIUM,
            service="platform",
            correlation_id="corr-infra-001",
            timestamp=_ts(45),
            message="pod eviction",
        ),
    ]
    return SignalBatch(signals=signals)


@pytest.fixture()
def resolved_signals() -> SignalBatch:
    """A payment cluster whose latest signal is a recovery (data.resolved)."""
    corr = "corr-payment-777"
    signals = [
        IncidentSignal(
            signal_id="SIG-PAY-1",
            source="payment-gateway",
            category=Category.PAYMENT,
            severity=RawSeverity.CRITICAL,
            service="payment-gateway",
            correlation_id=corr,
            timestamp=_ts(0),
            message="gateway timeout surge",
            value_at_risk=Decimal("42000.00"),
        ),
        IncidentSignal(
            signal_id="SIG-PAY-2",
            source="payment-gateway",
            category=Category.PAYMENT,
            severity=RawSeverity.MEDIUM,
            service="payment-gateway",
            correlation_id=corr,
            timestamp=_ts(120),
            message="gateway recovered",
            data={"resolved": True},
        ),
    ]
    return SignalBatch(signals=signals)
