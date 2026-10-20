using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Resilience API — §45 cost/capacity report, §43 deployment strategy,
/// §42 DR reconstruction bundle and DR test evidence.
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api")]
public class ResilienceController : ControllerBase
{
    private readonly ResilienceService _resilience;

    public ResilienceController(ResilienceService resilience) => _resilience = resilience;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>GET /api/dsm/{dsmId}/cost-capacity — §45 classification report.</summary>
    [HttpGet("dsm/{dsmId:guid}/cost-capacity")]
    public async Task<IActionResult> CostCapacity(Guid dsmId, CancellationToken ct)
        => Ok(await _resilience.CostCapacityAsync(dsmId, ct));

    /// <summary>GET /api/dsm/{dsmId}/deployment-strategy — §43 rolling | blue_green.</summary>
    [HttpGet("dsm/{dsmId:guid}/deployment-strategy")]
    public async Task<IActionResult> DeploymentStrategy(Guid dsmId, CancellationToken ct)
        => Ok(await _resilience.DeploymentStrategyAsync(dsmId, ct));

    /// <summary>GET /api/onboarding/{id}/reconstruction-bundle — §42 DR rebuild bundle.</summary>
    [HttpGet("onboarding/{id}/reconstruction-bundle")]
    public async Task<IActionResult> ReconstructionBundle(string id, CancellationToken ct)
        => Ok(await _resilience.ReconstructionBundleAsync(id, Actor, ct));

    /// <summary>POST /api/onboarding/{id}/dr-test — record a DR reconstruction test result.</summary>
    [HttpPost("onboarding/{id}/dr-test")]
    public async Task<IActionResult> RecordDrTest(
        string id, [FromBody] DrTestBody body, CancellationToken ct)
        => Ok(await _resilience.DrTestRecordAsync(id, Actor, body.Result, body.EvidenceRef, ct));

    /// <summary>GET /api/onboarding/{id}/dr-tests — DR test evidence history.</summary>
    [HttpGet("onboarding/{id}/dr-tests")]
    public async Task<IActionResult> ListDrTests(string id, CancellationToken ct)
        => Ok(await _resilience.ListDrTestsAsync(id, ct));

    public record DrTestBody(string Result, string? EvidenceRef);
}
