"""Tests for the ISO 20022 pacs.028 status-request nudge.

pacs.028 (FIToFIPaymentStatusRequest) is the MX twin of the MT199
REQUEST_ACKNOWLEDGMENT nudge, used on corridors that speak ISO 20022 rather than
FIN. It is NON-VALUE-BEARING. These tests verify format selection
(``Settings.ack_format_for``) and that ``run_reconcile_cycle`` routes each
unconfirmed payment to the correct outbound message type, fail-closed.
"""

from __future__ import annotations

import dataclasses

import pytest
from pcr import service
from pcr.config import Settings
from pcr.models import PendingPayment

from .conftest import FakeSources


def test_ack_format_for_explicit_modes() -> None:
    mt = dataclasses.replace(Settings(), ack_message_format="mt199")
    mx = dataclasses.replace(Settings(), ack_message_format="pacs028")
    assert mt.ack_format_for("CITIUS33") == "mt199"
    assert mx.ack_format_for("CITIUS33") == "pacs028"
    # Unrecognised value falls back to the safe MT199 default.
    weird = dataclasses.replace(Settings(), ack_message_format="banana")
    assert weird.ack_format_for("CITIUS33") == "mt199"


def test_ack_format_for_auto_routes_on_mx_prefix() -> None:
    auto = dataclasses.replace(
        Settings(),
        ack_message_format="auto",
        mx_receiver_bics="DEUTDEFF, BNPAFRPP",
    )
    assert auto.ack_format_for("DEUTDEFFXXX") == "pacs028"  # MX corridor
    assert auto.ack_format_for("bnpafrpp") == "pacs028"  # case-insensitive
    assert auto.ack_format_for("CITIUS33") == "mt199"  # not in MX list
    assert auto.ack_format_for(None) == "mt199"  # no BIC → safe default


@pytest.mark.asyncio
async def test_active_mode_sends_pacs028_when_configured(monkeypatch) -> None:
    pending = [
        PendingPayment(
            uetr=f"u{i:039d}-drop", age_minutes=999, beneficiary_bic="DEUTDEFF"
        )
        for i in range(3)
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(),
        mode="active",
        ack_message_format="pacs028",
        swift_gateway_url="http://swift-gateway.local/send",
        sender_bic="KORENETJJXXX",
        escalate_after_minutes=30,
        escalate_max_per_cycle=10,
        max_batch=500,
    )
    assert settings.transmit_configured is True

    mt199_calls = []
    pacs028_calls = []

    async def fake_mt199(**kwargs):
        mt199_calls.append(kwargs)
        return {"messageId": "MT199-1", "status": "TRANSMITTED"}

    async def fake_pacs028(**kwargs):
        pacs028_calls.append(kwargs.get("payload", {}).get("purpose"))
        return {"messageId": "pacs028-1", "status": "TRANSMITTED"}

    monkeypatch.setattr(service, "transmit_mt199_confirmation", fake_mt199)
    monkeypatch.setattr(service, "transmit_pacs028_status_request", fake_pacs028)
    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)
    monkeypatch.setattr(service, "emit_error", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-pacs028"
    )

    # All routed to pacs.028; MT199 never used.
    assert mt199_calls == []
    assert len(pacs028_calls) == 3
    assert all(p == "PAYMENT_STATUS_REQUEST" for p in pacs028_calls)
    assert result.transmitted == 3


@pytest.mark.asyncio
async def test_auto_mode_routes_mx_and_fin_receivers(monkeypatch) -> None:
    pending = [
        PendingPayment(uetr="u-mx", age_minutes=999, beneficiary_bic="DEUTDEFFXXX"),
        PendingPayment(uetr="u-fin", age_minutes=999, beneficiary_bic="CITIUS33"),
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(),
        mode="active",
        ack_message_format="auto",
        mx_receiver_bics="DEUTDEFF",
        swift_gateway_url="http://swift-gateway.local/send",
        sender_bic="KORENETJJXXX",
        escalate_after_minutes=30,
        escalate_max_per_cycle=10,
        max_batch=500,
    )

    mt199_receivers = []
    pacs028_receivers = []

    async def fake_mt199(**kwargs):
        mt199_receivers.append(kwargs.get("receiver_bic"))
        return {"messageId": "MT199-1", "status": "TRANSMITTED"}

    async def fake_pacs028(**kwargs):
        pacs028_receivers.append(kwargs.get("receiver_bic"))
        return {"messageId": "pacs028-1", "status": "TRANSMITTED"}

    monkeypatch.setattr(service, "transmit_mt199_confirmation", fake_mt199)
    monkeypatch.setattr(service, "transmit_pacs028_status_request", fake_pacs028)
    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)
    monkeypatch.setattr(service, "emit_error", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-auto"
    )

    assert pacs028_receivers == ["DEUTDEFFXXX"]  # MX corridor → pacs.028
    assert mt199_receivers == ["CITIUS33"]  # FIN corridor → MT199
    assert result.transmitted == 2


@pytest.mark.asyncio
async def test_pacs028_unavailable_without_gateway(monkeypatch) -> None:
    # ACTIVE + pacs028 selected, but no gateway configured → fail-closed, no send.
    pending = [
        PendingPayment(uetr="u-nogw", age_minutes=999, beneficiary_bic="DEUTDEFF")
    ]
    sources = FakeSources(pending=pending, evidence={})
    settings = dataclasses.replace(
        Settings(),
        mode="active",
        ack_message_format="pacs028",
        swift_gateway_url="",  # no gateway
        sender_bic="",
        escalate_after_minutes=30,
    )
    assert settings.transmit_configured is False

    monkeypatch.setattr(service, "emit_event", lambda *a, **k: None)
    monkeypatch.setattr(service, "emit_error", lambda *a, **k: None)

    result = await service.run_reconcile_cycle(
        sources=sources, settings=settings, correlation_id="cid-nogw"
    )
    # transmit_configured is False → the cycle never attempts an outbound send.
    assert result.transmitted == 0
