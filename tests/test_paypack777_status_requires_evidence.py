"""PayPack777 status fields may claim settlement only with bank evidence."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TEMPLATES = [
    REPO / "Scripts" / "paypack777_template.py",
    REPO / "deliverables/mt799-format-test-20261021/paypack777_template_dispatch.py",
    REPO / "deliverables/mt799-format-test-20261021/paypack777_template_prepared.py",
]


def _record_status(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    wanted = [
        node
        for node in tree.body
        if (isinstance(node, ast.FunctionDef) and node.name == "record_status")
        or (
            isinstance(node, ast.Assign)
            and any(getattr(t, "id", "") == "_SETTLEMENT_CLAIM" for t in node.targets)
        )
    ]
    assert len(wanted) == 2, f"{path} lacks record_status/_SETTLEMENT_CLAIM"
    namespace: dict = {"re": re}
    exec(
        compile(ast.Module(body=wanted, type_ignores=[]), str(path), "exec"), namespace
    )
    return namespace["record_status"]


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_status_fails_closed_without_evidence(path: Path) -> None:
    status = _record_status(path)
    args = ("status_summary", "SETTLED / POSTED", "PENDING")
    assert status({}, *args) == "PENDING"
    assert status({"status_summary": "SETTLED / POSTED"}, *args) == "PENDING"
    assert status({"status_summary": "POSTED | GL POSTED"}, *args) == "PENDING"
    assert status({"status_summary": "SPENDABLE"}, *args) == "PENDING"
    assert status({"status_summary": "DISPATCHED"}, *args) == "DISPATCHED"
    assert status({"status_summary": "settled"}, *args) == "PENDING"
    assert status({"status_summary": "Spendable now"}, *args) == "PENDING"
    assert status({"status_summary": "gl posted"}, *args) == "PENDING"
    assert status({"status_summary": "NOT SETTLED; GL POSTED"}, *args) == "PENDING"
    assert status({"status_summary": "NOT SETTLED / POSTED"}, *args) == "PENDING"
    assert status({"status_summary": "posted"}, *args) == "PENDING"
    assert status({"status_summary": "NOT GL POSTED"}, *args) == "NOT GL POSTED"
    assert status({"status_summary": "GL posting pending"}, *args) == (
        "GL posting pending"
    )
    frozen = "NOT SPENDABLE (account frozen)"
    assert status({"status_summary": frozen}, *args) == frozen
    assert status({"status_summary": "not settled"}, *args) == "not settled"
    assert status({"status_summary": "settlement NOT confirmed"}, *args) == (
        "settlement NOT confirmed"
    )


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_status_claims_settlement_with_evidence(path: Path) -> None:
    status = _record_status(path)
    args = ("status_summary", "SETTLED / POSTED", "PENDING")
    assert status({"evidence_ref": "ACCTSVCR-1"}, *args) == "SETTLED / POSTED"


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_no_hardcoded_settlement_status_cells(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    for literal in (
        '["Status:", "SETTLED / POSTED"]',
        '["APO State:", "SPENDABLE (internal system of record)"]',
        '["Status:", "SETTLED / POSTED / SPENDABLE (KoreNet record)"]',
        '["Status:", "POSTED | GL POSTED"]',
    ):
        assert literal not in source
