import asyncio
import importlib.util
from pathlib import Path


APP_PATH = Path(__file__).parents[1] / "gateway" / "app.py"
spec = importlib.util.spec_from_file_location("bank_core_gateway_app", APP_PATH)
gateway = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(gateway)


def test_omega777_linkage_metadata_lists_nostro_and_treasury_evidence():
    fnb = gateway._INSTITUTIONS["fnb"]
    linkage = fnb["vaultLinkages"]["OMEGA777-NOSTRO-FIRNZAJJ-ZAR"]

    assert linkage["linkageSemantics"] == "EVIDENCE_UNITY_ONLY"
    assert linkage["metadataOnly"] is True
    assert linkage["postingRouteAuthority"] == "accounts[accountRef].vaultId"
    assert [a["accountRef"] for a in linkage["linkedAccounts"]] == [
        "6250012345",
        "62792142095",
    ]


def test_posting_route_resolution_is_not_changed_by_linkage_metadata():
    fnb = gateway._INSTITUTIONS["fnb"]

    assert (
        gateway._resolve_vault(fnb, "6250012345", "", "DEBIT")
        == "OMEGA777-NOSTRO-FIRNZAJJ-ZAR"
    )
    assert (
        gateway._resolve_vault(fnb, "62792142095", "", "DEBIT")
        == "FIRNZAJJ-TENANT-ACC-62792142095"
    )
    assert (
        gateway._resolve_vault(fnb, "", "62792142095", "CREDIT")
        == "FIRNZAJJ-TENANT-ACC-62792142095"
    )


def test_vault_linkages_endpoint_exposes_metadata_with_explicit_route_authority():
    response = asyncio.run(gateway.vault_linkages("fnb"))

    assert response["success"] is True
    assert response["linkageSemantics"] == "EVIDENCE_UNITY_ONLY"
    assert response["postingRouteAuthority"] == "accounts[accountRef].vaultId"
    linkage = response["vaultLinkages"]["OMEGA777-NOSTRO-FIRNZAJJ-ZAR"]
    assert {a["accountRef"] for a in linkage["linkedAccounts"]} == {
        "6250012345",
        "62792142095",
    }
