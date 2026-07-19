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
