"""Service tests: capture -> persist -> idempotency; gpi fail-closed."""

from __future__ import annotations

import json
import logging

import pytest
from ici import events, service
from ici.config import Settings
from ici.models import AckSource, payload_hash
from ici.parsers import ParseError
from ici.service import capture_gpi, capture_message, capture_statement, capture_system_ack

from .conftest import CAMT054_SAMPLE, MT910_SAMPLE
from .test_ack_formats import MT012_SAMPLE, MT019_SAMPLE

UETR = "8280f2a7-90b7-4a52-ae41-afe56f2b1d3f"


@pytest.mark.parametrize(
    "source", [AckSource.MT910, AckSource.BANK_API, AckSource.MT012, AckSource.MT019]
)
@pytest.mark.parametrize("signed", [False, True])
def test_capture_telemetry_excludes_bank_details(
    source, signed, settings, store, monkeypatch, caplog
):
    marker = "PRIVATE-BANK-EVIDENCE-SENTINEL"
    published = []
    signing_payloads = []

    def record_signature(settings, payload):
        signing_payloads.append(dict(payload))
        return "offline-signature" if signed else None

    monkeypatch.setattr(service, "lick_sign", record_signature)
    monkeypatch.setattr(
        events, "_publish", lambda settings, topic, envelope: published.append(envelope)
    )
    caplog.set_level(logging.INFO, logger="ici.events")
    if source == AckSource.MT910:
        raw = MT910_SAMPLE.replace("1234567890", marker).replace(
            "Credit confirmed to beneficiary", marker
        ).replace("INWARD-SB-000481", marker)
        capture = capture_message
    elif source in (AckSource.MT012, AckSource.MT019):
        raw = (MT012_SAMPLE if source == AckSource.MT012 else MT019_SAMPLE)
        raw = raw.replace("260813WFBIUS6SAXXX0000000001", marker).replace(
            "OUR-REF-000481", marker
        ).replace("WFBIUS6SXXX", marker).replace("{432:13}", f"{{432:{marker}}}")
        capture = capture_system_ack
    else:
        raw = json.dumps(
            {
                "account": marker,
                "statementReference": marker,
                "bankName": marker,
                "entries": [
                    {
                        "amount": "123.45",
                        "creditDebit": "CRDT",
                        "narrative": marker,
                    }
                ],
            }
        )
        capture = capture_statement

    for is_new in (True, False):
        result = capture(
            settings, store, source=source, raw=raw, correlation_id="capture-privacy"
        )
        assert result.is_new is is_new
        if source == AckSource.MT910:
            stored = store.get(UETR)
        elif source == AckSource.BANK_API:
            stored = store.get_statements(marker)[0]
        else:
            stored = store.get_system_ack(marker)
            assert stored.delivered is (source == AckSource.MT012)
            assert result.to_dict()["mir"] == marker
            assert result.to_dict()["mur"] == marker
        assert stored.raw_payload == raw
        assert result.to_dict()["rawPayload"] == raw
        assert result.to_dict()["evidenceRef"] == stored.evidence_ref
        assert marker in stored.evidence_ref
        expected = {
            "source": source.value,
            "capturedAt": stored.captured_at,
            "evidenceRef": f"sha256:{payload_hash(stored.evidence_ref)}",
            "rawPayloadSha256": payload_hash(raw),
        }
        assert signing_payloads[-1] == expected
        if signed:
            expected["lickSignature"] = "offline-signature"
        if source == AckSource.MT019:
            assert published[-1]["error"]["code"] == "SWIFT_MESSAGE_ABORTED"
            assert published[-1]["topic"] == settings.settlement_error_topic
            assert published[-1]["correlationId"] == "capture-privacy"
            domain_event = published[-2]
        else:
            domain_event = published[-1]
        assert domain_event["payload"] == expected
        assert domain_event["correlationId"] == "capture-privacy"
        assert domain_event["source"] == "inward-confirmation-ingestor"
        assert domain_event["timestampUtc"]
        assert domain_event["eventType"].endswith(
            "Captured" if is_new else "Duplicate"
        )

    logged = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "ici.events"
    ]
    assert logged == published
    assert marker not in caplog.text
    assert marker not in json.dumps(published)
    assert "rawPayload" not in domain_event["payload"]


@pytest.mark.parametrize(
    "capture,registry,source,code",
    [
        (capture_message, service._CONFIRMATION_PARSERS, AckSource.MT910,
         "INWARD_PARSE_FAILED"),
        (capture_statement, service._STATEMENT_PARSERS, AckSource.BANK_API,
         "INWARD_STATEMENT_PARSE_FAILED"),
        (capture_system_ack, service._SYSTEM_ACK_PARSERS, AckSource.MT019,
         "INWARD_SYSTEM_ACK_PARSE_FAILED"),
    ],
)
def test_parse_error_telemetry_excludes_bank_details(
    capture, registry, source, code, settings, store, monkeypatch, caplog
):
    marker = "PRIVATE-PARSER-DETAIL-SENTINEL"
    published = []

    def reject_payload(*args, **kwargs):
        raise ParseError(marker)

    monkeypatch.setitem(registry, source, reject_payload)
    monkeypatch.setattr(
        events, "_publish", lambda settings, topic, envelope: published.append(envelope)
    )
    with pytest.raises(ParseError, match=marker):
        capture(settings, store, source=source, raw=marker, correlation_id="parse-privacy")

    assert len(published) == 1
    assert published[0]["error"]["code"] == code
    assert published[0]["error"]["message"] == f"{source.value} parse failed"
    assert published[0]["correlationId"] == "parse-privacy"
    assert published[0]["topic"] == settings.settlement_error_topic
    assert marker not in json.dumps(published)
    assert marker not in caplog.text
    assert store.get(UETR) is None
    assert store.get_statements(marker) == []
    assert store.get_system_ack(marker) is None


def test_capture_mt910_persists_and_is_idempotent(settings: Settings, store):
    r1 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c1"
    )
    assert r1.is_new is True
    assert store.get(UETR).bank_reference == "INWARD-SB-000481"
    # Same message again -> not new (idempotent on uetr/source/bank_reference).
    r2 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c2"
    )
    assert r2.is_new is False


def test_capture_camt054_persists(settings: Settings, store):
    r = capture_message(
        settings,
        store,
        source=AckSource.CAMT_054,
        raw=CAMT054_SAMPLE,
        correlation_id="c3",
    )
    assert r.is_new is True
    ev = store.get(UETR).evidence_dict()
    assert ev["bankReference"] == "INWARD-SB-000481"
    assert ev["source"] == "camt.054"


def test_gpi_poll_fail_closed_when_unconfigured(settings: Settings, store):
    class _Tracker:
        def poll(self, uetr):  # not configured -> returns None
            return None

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c4")
    assert result is None
    assert store.get(UETR) is None  # nothing fabricated


def test_gpi_poll_captures_real_confirmation(settings: Settings, store):
    from ici.models import BankRole, InwardConfirmation

    class _Tracker:
        def poll(self, uetr):
            return InwardConfirmation(
                uetr=uetr,
                bank_reference="GPI-ACCC-77",
                source=AckSource.GPI,
                bank_role=BankRole.BENEFICIARY,
                ack_status="ACCC",
            )

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c5")
    assert result is not None
    assert result.confirmation.bank_reference == "GPI-ACCC-77"
    assert store.get(UETR).source == AckSource.GPI
