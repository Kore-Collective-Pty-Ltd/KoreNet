"""US/CA ISINs must carry the instrument's CUSIP as their NSIN (ISO 6166)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))

from identifier_registry import (  # noqa: E402
    CUSIP_EMBEDDING_COUNTRIES,
    IdentifierRegistry,
    derive_isin_from_cusip,
    isin_check_digit,
    isin_embeds_cusip,
    validate_cusip_format,
    validate_isin_format,
)

# Publicly known ISIN/CUSIP pairs; the derivation must reproduce them exactly.
KNOWN_PAIRS = [
    ("US0378331005", "037833100"),  # Apple Inc.
    ("US5949181045", "594918104"),  # Microsoft Corp.
]


@pytest.fixture
def registry(tmp_path):
    reg_file = tmp_path / "ncd_registry.json"
    reg_file.write_text("[]", encoding="utf-8")
    global_file = tmp_path / "global.json"
    global_file.write_text('{"isins":{}}', encoding="utf-8")
    return IdentifierRegistry(
        ncd_registry_path=str(reg_file),
        global_registry_path=str(global_file),
        portal_base_url="https://ncd.test",
    )


@pytest.mark.parametrize("isin,cusip", KNOWN_PAIRS)
def test_derivation_reproduces_known_public_isins(isin, cusip):
    assert derive_isin_from_cusip("US", cusip) == isin
    assert isin_embeds_cusip(isin, cusip)


def test_check_digit_agrees_with_validator():
    assert isin_check_digit("US037833100") == "5"
    assert isin_check_digit("TOO-SHORT") is None


def test_derivation_rejects_malformed_input():
    assert derive_isin_from_cusip("US", "SHORT") == ""
    assert derive_isin_from_cusip("U", "037833100") == ""
    assert derive_isin_from_cusip("12", "037833100") == ""


def test_us_and_ca_are_the_cusip_embedding_countries():
    assert CUSIP_EMBEDDING_COUNTRIES == {"US", "CA"}


def _resolve(registry, country, params):
    return registry.resolve_identifiers(
        params,
        "issue",
        country_code=country,
        swift_code="CHASUS33XXX",
        generate_isin=lambda: "US1111111116",
        generate_cusip=lambda: "037833100",
        generate_cins=lambda: "A12345673",
    )


def test_generated_us_isin_embeds_the_generated_cusip(registry):
    result = _resolve(registry, "US", {})
    assert validate_cusip_format(result["cusip"])
    assert validate_isin_format(result["isin"])
    assert isin_embeds_cusip(result["isin"], result["cusip"])


def test_mismatched_supplied_isin_is_replaced_by_derived_isin(registry):
    # A structurally valid ISIN that does NOT embed the CUSIP is the exact
    # defect found on the two JPM treasury bills.
    result = _resolve(registry, "US", {"isin": "US8610685161", "cusip": "037833100"})
    assert result["isin"] == "US0378331005"
    assert isin_embeds_cusip(result["isin"], result["cusip"])


def test_matching_supplied_pair_is_preserved(registry):
    result = _resolve(registry, "US", {"isin": "US0378331005", "cusip": "037833100"})
    assert result["isin"] == "US0378331005"
    assert result["cusip"] == "037833100"


def test_canadian_isin_also_embeds_cusip(registry):
    result = _resolve(registry, "CA", {})
    assert result["isin"].startswith("CA")
    assert isin_embeds_cusip(result["isin"], result["cusip"])


def test_non_cusip_country_keeps_independent_isin(registry):
    result = _resolve(registry, "GB", {})
    assert result["isin"] == "US1111111116"
