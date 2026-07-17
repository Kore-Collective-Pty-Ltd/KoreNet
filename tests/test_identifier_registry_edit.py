"""ISIN/CUSIP/CINS edit exclusion and UUIDv4 UETR persistence validators."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))

from identifier_registry import IdentifierRegistry  # noqa: E402
from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    normalize_uetr,
    validate_cusip_format,
    validate_isin_format,
    validate_uetr_canonical,
)
from korenet_infrastructure.uetr import new_uetr  # noqa: E402


@pytest.fixture
def registry(tmp_path, monkeypatch):
    reg_file = tmp_path / "ncd_registry.json"
    reg_file.write_text(
        '[{"ncd_id":"NCD-EDIT-1","isin":"US0378331005","cusip":"037833100",'
        '"cins":"A12345678","instrument_kore_id":"KID-INST-1","status":"ACTIVE"}]',
        encoding="utf-8",
    )
    global_file = tmp_path / "global.json"
    global_file.write_text(
        '{"isins":{"US0378331005":{"ncd_id":"NCD-EDIT-1","cusip":"037833100",'
        '"searchable_identifiers":{"cins":"A12345678"}}}}',
        encoding="utf-8",
    )
    return IdentifierRegistry(
        ncd_registry_path=str(reg_file),
        global_registry_path=str(global_file),
        portal_base_url="https://ncd.test",
    )


def test_edit_excludes_current_ncd_from_isin_search(registry):
    result = registry.search(
        "US0378331005",
        "isin",
        exclude_ncd_id="NCD-EDIT-1",
    )
    assert result["found"] is False


def test_edit_excludes_current_ncd_from_isin_uniqueness(registry):
    assert registry.is_unique("isin", "US0378331005", exclude_ncd_id="NCD-EDIT-1")


def test_edit_detects_duplicate_isin_on_other_ncd(registry, tmp_path):
    reg_file = Path(registry.ncd_registry_path)
    reg_file.write_text(
        '[{"ncd_id":"NCD-EDIT-1","isin":"US0378331005","status":"ACTIVE"},'
        '{"ncd_id":"NCD-OTHER","isin":"US5949181045","status":"ACTIVE"}]',
        encoding="utf-8",
    )
    assert registry.is_unique("isin", "US5949181045", exclude_ncd_id="NCD-EDIT-1") is False


def test_check_anna_ok_for_unchanged_isin_on_edit(registry):
    anna = registry.check_anna("US0378331005", exclude_ncd_id="NCD-EDIT-1")
    assert anna["unique"] is True
    assert anna.get("reason") != "invalid_isin_format"


def test_uetr_uuidv4_canonical():
    uetr = new_uetr()
    assert validate_uetr_canonical(uetr)
    assert normalize_uetr(uetr.upper()) == uetr


def test_isin_cusip_cins_format():
    assert validate_isin_format("US0378331005")
    assert validate_cusip_format("037833100")
    from korenet_infrastructure.persistence.identifier_schema import validate_cins_format

    assert validate_cins_format("A12345678")
