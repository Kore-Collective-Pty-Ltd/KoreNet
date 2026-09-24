import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "OmegaCelestialController.cs"
ORCHESTRATOR = ROOT / "Common.Fabric" / "Services" / "OmegaCelestialOrchestrator.cs"


def _route_blocks(source: str, verb: str) -> list[str]:
    return [
        match.group(0)
        for match in re.finditer(
            rf"(?s)\[Http{verb}\([^\]]+\)\].*?(?=\[Http(?:Get|Post)\(|#endregion)",
            source,
        )
    ]


def test_get_routes_never_execute_orchestration() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")
    get_routes = _route_blocks(source, "Get")

    assert len(get_routes) == 16
    assert all("_orchestrator.Orchestrate" not in route for route in get_routes)
    assert all("_orchestrator.Execute" not in route for route in get_routes)


def test_post_routes_retain_execution_calls() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")
    post_routes = _route_blocks(source, "Post")

    assert len(post_routes) == 6
    assert all(
        "_orchestrator.Orchestrate" in route or "_orchestrator.Execute" in route
        for route in post_routes
    )


def test_status_snapshots_are_shared_across_scoped_instances() -> None:
    source = ORCHESTRATOR.read_text(encoding="utf-8")

    assert len(re.findall(r"private static .*Result _\w+Snapshot", source)) == 6
    assert len(re.findall(r"Volatile\.Read\(ref _\w+Snapshot\)", source)) == 6
    assert len(re.findall(r"Volatile\.Write\(ref _\w+Snapshot, result\)", source)) == 6
    assert 'Status = "NotRun"' in source