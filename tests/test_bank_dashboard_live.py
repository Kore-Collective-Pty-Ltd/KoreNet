from __future__ import annotations

import pytest

from korenet_infrastructure.api import dashboard_live


class BankManager:
    def __init__(self, records):
        self._records = records

    def list_records(self):
        return self._records


class RailDispatcher:
    def __init__(self, health):
        self._health = health

    def health_check(self):
        return self._health


def configure_sources(monkeypatch, records, connectors):
    monkeypatch.setattr(
        dashboard_live, "_onboarding_manager", lambda: BankManager(records)
    )
    monkeypatch.setattr(
        dashboard_live,
        "_rail_dispatcher",
        lambda: RailDispatcher({"initialized": True, "connectors": connectors}),
    )


def test_swift_ready_requires_production_and_connected_evidence(monkeypatch):
    records = [
        {
            "onboarding_id": "onboard-1",
            "bank_name": "Evidence Bank",
            "bic": "EVIDZAJJ",
            "country_code": "ZA",
            "tier": "SOVEREIGN",
            "status": "COMPLETED",
            "phase": "PRODUCTION",
            "rail_types": ["SWIFT_GPI"],
            "contact_name": "must not leak",
            "contact_email": "must-not-leak@example.invalid",
        }
    ]
    configure_sources(
        monkeypatch,
        records,
        {"EVIDZAJJ": {"connected": True, "status": "CONNECTED"}},
    )

    result = dashboard_live.live_payload("bank-dashboard", "connectivity/status")

    assert result["state"] == "READY"
    assert result["sovereignSwiftReadiness"] == {
        "state": "READY",
        "eligibleBics": ["EVIDZAJJ"],
        "productionApprovedBics": ["EVIDZAJJ"],
        "connectedBics": ["EVIDZAJJ"],
        "messageTransmissionAuthorizedByThisEndpoint": False,
    }


def test_swift_capability_is_not_reported_as_live_access(monkeypatch):
    records = [
        {
            "bank_name": "Candidate Bank",
            "bic": "CANDZAJJ",
            "status": "IN_PROGRESS",
            "phase": "TECHNICAL_INTEGRATION",
            "rail_types": ["SWIFT_GPI"],
        }
    ]
    configure_sources(
        monkeypatch,
        records,
        {"CANDZAJJ": {"connected": False, "status": "DISCONNECTED"}},
    )

    result = dashboard_live.live_payload("bank-dashboard", "connectivity/status")

    assert result["state"] == "UNAVAILABLE"
    assert result["sovereignSwiftReadiness"]["state"] == "NOT_READY"
    assert result["sovereignSwiftReadiness"]["eligibleBics"] == ["CANDZAJJ"]
    assert result["sovereignSwiftReadiness"]["productionApprovedBics"] == []
    assert result["sovereignSwiftReadiness"]["connectedBics"] == []


def test_observability_redacts_contacts_and_reports_unknowns(monkeypatch):
    records = [
        {
            "onboarding_id": "onboard-1",
            "bank_name": "Evidence Bank",
            "bic": "EVIDZAJJ",
            "country_code": "ZA",
            "tier": "SOVEREIGN",
            "status": "IN_PROGRESS",
            "phase": "TECHNICAL_INTEGRATION",
            "rail_types": ["SWIFT_GPI"],
            "contact_name": "must not leak",
            "contact_email": "must-not-leak@example.invalid",
        }
    ]
    configure_sources(monkeypatch, records, {})

    banks = dashboard_live.live_payload("bank-dashboard", "banks")
    queue = dashboard_live.live_payload("bank-dashboard", "onboarding/queue")
    detail = dashboard_live.live_payload("bank-dashboard", "banks/EVIDZAJJ")
    nostro = dashboard_live.live_payload("bank-dashboard", "nostro/coverage")

    assert banks["total"] == 1
    assert queue["total"] == 1
    assert "contact_name" not in banks["banks"][0]
    assert "contact_email" not in queue["queue"][0]
    assert detail["connectivity"]["status"] == "NOT_CONFIGURED"
    assert nostro["state"] == "UNKNOWN"
    assert nostro["coverage"] == []


def test_bank_detail_rejects_invalid_bic(monkeypatch):
    configure_sources(monkeypatch, [], {})

    with pytest.raises(
        dashboard_live.ProductionLiveError,
        match="Bank code must be an 8 or 11 character BIC",
    ):
        dashboard_live.live_payload("bank-dashboard", "banks/not-a-bic")
