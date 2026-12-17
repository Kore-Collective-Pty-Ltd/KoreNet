from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "GodmodeOrchestratorController.cs"
)


def test_governance_rejection_audit_has_unique_detail_property_names() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "autonomyDetail = autonomy.Detail" in source
    assert "genesisDetail = genesis.Detail" in source
    assert "new { koreId, autonomy.Detail, genesis.Detail" not in source