from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "KoreNationGoLiveController.cs"
SESSION_CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "SessionOrchestratorsController.cs"
ORCHESTRATOR = ROOT / "Common.Fabric" / "Services" / "KoreNationGoLiveOrchestrator.cs"


def controller_source() -> str:
    return CONTROLLER.read_text(encoding="utf-8")


def test_status_is_the_only_anonymous_surface() -> None:
    source = controller_source()
    assert '[Authorize(Roles = "admin,superadmin")]' in source
    assert source.count("[AllowAnonymous]") == 1
    status = source.index('[HttpGet("status")]')
    anonymous = source.index("[AllowAnonymous]")
    execute = source.index('[HttpPost("phases/execute")]')
    assert status < anonymous < execute


def test_direct_phase_execution_is_fail_closed() -> None:
    source = controller_source()
    execute = source[source.index('[HttpPost("phases/execute")]') :]
    assert "StatusCodes.Status409Conflict" in execute
    assert "stateChanged = false" in execute
    assert "PNR preflight" in execute
    assert "RS256 approval envelope" in execute
    assert "ExecuteGoLivePhaseAsync" not in execute


def test_irreversible_eternal_seal_requires_explicit_opt_in() -> None:
    source = controller_source()
    assert "toPhase >= 23 && !request.IncludeEternalSeal" in source
    assert "irreversible eternal seal" in source


def test_session_orchestrator_duplicate_route_is_fail_closed() -> None:
    source = SESSION_CONTROLLER.read_text(encoding="utf-8")
    execute = source[source.index('[HttpPost("korenation-golive/phases/execute")]') :]
    execute = execute[: execute.index("public sealed class KoreNationGoLivePhasesRequest")]
    assert "StatusCodes.Status409Conflict" in execute
    assert "stateChanged = false" in execute
    assert "ExecuteGoLivePhaseAsync" not in execute


def test_phase_and_readiness_require_successful_service_acknowledgements() -> None:
    source = ORCHESTRATOR.read_text(encoding="utf-8")
    assert source.count("response.EnsureSuccessStatusCode()") >= 3
    assert "catch { ready.Add(svc); }" not in source
    assert "failedServices.IsEmpty && activated == services.Length" in source
    assert "new GoLivePhaseResult(phaseNumber, phaseName, phaseSucceeded" in source
    assert "notReady.Add(svc)" in source


def test_eternal_seal_requires_all_prerequisites_and_acknowledgements() -> None:
    source = ORCHESTRATOR.read_text(encoding="utf-8")
    assert "failedServices.IsEmpty && acknowledged == allServices.Length" in source
    assert "_isLive = asserted" in source
    assert 'asserted ? "GoLiveSovereigntyAsserted" : "GoLiveSovereigntyRejected"' in source
    assert "asserted ? goLiveSeal : string.Empty" in source
    assert "var prerequisitesSatisfied = purge.AllPurged" in source
    assert "if (purge.AllPurged && treasury.FullyActivated)" in source
    assert "phasesFailed == 0" in source
    assert "EternalSeal: sovereignty.Eternal" in source
    assert "GodModeActive: _phaseResults.TryGetValue(8" in source