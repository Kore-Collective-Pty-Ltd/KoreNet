# -*- coding: utf-8 -*-
"""Tests for payroll quorum approval records."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_quorum_approval import (  # noqa: E402
    REQUIRED_APPROVAL_STATEMENT,
    build_quorum_approvals,
    record_payroll_quorum_approvals,
    to_human_approvals,
)


def test_build_quorum_approvals():
    records = build_quorum_approvals()
    assert len(records) == 2
    assert all(r.approval_statement == REQUIRED_APPROVAL_STATEMENT for r in records)


def test_record_payroll_quorum_approvals(tmp_path, monkeypatch):
    os.environ["LICK_HMAC_KEY"] = "0123456789abcdef0123456789abcdef"
    monkeypatch.setattr(
        "korenet_infrastructure.sovereign.payroll_quorum_approval.REPO",
        tmp_path,
    )
    report = record_payroll_quorum_approvals(correlation_id="test-quorum", seal_evidence=True)
    assert report["ok"] is True
    assert report["quorumSatisfied"] is True
    assert (tmp_path / "artifacts" / "payroll-quorum-approvals" / "quorum-latest.json").is_file()


def test_to_human_approvals():
    approvals = to_human_approvals(build_quorum_approvals())
    assert len(approvals) == 2
