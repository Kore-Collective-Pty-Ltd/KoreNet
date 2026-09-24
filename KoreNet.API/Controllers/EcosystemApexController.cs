using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Ecosystem;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Apex sovereign ecosystem orchestration \x9d M365 passport auth context, omniversal
/// registry, live health probes, and cross-integration across the full Kore stack.
/// </summary>
[ApiController]
[Route("api/v1/ecosystem")]
[Authorize]
public class EcosystemApexController : ControllerBase
{
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IEcosystemSitrepNotifier _sitrep;
    private readonly ILogger<EcosystemApexController> _logger;

    public EcosystemApexController(
        IEcosystemApexOrchestrationService ecosystem,
        IEcosystemSitrepNotifier sitrep,
        ILogger<EcosystemApexController> logger)
    {
        _ecosystem = ecosystem;
        _sitrep = sitrep;
        _logger = logger;
    }

    [HttpGet("registry")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> GetRegistry(CancellationToken ct)
    {
        var registry = await _ecosystem.GetRegistryAsync(ct);
        return Ok(new
        {
            success = true,
            correlationId = HttpContext.TraceIdentifier,
            version = registry.Version,
            orchestrationTier = registry.OrchestrationTier,
            authLayers = registry.AuthLayers,
            auditTiers = registry.AuditTiers,
            moduleCount = registry.Modules.Count,
            modules = registry.Modules
        });
    }

    [HttpGet("health")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> GetHealth(CancellationToken ct)
    {
        var correlationId = HttpContext.TraceIdentifier;
        var report = await _ecosystem.ProbeEcosystemHealthAsync(correlationId, ct);
        if (report.HealthyCount == 0)
            return SovereignFailGate.ServiceUnavailable("ECOSYSTEM_UNAVAILABLE", report.OverallStatus, report);

        return Ok(new { success = true, failGated = true, report });
    }

    [HttpGet("auth/m365")]
    [Authorize]
    public async Task<IActionResult> GetM365AuthContext(CancellationToken ct)
    {
        var ctx = await _ecosystem.GetM365AuthContextAsync(HttpContext.TraceIdentifier, ct);
        if (!ctx.Authenticated)
            return Unauthorized(new { success = false, error = "M365/Entra authentication required", correlationId = ctx.CorrelationId });

        return Ok(new { success = true, failGated = true, auth = ctx });
    }

    [HttpGet("targets")]
    [Authorize(Roles = "core.read")]
    public IActionResult GetCrossIntegrationTargets()
    {
        var targets = _ecosystem.GetCrossIntegrationTargetIds();
        return Ok(new
        {
            success = true,
            correlationId = HttpContext.TraceIdentifier,
            totalTargets = targets.Count,
            targets
        });
    }

    [HttpPost("cross-integrate")]
    [Authorize(Roles = "settlement.execute,compliance.execute,core.write")]
    public async Task<IActionResult> CrossIntegrate(
        [FromBody] EcosystemCrossIntegrateRequest? request,
        CancellationToken ct)
    {
        request ??= new EcosystemCrossIntegrateRequest();
        if (string.IsNullOrWhiteSpace(request.CorrelationId))
            request.CorrelationId = HttpContext.TraceIdentifier;

        _logger.LogInformation(
            "[EcosystemApex] Cross-integrate entityId={EntityId} correlationId={CorrelationId}",
            request.EntityId, request.CorrelationId);

        var result = await _ecosystem.ExecuteCrossIntegrationAsync(request, ct);
        if (!result.Success)
            return SovereignFailGate.Gateway(
                "ECOSYSTEM_CROSS_INTEGRATION_FAILED",
                "One or more ecosystem targets failed cross-integration broadcast",
                result);

        return Ok(new { success = true, failGated = true, result });
    }

    [HttpPost("cross-integrate/{entityId}")]
    [Authorize(Roles = "settlement.execute,compliance.execute,core.write")]
    public async Task<IActionResult> CrossIntegrateEntity(
        string entityId,
        [FromBody] EcosystemCrossIntegrateRequest? request,
        CancellationToken ct)
    {
        request ??= new EcosystemCrossIntegrateRequest();
        request.EntityId = entityId;
        return await CrossIntegrate(request, ct);
    }

    [HttpPost("omega-orchestrate")]
    [Authorize(Roles = "superadmin,omniversal.full,sovereign.full")]
    public async Task<IActionResult> OmegaOrchestrate(
        [FromBody] EcosystemCrossIntegrateRequest? request,
        CancellationToken ct)
    {
        request ??= new EcosystemCrossIntegrateRequest { IncludeOmegaOrchestration = true };
        request.IncludeOmegaOrchestration = true;
        return await CrossIntegrate(request, ct);
    }

    /// <summary>
    /// Post Fleet Ecosystem SITREP to KoreHQ Teams Ops channel (Microsoft Graph).
    /// </summary>
    [HttpPost("sitrep/teams")]
    [Authorize(Roles = "core.read,settlement.execute")]
    public async Task<IActionResult> PostTeamsSitrep(CancellationToken ct)
    {
        var correlationId = HttpContext.TraceIdentifier;
        var result = await _sitrep.PostFleetSitrepAsync(correlationId, ct);

        if (!result.Posted && result.DeliveryMode == "failed")
            return SovereignFailGate.Gateway("SITREP_POST_FAILED", result.Error ?? "Teams post failed", result);

        return Ok(new { success = true, failGated = true, sitrep = result });
    }

    [HttpGet("sitrep/preview")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> PreviewSitrep(CancellationToken ct)
    {
        var correlationId = HttpContext.TraceIdentifier;
        var health = await _ecosystem.ProbeEcosystemHealthAsync(correlationId, ct);
        var html = _sitrep.BuildSitrepHtml(health, correlationId);
        return Ok(new { success = true, correlationId, health, html });
    }
}
