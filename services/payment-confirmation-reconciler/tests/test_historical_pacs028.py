from __future__ import annotations

import dataclasses

import pytest
from pcr.config import Settings
from pcr.models import ConfirmationEvidence, PendingPayment
from pcr.service import request_historical_pacs028
from pcr.transmit import TransmitUnavailable

from .conftest import FakeSources


def _active_settings() -> Settings:
    return dataclasses.replace(
        Settings(),
        mode="active",
        swift_gateway_url="http://koreswiftnet/status-request",
        sender_bic="KOREZA2X",
        lick_key="test-lick-key",
        max_batch=100,
        escalate_max_per_cycle=50,
    )


@pytest.mark.asyncio
async def test_historical_batch_sends_only_unconfirmed_target_payments(monkeypatch):
    pending = [
        PendingPayment(
            uetr="11111111-1111-4111-8111-111111111111",
            beneficiary_bic="SBZAZAJJ",
            source="legacy",
        ),
        PendingPayment(
            uetr="22222222-2222-4222-8222-222222222222",
            beneficiary_bic="FIRNZAJJ",
            source="payments_sa",
        ),
        PendingPayment(
            uetr="33333333-3333-4333-8333-333333333333",
            beneficiary_bic="CHASUS33",
            source="legacy",
        ),
    ]
    sources = FakeSources(
        pending=pending,
        evidence={
            "33333333-3333-4333-8333-333333333333": ConfirmationEvidence(
                uetr="33333333-3333-4333-8333-333333333333",
                bank_reference="JPM-ACK-1",
                source="pacs.002",
            )
        },
    )
    sent: list[dict[str, object]] = []

    async def fake_transmit(**kwargs):
        sent.append(kwargs)
        return {"messageId": f"MSG-{kwargs['uetr']}", "status": "TRANSMITTED"}

    monkeypatch.setattr(
        "pcr.service.transmit_pacs028_status_request", fake_transmit, raising=True
    )
    monkeypatch.setattr("pcr.service.emit_event", lambda *_a, **_k: None, raising=True)

    result = await request_historical_pacs028(
        bank_bics=["SBZAZAJJ", "FIRNZAJJ", "CHASUS33"],
        max_batch=50,
        correlation_id="corr-historical",
        sources=sources,
        settings=_active_settings(),
    )

    assert result["selected"] == 3
    assert result["skippedConfirmed"] == 1
    assert result["transmitted"] == 2
    assert [call["uetr"] for call in sent] == [
        "11111111-1111-4111-8111-111111111111",
        "22222222-2222-4222-8222-222222222222",
    ]
    assert all(
        call["settings"].pacs028_message_type == "pacs.028.001.03" for call in sent
    )
    assert [receipt["messageId"] for receipt in result["receipts"]] == [
        "MSG-11111111-1111-4111-8111-111111111111",
        "MSG-22222222-2222-4222-8222-222222222222",
    ]


@pytest.mark.asyncio
async def test_historical_batch_rejects_invalid_bic_without_autocorrection():
    with pytest.raises(ValueError, match="invalid BICs: FIRNZJJ"):
        await request_historical_pacs028(
            bank_bics=["FIRNZJJ"],
            max_batch=50,
            correlation_id="corr-invalid",
            sources=FakeSources(),
            settings=_active_settings(),
        )


@pytest.mark.asyncio
async def test_historical_batch_fails_closed_without_live_wiring():
    with pytest.raises(TransmitUnavailable):
        await request_historical_pacs028(
            bank_bics=["SBZAZAJJ"],
            max_batch=50,
            correlation_id="corr-unwired",
            sources=FakeSources(),
            settings=Settings(),
        )


@pytest.mark.asyncio
async def test_historical_batch_skips_malformed_uetr(monkeypatch):
    errors: list[dict[str, object]] = []
    monkeypatch.setattr(
        "pcr.service.emit_error",
        lambda *_args, **kwargs: errors.append(kwargs),
        raising=True,
    )
    result = await request_historical_pacs028(
        bank_bics=["SBZAZAJJ"],
        max_batch=50,
        correlation_id="corr-invalid-uetr",
        sources=FakeSources(
            pending=[PendingPayment(uetr="not-a-uetr", beneficiary_bic="SBZAZAJJ")]
        ),
        settings=_active_settings(),
    )
    assert result["transmitted"] == 0
    assert result["skippedInvalidUetr"] == 1
    assert errors[0]["code"] == "HISTORICAL_PACS028_INVALID_UETR"
