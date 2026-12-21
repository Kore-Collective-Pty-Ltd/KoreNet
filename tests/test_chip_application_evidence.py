import copy
import hashlib
import importlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest


@pytest.fixture
def evidence(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "Scripts"))
    return importlib.import_module("chip_application_evidence")


def bundle():
    event = {
        "eventId": "event-1",
        "aggregateId": "chip-1",
        "correlationId": "corr",
        "eventType": "korenet.chip.chip_attested.v1",
        "occurredAt": "2026-10-15T00:00:00+00:00",
        "payload": {"payloadHash": "a" * 64},
    }
    digest = hashlib.sha256(
        json.dumps(
            event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()
    return {
        "chipId": "chip-1",
        "correlationId": "corr",
        "audit": {"chipId": "chip-1", "events": [event]},
        **{
            target: {
                "consumerId": target + "-consumer",
                "receipt": {
                    "chipId": "chip-1",
                    "target": target,
                    "consumerId": target + "-consumer",
                    "status": "APPLIED",
                    "receiptId": target + "-receipt",
                    "events": [
                        {
                            "eventId": "event-1",
                            "eventSha256": digest,
                            "correlationId": "corr",
                            "projectionRef": target + "/committed/1",
                            "appliedAtUtc": "2026-10-15T00:01:00+00:00",
                        }
                    ],
                },
            }
            for target in ("ledger", "mesh")
        },
    }


def test_actual_source_linked_receipts_prove_both_application_dimensions(evidence):
    result = evidence.verify_release_application(bundle())
    assert result["status"] == "PASS"
    assert result["receiptCreated"] is False
    assert all(
        row["bankAcknowledgementVerified"] is False
        for row in result["targets"].values()
    )


@pytest.mark.parametrize(
    "fault",
    [
        "broker",
        "wrong_hash",
        "extra",
        "duplicate",
        "correlation",
        "missing_ref",
        "future",
        "no_timezone",
        "producer",
    ],
)
def test_missing_or_conflicting_evidence_never_becomes_success(evidence, fault):
    value = bundle()
    record = value["mesh"]["receipt"]
    event = record["events"][0]
    if fault == "broker":
        record["status"] = "BROKER_ACCEPTED"
    elif fault == "wrong_hash":
        event["eventSha256"] = "b" * 64
    elif fault == "extra":
        extra = copy.deepcopy(event)
        extra["eventId"] = "unrelated"
        record["events"].append(extra)
    elif fault == "duplicate":
        record["events"].append(copy.deepcopy(event))
    elif fault == "correlation":
        event["correlationId"] = "other"
    elif fault == "missing_ref":
        event.pop("projectionRef")
    elif fault == "future":
        event["appliedAtUtc"] = "2099-01-01T00:00:00+00:00"
    elif fault == "no_timezone":
        event["appliedAtUtc"] = "2026-10-15T00:01:00"
    elif fault == "producer":
        value["mesh"]["consumerId"] = "koreone-chip"
    report = evidence.verify_release_application(value)
    assert report["status"] == "FAIL"
    assert report["targets"]["ledger"]["status"] == "PASS"
    assert report["targets"]["mesh"]["status"] == "FAIL"


def test_missing_source_records_cannot_be_manufactured(evidence):
    report = evidence.verify_release_application(
        {"chipId": "chip-1", "correlationId": "corr"}
    )
    assert report["status"] == "FAIL"
    assert report["receiptCreated"] is False
