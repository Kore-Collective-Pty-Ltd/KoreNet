"""Tests for live dashboard resolver and BPM bridge persistence."""

from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _dev_volatile(monkeypatch):
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)


def test_live_payload_status():
    from korenet_infrastructure.api.dashboard_live import live_payload

    data = live_payload("vault-dashboard", "status")
    assert "vaultsOnline" in data or "operationalState" in data or "alertsActive" in data


def test_live_action_bpm_envelope():
    from korenet_infrastructure.api.dashboard_live import live_action

    result = live_action("treasury-hub", "gfo/execute")
    assert result["gfoExecuted"] is True
    assert result["authenticated"] is True


def test_ecosystem_bpm_persist_workflow():
    from korenet_infrastructure.services.ecosystem_bpm_bridge import (
        get_workflow,
        persist_treasury_release_workflow,
        start_treasury_release_workflow,
    )

    wf = start_treasury_release_workflow(
        vault_id="MASTER",
        payment_id="PAY-FNB-001",
        uetr="UETR-TEST-001",
        correlation_id="corr-test",
    )
    enriched = persist_treasury_release_workflow(
        wf,
        payment_reference="PAY-FNB-001",
        bank_code="FNB",
        amount=1000.0,
        currency="ZAR",
    )
    assert enriched["paymentReference"] == "PAY-FNB-001"
    stored = get_workflow(wf["workflowId"])
    assert stored is not None
    assert stored["bankCode"] == "FNB"


def test_bpm_endpoints_module_loads():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "bpm_endpoints.py"
    spec = importlib.util.spec_from_file_location("bpm_endpoints_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.router is not None
