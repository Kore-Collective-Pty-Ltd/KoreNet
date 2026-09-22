import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def reconciliation():
    path = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "refresh_emergency_payroll_swift_gpi_recon.py"
    )
    spec = importlib.util.spec_from_file_location("payroll_gpi_reconciliation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "status,confirmed,tracked",
    [
        ("ACCC", True, True),
        ("ACSC", True, True),
        ("ACSP", False, True),
        ("RJCT", False, True),
        ("PDNG", False, True),
        ("CANC", False, True),
        ("UNKNOWN", False, False),
        ("", False, False),
    ],
)
def test_http_success_does_not_imply_payment_confirmation(
    reconciliation, monkeypatch, status, confirmed, tracked
):
    monkeypatch.setattr(
        reconciliation,
        "_http_get",
        lambda *args: {"ok": True, "http": 200, "body": {"status": status}},
    )
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is confirmed
    assert result["tracked"] is tracked


def test_failed_request_cannot_supply_confirmation(reconciliation, monkeypatch):
    monkeypatch.setattr(
        reconciliation,
        "_http_get",
        lambda *args: {"ok": False, "http": 401, "body": {"status": "ACCC"}},
    )
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is False


def test_fallback_preserves_original_probe_failure(reconciliation, monkeypatch):
    responses = iter(
        [
            {"ok": True, "http": 200, "body": {"status": "ACSP"}},
            {"ok": False, "http": 404, "body": {}},
            {"ok": False, "http": 401, "body": {}},
        ]
    )
    monkeypatch.setattr(reconciliation, "_http_get", lambda *args: next(responses))
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is False
    assert result["probes"]["uetr_search"]["http"] == 404
    assert result["probes"]["swift_tracker"]["http"] == 401


def test_successful_fallback_records_its_source(reconciliation, monkeypatch):
    responses = iter(
        [
            {"ok": False, "http": 503, "body": {}},
            {"ok": True, "http": 200, "body": {"gpiStatus": " accc "}},
            {"ok": False, "http": 404, "body": {}},
        ]
    )
    monkeypatch.setattr(reconciliation, "_http_get", lambda *args: next(responses))
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is True
    assert result["tracked"] is True
    assert result["status_source"] == "uetr_search"
    assert result["probes"]["transfer_track"]["http"] == 503


def test_rejected_primary_is_not_replaced_by_completed_fallback(
    reconciliation, monkeypatch
):
    responses = iter(
        [
            {"ok": True, "http": 200, "body": {"status": "RJCT"}},
            {"ok": True, "http": 200, "body": {"status": "ACCC"}},
            {"ok": True, "http": 200, "body": {"status": "ACCC"}},
        ]
    )
    monkeypatch.setattr(reconciliation, "_http_get", lambda *args: next(responses))
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is False
    assert result["status_source"] == "transfer_track"
    assert result["gpi_status"] == "RJCT"


@pytest.mark.parametrize("body", [None, [], "ACCC", {"status": {"code": "ACCC"}}])
def test_malformed_body_is_unresolved(reconciliation, monkeypatch, body):
    monkeypatch.setattr(
        reconciliation,
        "_http_get",
        lambda *args: {"ok": True, "http": 200, "body": body},
    )
    result = reconciliation._probe_gpi("test-uetr", {})
    assert result["confirmed"] is False
    assert result["tracked"] is False
    assert result["verdict"] == "GPI_UNRESOLVED"
