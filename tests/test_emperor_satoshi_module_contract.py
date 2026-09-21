from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = REPO / "EmperorSatoshi.Module"


def test_satoshi_module_is_read_only_and_has_complete_container_closure() -> None:
    program = (MODULE / "Program.cs").read_text(encoding="utf-8")
    controller = (
        MODULE / "Controllers" / "SatoshiObservabilityController.cs"
    ).read_text(encoding="utf-8")
    dockerfile = (MODULE / "Dockerfile").read_text(encoding="utf-8")

    assert "ISatoshiSettlementEngine" not in program
    assert "SatoshiSettlementEngine" not in program
    assert "[HttpPost" not in controller
    assert "[HttpPut" not in controller
    assert "[HttpPatch" not in controller
    assert "[HttpDelete" not in controller
    assert "AsNoTracking()" in controller
    assert 'mode = "READ_ONLY"' in controller

    for project in (
        "Common.Fabric/Common.Fabric.csproj",
        "Fabric.Data/Fabric.Data.csproj",
        "KoreNet.Common/KoreNet.Common.csproj",
        "RailSync.Module/RailSync.Module.csproj",
        "src/KoreNet.Messaging/KoreNet.Messaging.csproj",
    ):
        assert project in dockerfile


def test_dragon_is_bound_to_existing_kingdom_agent_not_duplicate_identity() -> None:
    contract = (REPO / "config" / "fleet" / "agent-runtime-contract.v1.yaml").read_text(
        encoding="utf-8"
    )
    manifests = {
        path.name.removesuffix(".agent.md")
        for path in (REPO / ".github" / "agents").glob("*.agent.md")
    }

    assert "eternal-dragon-kingdom:" in contract
    assert "moduleOwnership: EternalDragon.Module" in contract
    assert "agentId: 15d501a1-c147-40b5-b071-a9b8fb22d198" in contract
    assert "eternal-dragon-kingdom" in manifests
    assert "eternal-dragon" not in manifests
