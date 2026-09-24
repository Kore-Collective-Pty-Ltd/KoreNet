"""Tests for Canadian bank treasuries in the sovereign NCD registry.

Regression coverage for the bug where National Bank of Canada (and other
Canadian bank) treasuries were not searchable by ISIN via
``NCDRegistry.get_by_isin`` because ``initialize_all`` only covered the 54
African nations.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign.ncd_registry import CANADA_BANKS, NCDRegistry

CANADIAN_BANK_NAMES = {
    "Royal Bank of Canada",
    "Toronto-Dominion Bank",
    "Bank of Montreal",
    "Bank of Nova Scotia",
    "Canadian Imperial Bank of Commerce",
    "National Bank of Canada",
    "Desjardins Group",
    "HSBC Bank Canada",
}


def test_canada_banks_constant_mirrors_topology() -> None:
    """CANADA_BANKS must list the 8 major Canadian banks used by CanadaTopology."""
    assert len(CANADA_BANKS) == 1
    entry = CANADA_BANKS[0]
    assert entry["iso2"] == "CA"
    assert set(entry["banks"]) == CANADIAN_BANK_NAMES


def test_initialize_all_registers_canadian_banks() -> None:
    """``initialize_all`` must create an NCD for every Canadian bank."""
    registry = NCDRegistry()
    registry.initialize_all()

    canada_ncds = registry.get_by_country("CA")
    assert len(canada_ncds) == len(CANADIAN_BANK_NAMES)
    assert {ncd.bank_name for ncd in canada_ncds} == CANADIAN_BANK_NAMES
    for ncd in canada_ncds:
        assert ncd.country_name == "Canada"
        assert ncd.country_iso2 == "CA"
        assert len(ncd.isin) == 12
        assert ncd.isin.startswith("CA")


def test_national_bank_of_canada_searchable_by_isin() -> None:
    """National Bank of Canada treasuries must be retrievable by ISIN.

    This is the exact regression reported by the user — NBC treasuries were
    invisible to ``/sovereign/ncds/isin/{isin}`` because the registry never
    registered any Canadian NCDs.
    """
    registry = NCDRegistry()
    registry.initialize_all()

    nbc_ncds = registry.get_by_bank("National Bank of Canada")
    assert len(nbc_ncds) == 1
    nbc = nbc_ncds[0]

    assert nbc.country_iso2 == "CA"
    assert nbc.isin.startswith("CA")
    assert len(nbc.isin) == 12

    found = registry.get_by_isin(nbc.isin)
    assert found is not None
    assert found.ncd_id == nbc.ncd_id
    assert found.bank_name == "National Bank of Canada"
    assert found.country_name == "Canada"

    found_cusip = registry.get_by_cusip(nbc.cusip)
    assert found_cusip is not None
    assert found_cusip.ncd_id == nbc.ncd_id


def test_registry_lazy_initializes_on_first_lookup() -> None:
    """Lookup methods must populate the registry on demand.

    Guarantees ``/sovereign/ncds/isin/{isin}`` works even when no caller has
    explicitly invoked ``initialize_all`` (e.g. the FastAPI module-level
    instance in ``korenet_infrastructure.api.app``).
    """
    registry = NCDRegistry()
    # No explicit initialize_all — the first lookup should trigger it.
    nbc_ncds = registry.get_by_bank("National Bank of Canada")
    assert len(nbc_ncds) == 1
    nbc = nbc_ncds[0]

    found = registry.get_by_isin(nbc.isin)
    assert found is not None
    assert found.bank_name == "National Bank of Canada"


def test_initialize_all_is_idempotent() -> None:
    """Calling ``initialize_all`` twice must not duplicate registered NCDs."""
    registry = NCDRegistry()
    first = registry.initialize_all()
    total_after_first = len(registry.list_all())
    second = registry.initialize_all()

    assert second == []
    assert len(registry.list_all()) == total_after_first
    # Sanity: we registered at least the African + Canadian banks.
    assert total_after_first >= len(first)
    assert total_after_first >= len(CANADIAN_BANK_NAMES)


def test_all_canadian_banks_searchable_by_isin() -> None:
    """Every Canadian bank listed in CANADA_BANKS must be searchable by ISIN."""
    registry = NCDRegistry()
    registry.initialize_all()

    for bank_name in CANADIAN_BANK_NAMES:
        ncds = registry.get_by_bank(bank_name)
        assert ncds, f"{bank_name} not registered"
        ncd = ncds[0]
        found = registry.get_by_isin(ncd.isin)
        assert found is not None, f"{bank_name} not searchable by ISIN {ncd.isin}"
        assert found.bank_name == bank_name


if __name__ == "__main__":  # pragma: no cover - manual run helper
    pytest.main([__file__, "-v"])
