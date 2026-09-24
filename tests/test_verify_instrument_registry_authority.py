from __future__ import annotations

from Scripts.verify_instrument_registry_authority import audit_instrument


def _authoritative_instrument(**overrides):
    instrument = {
        "instrument_kore_id": "KORE-INST-82F853C8",
        "ncd_id": "NCD-BARCLAYS-PLC-20251228",
        "bank_name": "Barclays PLC",
        "amount": "1000000.00",
        "currency": "GBP",
        "isin": "GB4995135929",
        "cusip": "XXXXXXD51",
        "globally_searchable": True,
        "include_euroclear": True,
        "include_clearstream": True,
        "include_bloomberg": True,
        "sovereign_certified": True,
        "identifiers_locked": True,
        "anna_registered": True,
        "registry_published": True,
    }
    instrument.update(overrides)
    return instrument


def test_barclays_foreign_cusip_without_cins_is_fully_authoritative():
    result = audit_instrument(_authoritative_instrument())

    assert result["ncd_id"] == "NCD-BARCLAYS-PLC-20251228"
    assert result["isin"] == "GB4995135929"
    assert result["cusip"] == "XXXXXXD51"
    assert result["cins"] == ""
    assert result["isin_valid"] is True
    assert result["cusip_valid"] is True
    assert result["cins_valid"] is None
    assert result["combination_ok"] is True
    assert result["fully_authoritative"] is True
    assert result["issues"] == []


def test_us_isin_requires_matching_embedded_cusip():
    result = audit_instrument(
        _authoritative_instrument(
            isin="US0378331005",
            cusip="594918104",
            currency="USD",
        )
    )

    assert result["isin_valid"] is True
    assert result["cusip_valid"] is True
    assert result["combination_ok"] is False
    assert result["fully_authoritative"] is False
    assert "combination mismatch" in result["issues"][0]