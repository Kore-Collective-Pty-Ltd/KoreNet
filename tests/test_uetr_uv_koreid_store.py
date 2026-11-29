# -*- coding: utf-8 -*-
"""Tests for UETR + UV + KoreID persistence and failover search."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from korenet_infrastructure.persistence import uetr_uv_koreid_store as store
from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
    VALID_UV_STATES,
    map_portal_status_to_uv_state,
    persist_uv_state,
    search_uv_by_kore_id,
    search_uv_by_uetr,
)


SAMPLE_UETR = "9c45120d-50b4-4df3-be7f-b89b72c5d8a1"
SAMPLE_KORE_ID = "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d"


@pytest.fixture
def failover_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "failover"
    monkeypatch.setattr(store, "FAILOVER_ROOT", root)

    async def _fail_sql(*_args, **_kwargs):
        raise RuntimeError("sql unavailable")

    monkeypatch.setattr(store, "_sql_connect", _fail_sql)
    return root


def test_map_portal_status_to_uv_state():
    assert map_portal_status_to_uv_state("SPENDABLE") == "SPENDABLE"
    # POSTED is a book-posting claim, not settlement evidence: honest UV state is AVAILABLE (486e72d177)
    assert map_portal_status_to_uv_state("POSTED") == "AVAILABLE"
    assert map_portal_status_to_uv_state("", "FULLY_VISIBLE") == "SPENDABLE"


def test_persist_uv_state_failover(failover_root: Path):
    result = asyncio.run(
        persist_uv_state(
            uetr=SAMPLE_UETR,
            uv_state="SPENDABLE",
            kore_id=SAMPLE_KORE_ID,
            correlation_id="test-correlation",
        )
    )
    assert result.ok is True
    assert result.tier == "evidence_failover"
    assert result.uv_state == "SPENDABLE"
    path = failover_root / "uv" / f"{SAMPLE_UETR}.json"
    assert path.is_file()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["uvState"] == "SPENDABLE"
    assert payload["koreId"] == SAMPLE_KORE_ID


def test_search_uv_by_uetr_reads_failover(failover_root: Path):
    asyncio.run(
        persist_uv_state(
            uetr=SAMPLE_UETR,
            uv_state="VISIBLE",
            kore_id=SAMPLE_KORE_ID,
        )
    )
    found = asyncio.run(search_uv_by_uetr(SAMPLE_UETR, source="test"))
    assert found.success is True
    assert found.tier == "evidence_failover"
    assert found.uv_state == "VISIBLE"
    assert found.additional.get("uvSearchable") is True


def test_search_uv_by_kore_id_reads_failover(failover_root: Path):
    store._write_failover(
        "payments",
        SAMPLE_UETR,
        {
            "uetr": SAMPLE_UETR,
            "koreId": SAMPLE_KORE_ID,
            "uvState": "DEPENDABLE",
            "coreStatus": "SETTLED",
            "koreStatus": "SYNCED",
        },
    )
    found = asyncio.run(search_uv_by_kore_id(SAMPLE_KORE_ID, source="test"))
    assert found.success is True
    assert found.kore_id == SAMPLE_KORE_ID
    assert found.uv_state == "DEPENDABLE"
    assert found.additional.get("resolvedFromKoreId") is True


def test_invalid_uv_state_rejected():
    result = asyncio.run(persist_uv_state(uetr=SAMPLE_UETR, uv_state="INVALID"))
    assert result.ok is False
    assert "invalid uv_state" in result.error


def test_valid_uv_states_cover_ladder():
    assert "VISIBLE" in VALID_UV_STATES
    assert "SPENDABLE" in VALID_UV_STATES
