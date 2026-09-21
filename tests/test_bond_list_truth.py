from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "BondController.cs"
PORTAL = ROOT / "KoreNet.API" / "Controllers" / "BondPortalController.cs"
SERVICE = ROOT / "KoreNet.API" / "Services" / "BondManagementService.cs"


def test_bond_list_uses_persisted_search_service() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpGet("list")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert "[Authorize]" in method
    assert "_bondManagementService.SearchBondsAsync" in method
    assert "Status = status" in method
    assert "BondType = bondType" in method
    assert "bonds = Array.Empty<object>()" not in method
    assert "totalCount = 0" not in method


def test_shared_bond_search_contract_exposes_bond_type() -> None:
    source = PORTAL.read_text(encoding="utf-8-sig")
    start = source.index("public class BondSearchCriteria")
    end = source.index("public class BondPortalCallRequest", start)

    assert "public string? BondType { get; set; }" in source[start:end]


def test_bond_service_applies_bond_type_filter() -> None:
    source = SERVICE.read_text(encoding="utf-8-sig")
    start = source.index("public async Task<Controllers.BondSearchResult> SearchBondsAsync")
    end = source.index("GetBondDetailsAsync", start)
    method = source[start:end]

    assert "!string.IsNullOrEmpty(criteria.BondType)" in method
    assert "b.BondType == criteria.BondType" in method