from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OMEGA = ROOT / "Common.Fabric" / "Services" / "OmegaCelestialSovereignQuantumOrchestrator.cs"
LAUNCHER = ROOT / "Common.Fabric" / "Services" / "ProductionActivationSystemLauncher.cs"


def test_omega_tiers_require_successful_acknowledgements() -> None:
    source = OMEGA.read_text(encoding="utf-8")
    assert "response.EnsureSuccessStatusCode()" in source
    assert "failedServices.IsEmpty && activated == services.Length" in source
    assert "Interlocked.Increment(ref activated); // Omega tolerance" not in source
    assert "Omega tolerance active" not in source


def test_omega_seal_requires_all_tiers_and_service_acknowledgements() -> None:
    source = OMEGA.read_text(encoding="utf-8")
    assert "failedServices.IsEmpty && acknowledged == allServices.Length" in source
    assert "_eternalSealApplied = asserted" in source
    assert "_omegaActive = asserted" in source
    assert "var tiersSucceeded = tiersFailed == 0" in source
    assert "OmegaComplete: fullSuccess" in source
    assert "asserted ? celestialSeal : string.Empty" in source


def test_product_launcher_seals_only_after_downstream_success() -> None:
    source = LAUNCHER.read_text(encoding="utf-8")
    orchestration = source.index("COMPREHENSIVE GLOBAL ORCHESTRATION WIRING")
    final_seal = source.index("// Final seal only after")
    assert orchestration < final_seal
    assert "REJECTED_ORCHESTRATION_FAILED" in source
    assert "throw;" in source[orchestration:final_seal]
    assert "continuing with main flow" not in source


def test_product_seal_requires_http_acknowledgement() -> None:
    source = LAUNCHER.read_text(encoding="utf-8")
    assert "if (!response.IsSuccessStatusCode)" in source
    assert 'new { status = "REJECTED", httpStatus = (int)response.StatusCode }' in source
    assert "if (!seal.Sealed)" in source
    assert "new ProductionLaunchResult(launchId, phaseResults.Count, ActivationPhases.Length + 2, true" in source
    assert "NO-GATES" not in source