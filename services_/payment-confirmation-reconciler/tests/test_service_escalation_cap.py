"""Tests for the escalation-cap defence in run_reconcile_cycle.

A mis-sized scan window must never flood the settlement error bus. The cycle caps
the number of escalation events emitted per sweep at ``escalate_max_per_cycle``,
while still counting every escalated outcome in the result totals.
"""

from __future__ import annotations

import dataclasses

import pytest
from pcr import service
from pcr.config import Settings
from pcr.models import PendingPayment

from .conftest import FakeSources


@pytest.mark.asyncio
async def test_escalation_events_capped_per_cycle(monkeypatch) -> None:
    # 10 dispatched-but-unconfirmed payments, all past the escalation window.
    pending = [
        PendingPayment(uetr=f"u{i:039d}-past", age_minutes=999) for i in range(10)
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(),
        mode="observe",  # transmit disabled; we only exercise escalation
        escalate_after_minutes=30,
        escalate_max_per_cycle=3,
        max_batch=500,
    )

    emitted = []
    monkeypatch.setattr(
        service, "emit_error", lambda *a, **k: emitted.append(k.get("code"))
    )
    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-cap"
    )

    # All 10 are escalated in the totals, but only 3 events were emitted (capped).
    assert result.scanned == 10
    assert result.escalated == 10
    assert len(emitted) == 3
    assert all(c == "PAYMENT_CONFIRMATION_MISSING" for c in emitted)


@pytest.mark.asyncio
async def test_active_mode_requests_bank_ack_for_unconfirmed(monkeypatch) -> None:
    # 5 unconfirmed payments with a receiver BIC; ACTIVE mode + configured gateway.
    pending = [
        PendingPayment(
            uetr=f"u{i:039d}-drop", age_minutes=999, beneficiary_bic="CITIUS33"
        )
        for i in range(5)
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(),
        mode="active",
        swift_gateway_url="http://swift-gateway.local/send",
        sender_bic="KORENETJJXXX",
        escalate_after_minutes=30,
        escalate_max_per_cycle=2,  # cap outbound ACK requests at 2
        max_batch=500,
    )
    assert settings.transmit_configured is True

    sent = []

    async def fake_transmit(**kwargs):
        sent.append(kwargs.get("purpose"))
        return {"messageId": "MT199-ACK-1", "status": "TRANSMITTED"}

    monkeypatch.setattr(service, "transmit_mt199_confirmation", fake_transmit)
    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)
    monkeypatch.setattr(service, "emit_error", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-ack"
    )

    # Capped at 2 outbound ACK requests, each an MT199 REQUEST_ACKNOWLEDGMENT.
    assert len(sent) == 2
    assert all(p == "REQUEST_ACKNOWLEDGMENT" for p in sent)
    assert result.transmitted == 2


@pytest.mark.asyncio
async def test_observe_mode_never_requests_ack(monkeypatch) -> None:
    pending = [
        PendingPayment(uetr="u-obs", age_minutes=999, beneficiary_bic="CITIUS33")
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(), mode="observe", escalate_after_minutes=30
    )

    sent = []

    async def fake_transmit(**kwargs):
        sent.append(kwargs)
        return {"messageId": "X", "status": "TRANSMITTED"}

    monkeypatch.setattr(service, "transmit_mt199_confirmation", fake_transmit)
    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)
    monkeypatch.setattr(service, "emit_error", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-obs"
    )
    assert sent == []  # OBSERVE mode transmits nothing
    assert result.transmitted == 0
