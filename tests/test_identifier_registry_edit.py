"""ISIN/CUSIP/CINS edit exclusion and UUIDv4 UETR persistence validators."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))

from identifier_registry import IdentifierRegistry, generate_cins_default
from identifier_registry import (  # noqa: E402
    validate_cins_format as validate_portal_cins_format,
)
from identifier_registry import validate_cusip_format as validate_portal_cusip_format

from korenet_infrastructure.persistence.identifier_schema import normalize_uetr
from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    validate_cins_format as validate_persistence_cins_format,
)
from korenet_infrastructure.persistence.identifier_schema import (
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
        '"cins":"A12345673","instrument_kore_id":"KID-INST-1","status":"ACTIVE"}]',
        encoding="utf-8",
    )
    global_file = tmp_path / "global.json"
    global_file.write_text(
        '{"isins":{"US0378331005":{"ncd_id":"NCD-EDIT-1","cusip":"037833100",'
        '"searchable_identifiers":{"cins":"A12345673"}}}}',
        encoding="utf-8",
    )
    return IdentifierRegistry(
        ncd_registry_path=str(reg_file),
        global_registry_path=str(global_file),
        portal_base_url="https://ncd.test",
    )


def test_authoritative_registry_search_ignores_stale_local_file(registry):
    records = [{"ncd_id": "NCD-SHARED", "isin": "US5949181045"}]
    registry.global_registry_path = None
    registry.registry_loader = lambda: records

    result = registry.search("US5949181045", "isin")
    assert result["found"] is True
    assert result["matches"][0]["instrument"]["ncd_id"] == "NCD-SHARED"
    assert registry.search("US0378331005", "isin")["found"] is False
    assert registry.is_unique("isin", "US5949181045") is False
    assert registry.is_unique("isin", "US5949181045", exclude_ncd_id="NCD-SHARED")


def test_authoritative_registry_search_reads_current_records(registry):
    records = []
    registry.registry_loader = lambda: list(records)
    assert registry.search("US5949181045", "isin")["found"] is False
    records.append({"ncd_id": "NCD-SHARED", "isin": "US5949181045"})
    assert registry.search("US5949181045", "isin")["found"] is True


def test_global_isin_search_requires_exact_match(registry):
    registry.registry_loader = lambda: []
    assert registry.search("US5949181045", "isin")["found"] is False
    result = registry.search("US0378331005", "isin")
    assert result["found"] is True
    assert result["sources"] == ["isin_registry"]
    assert len(result["matches"]) == 1


def test_authoritative_registry_failure_does_not_fall_back_to_stale_file(registry):
    def unavailable():
        raise RuntimeError("Registry unavailable")

    registry.registry_loader = unavailable
    with pytest.raises(RuntimeError, match="Registry unavailable"):
        registry.search("US0378331005", "isin")


@pytest.mark.parametrize("records", [None, {}, "invalid"])
def test_authoritative_registry_rejects_malformed_response(registry, records):
    registry.registry_loader = lambda: records
    with pytest.raises(ValueError, match="must return a list"):
        registry.search("US0378331005", "isin")


def test_portal_identifier_search_uses_authoritative_loader():
    import ast

    app_path = REPO / "services" / "ncd-portal" / "app.py"
    tree = ast.parse(app_path.read_text(encoding="utf-8-sig"))
    factory = next(node for node in tree.body
                   if isinstance(node, ast.FunctionDef) and node.name == "_identifier_registry")
    constructor = next(node for node in ast.walk(factory)
                       if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                       and node.func.id == "IdentifierRegistry")
    assert any(keyword.arg == "registry_loader" and isinstance(keyword.value, ast.Name)
               and keyword.value.id == "_load_registry" for keyword in constructor.keywords)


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
    assert (
        registry.is_unique("isin", "US5949181045", exclude_ncd_id="NCD-EDIT-1") is False
    )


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
    assert validate_portal_cusip_format("037833100")
    assert not validate_cusip_format("037833101")
    assert not validate_portal_cusip_format("037833101")

    assert validate_persistence_cins_format("A12345673")
    assert validate_portal_cins_format("A12345673")
    assert not validate_persistence_cins_format("A12345678")
    assert not validate_portal_cins_format("A12345678")


def test_generated_cins_has_alpha_prefix_hex_body_and_valid_checksum():
    cins = generate_cins_default("BARCGB22")

    assert cins[0] == "G"
    assert len(cins) == 9
    assert all(char in "0123456789ABCDEF" for char in cins[1:8])
    assert cins[8].isdigit()
    assert validate_portal_cins_format(cins)
    assert validate_persistence_cins_format(cins)


@pytest.mark.parametrize("supplied", [False, True])
def test_generated_cins_uses_resolved_isin_country(registry, monkeypatch, supplied):
    from ncd_update_guard import _identifier_validation

    resolved_isin = "GB0002634946"
    supplied_cins = generate_cins_default("FIRNZAJJ") if supplied else ""
    calls = []
    monkeypatch.setattr(registry, "search", lambda *args, **kwargs: {"found": True})
    monkeypatch.setattr(registry, "is_unique", lambda *args, **kwargs: True)
    monkeypatch.setattr(registry, "check_anna", lambda *args, **kwargs: {"ok": True})
    monkeypatch.setattr(
        registry, "publish_public", lambda *args, **kwargs: {"ok": True}
    )

    def generate_for_isin(isin):
        calls.append(isin)
        return generate_cins_default("FIRNZAJJ", country_code=isin[:2])

    def unexpected_generator():
        pytest.fail(
            "Existing identifiers and the legacy callback must not be regenerated"
        )

    result = registry.resolve_identifiers(
        {"isin": resolved_isin, "cusip": "037833100", "cins": supplied_cins},
        "issue",
        country_code="ZA",
        swift_code="FIRNZAJJ",
        generate_isin=unexpected_generator,
        generate_cusip=unexpected_generator,
        generate_cins=unexpected_generator,
        generate_cins_for_isin=generate_for_isin,
    )

    assert result["isin"] == resolved_isin
    assert result["cusip"] == "037833100"
    if supplied:
        assert result["cins"] == supplied_cins
        assert calls == []
        assert _identifier_validation(result)["cinsMatchesIsinCountry"] is False
    else:
        assert calls == [resolved_isin]
        assert result["cins"].startswith("G")
        assert _identifier_validation(result)["cinsMatchesIsinCountry"] is True
        assert validate_portal_cins_format(result["cins"])


def test_legacy_cins_callback_remains_supported(registry, monkeypatch):
    generated = generate_cins_default("BARCGB22")
    calls = []
    monkeypatch.setattr(registry, "search", lambda *args, **kwargs: {"found": True})
    monkeypatch.setattr(registry, "is_unique", lambda *args, **kwargs: True)
    monkeypatch.setattr(registry, "check_anna", lambda *args, **kwargs: {"ok": True})
    monkeypatch.setattr(
        registry, "publish_public", lambda *args, **kwargs: {"ok": True}
    )

    def legacy_generator():
        calls.append("legacy")
        return generated

    result = registry.resolve_identifiers(
        {"isin": "GB0002634946", "cusip": "037833100"},
        "issue",
        country_code="GB",
        swift_code="BARCGB22",
        generate_isin=lambda: pytest.fail("ISIN must be preserved"),
        generate_cusip=lambda: pytest.fail("CUSIP must be preserved"),
        generate_cins=legacy_generator,
    )

    assert result["cins"] == generated
    assert calls == ["legacy"]
