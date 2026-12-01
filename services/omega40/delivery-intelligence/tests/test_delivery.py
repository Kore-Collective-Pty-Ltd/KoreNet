"""Engine + security tests for Delivery Intelligence."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

os.environ.setdefault("DELIVERY_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("DELIVERY_AUTH_ENFORCE", "false")

from delivery.config import Settings  # noqa: E402
from delivery.delivery import score_shipment  # noqa: E402
from delivery.engine import DeliveryEngine  # noqa: E402
from delivery.models import DeliverySnapshot, Shipment  # noqa: E402
from delivery.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def engine(settings: Settings, signer: LickSigner) -> DeliveryEngine:
    return DeliveryEngine(settings, signer)


def _shipment(**kw) -> Shipment:
    base = {
        "shipmentId": "ship-1",
        "service": "payments",
        "namespace": "default",
        "status": "DELIVERED",
        "carrier": "kubernetes",
        "destination": "prod",
    }
    base.update(kw)
    return Shipment.model_validate(base)


def test_delivered_on_time_healthy(settings: Settings) -> None:
    now = datetime.now(timezone.utc)
    s = _shipment(
        shippedAt=(now - timedelta(hours=10)).isoformat(),
        deliveredAt=(now - timedelta(hours=2)).isoformat(),
    )
    scored = score_shipment(s, settings)
    assert scored.status.value == "HEALTHY"
    assert scored.on_time is True
    assert scored.sla_assessable is True
    assert scored.score == Decimal("1.00")


def test_delivered_late_degraded(settings: Settings) -> None:
    now = datetime.now(timezone.utc)
    s = _shipment(
        shippedAt=(now - timedelta(hours=100)).isoformat(),
        deliveredAt=now.isoformat(),
    )
    scored = score_shipment(s, settings)
    assert scored.status.value == "DEGRADED"
    assert scored.on_time is False


def test_in_transit_overdue_degraded(settings: Settings) -> None:
    now = datetime.now(timezone.utc)
    s = _shipment(
        status="IN_TRANSIT",
        shippedAt=(now - timedelta(hours=200)).isoformat(),
    )
    scored = score_shipment(s, settings, now=now)
    assert scored.status.value == "DEGRADED"
    assert scored.overdue is True


def test_no_telemetry_honest(settings: Settings) -> None:
    s = _shipment(status="IN_TRANSIT")
    scored = score_shipment(s, settings)
    assert scored.status.value == "HEALTHY"
    assert scored.sla_assessable is False
    assert scored.on_time is None
    assert "not assessable" in scored.rationale


def test_failed_failing(settings: Settings) -> None:
    s = _shipment(status="FAILED")
    scored = score_shipment(s, settings)
    assert scored.status.value == "FAILING"
    assert scored.score == Decimal("0.10")


def test_report_signed(engine: DeliveryEngine) -> None:
    snap = DeliverySnapshot.model_validate(
        {
            "shipments": [
                {"shipmentId": "a", "status": "DELIVERED"},
                {"shipmentId": "b", "status": "FAILED"},
            ],
            "capturedAt": datetime.now(timezone.utc).isoformat(),
        }
    )
    report = engine.analyze(snap, "corr-test")
    assert report.shipment_count == 2
    assert report.failing_count == 1
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    assert any(p.runbook_id == "RB-DELIVERY-RETRY-FAILED-001" for p in report.proposals)
