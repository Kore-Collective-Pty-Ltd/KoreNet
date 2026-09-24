"""Tests for ISIN registry import and depository enrichment."""

from __future__ import annotations

import sys
from pathlib import Path

_ncd = Path(__file__).resolve().parents[1] / "services" / "ncd-portal"
if str(_ncd) not in sys.path:
    sys.path.insert(0, str(_ncd))

from instrument_import import (  # noqa: E402
    depository_fields_from_isin_record,
    enrich_instrument_from_isin_record,
    isin_record_importable,
    merge_isin_registry_into_instruments,
)
from sovereign_refresh import is_depository_anchored_isin, refresh_instrument_sovereign_stack  # noqa: E402


GS25B_REC = {
    "isin": "ZA38141GKN30",
    "ncd_id": "TBILL-GS25B-20260424-C01CC6CC",
    "status": "CERTIFIED",
    "externally_provided": True,
    "holder": "Empresa Durese, S.A.",
    "validation": {"externally_validated": True},
    "custodian": {
        "custodian_name": "Banco Santander S.A.",
        "custodian_swift": "BSCHESMM",
        "custodian_account_ref": "SANT-CUSTODY-EUR-TBILL-GS25B",
    },
    "euroclear_certification": {
        "euroclear_eligible": True,
        "euroclear_security_number": "381419273",
        "euroclear_isin": "ZA38141GKN30",
        "clearstream_security_number": "381419273",
        "clearstream_status": "ELIGIBLE",
    },
    "searchable_identifiers": {
        "bloomberg": "ZA38141GKN30 Corp",
        "euroclear": "381419273",
        "clearstream": "381419273",
        "depository_code": "CEDELULLXXX",
    },
    "additional_data": {
        "include_euroclear": True,
        "include_bloomberg": True,
        "include_clearstream": True,
    },
}


def test_gs25b_importable_despite_luhn_mismatch():
    assert isin_record_importable("ZA38141GKN30", GS25B_REC)


def test_depository_fields_share_security_and_custodian():
    dep = depository_fields_from_isin_record(GS25B_REC)
    assert dep["include_euroclear"] is True
    assert dep["include_bloomberg"] is True
    assert dep["pof_euroclear_ref"] == "381419273"
    assert dep["pof_clearstream_ref"] == "381419273"
    assert dep["bloomberg_ticker"] == "ZA38141GKN30 Corp"
    assert dep["custodian_swift"] == "BSCHESMM"
    assert dep["clearstream_depository_bic"] == "CEDELULLXXX"


def test_enrich_restores_superseded_euroclear_isin():
    inst = {
        "ncd_id": "TBILL-GS25B-20260424-C01CC6CC",
        "isin": "FR4961103060",
        "superseded_invalid_isin": "ZA38141GKN30",
        "include_euroclear": True,
    }
    assert enrich_instrument_from_isin_record(inst, GS25B_REC) is True
    assert inst["isin"] == "ZA38141GKN30"
    assert inst["pof_euroclear_ref"] == "381419273"
    assert inst["include_bloomberg"] is True


def test_merge_enriches_existing_row():
    instruments = [
        {
            "ncd_id": "TBILL-GS25B-20260424-C01CC6CC",
            "isin": "FR4961103060",
            "superseded_invalid_isin": "ZA38141GKN30",
        }
    ]
    _, stats = merge_isin_registry_into_instruments(
        instruments, {"ZA38141GKN30": GS25B_REC}
    )
    assert stats["enriched"] == 1
    assert instruments[0]["isin"] == "ZA38141GKN30"
    assert instruments[0]["pof_euroclear_ref"] == "381419273"


def test_sovereign_refresh_preserves_depository_anchored_isin():
    inst = {
        "ncd_id": "TBILL-GS25B-20260424-C01CC6CC",
        "isin": "ZA38141GKN30",
        "superseded_invalid_isin": "ZA38141GKN30",
        "include_euroclear": True,
        "pof_euroclear_ref": "381419273",
        "externally_provided": True,
        "amount": "25000000000",
        "currency": "USD",
        "bank_name": "Kore Collective Pty Ltd",
        "beneficiary_name": "Empresa Durese, S.A.",
        "issue_date": "2026-03-25",
        "period_years": 10,
    }

    class _StubReg:
        def resolve_identifiers(self, *args, **kwargs):
            raise AssertionError("should not regenerate ISIN")

        def publish_public(self, *args, **kwargs):
            return {"ok": True}

    refreshed = refresh_instrument_sovereign_stack(
        inst,
        _StubReg(),
        generate_isin=lambda: "FR0000000000",
        generate_cusip=lambda: "000000000",
        resolve_identifiers=True,
    )
    assert refreshed["isin"] == "ZA38141GKN30"
    assert is_depository_anchored_isin(refreshed)


def test_restore_signed_isins_reverts_superseded_value():
    from instrument_import import restore_signed_isins

    instruments = [
        {
            "ncd_id": "TBILL-GS25B-20260424-C01CC6CC",
            "isin": "FR4961103060",
            "superseded_invalid_isin": "ZA38141GKN30",
            "anna_registration": "FR4961103060",
        }
    ]
    stats = restore_signed_isins(
        instruments, isin_records={"ZA38141GKN30": GS25B_REC}
    )
    assert stats["changed"] == 1
    assert instruments[0]["isin"] == "ZA38141GKN30"
    assert instruments[0]["anna_registration"] == "ZA38141GKN30"
    assert instruments[0]["signed_isin_restored"] is True
    assert instruments[0]["pof_euroclear_ref"] == "381419273"
