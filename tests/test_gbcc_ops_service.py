"""Tests for GBCC ops service aggregation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from korenet_infrastructure.services.gbcc_ops_service import (
    aggregate_active_escalations,
    aggregate_pending_bank_acks,
)


def test_bank_acks_pending_from_execution_evidence(monkeypatch):
    monkeypatch.delenv("PAYROLL_STATUTORY_BANK_ACK", raising=False)
    result = aggregate_pending_bank_acks()
    assert result["service"] == "GBCCOpsDashboard"
    if result["status"] == "PENDING_BANK_ACK":
        assert result["pendingCount"] >= 1
        assert result["pending"][0]["status"] == "PENDING_BANK_ACK"


def test_bank_acks_captured_from_env(monkeypatch):
    monkeypatch.setenv("PAYROLL_STATUTORY_BANK_ACK", "ACK-STATUTORY-20260620-001")
    monkeypatch.setenv("PAYROLL_STATUTORY_BANK_ACK_BY", "TREASURY_OPS")
    result = aggregate_pending_bank_acks()
    assert result["status"] == "BANK_ACK_CAPTURED"
    assert result["pendingCount"] == 0
    assert result["captured"][0]["reference"] == "ACK-STATUTORY-20260620-001"


def test_escalations_returns_config():
    result = aggregate_active_escalations()
    assert result["success"] is True
    assert result["activeCount"] == len(result["escalations"])
    assert result["escalationConfig"]["enabled"] is True
    assert any(r["ruleId"] == "RULE-STATUTORY-BANK-ACK" for r in result["escalationConfig"]["rules"])
