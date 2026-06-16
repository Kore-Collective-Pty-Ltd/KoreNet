using KoreNet.API.Helpers;
using KoreNet.API.Services.Ecosystem;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Full-stack sovereign ecosystem orchestration (dotnet-primary; FastAPI-compatible routes).
/// </summary>
[ApiController]
[Route("api/v1/sovereign/ecosystem")]
public sealed class SovereignEcosystemController : ControllerBase
{
    private readonly ISovereignEcosystemOrchestrationService _orchestrator;

    public SovereignEcosystemController(ISovereignEcosystemOrchestrationService orchestrator) =>
        _orchestrator = orchestrator;

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health([FromQuery] string? correlationId, CancellationToken ct)
    {
        var body = await _orchestrator.GetHealthAsync(correlationId ?? HttpContext.TraceIdentifier, ct);
        return Ok(body);
    }

    [HttpGet("readiness")]
    [AllowAnonymous]
    public async Task<IActionResult> Readiness(CancellationToken ct) =>
        LiveHealthResponses.Readiness(this, "SovereignEcosystem");

    [HttpPost("enhance")]
    [Authorize(Roles = "core.write,sovereign.full,superadmin")]
    public async Task<IActionResult> Enhance([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.EnhanceAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpPost("validate")]
    [Authorize(Roles = "core.write,compliance.execute,superadmin")]
    public async Task<IActionResult> Validate([FromBody] EcosystemValidateBody? body, CancellationToken ct)
    {
        body ??= new EcosystemValidateBody();
        return Ok(await _orchestrator.ValidateAsync(body.CorrelationId ?? HttpContext.TraceIdentifier, body.FailClosed, ct));
    }

    [HttpPost("cross-integrate")]
    [Authorize(Roles = "settlement.execute,compliance.execute,core.write")]
    public async Task<IActionResult> CrossIntegrate([FromBody] EcosystemCrossIntegrateBody? body, CancellationToken ct)
    {
        body ??= new EcosystemCrossIntegrateBody();
        return Ok(await _orchestrator.CrossIntegrateAsync(body.CorrelationId ?? HttpContext.TraceIdentifier, body.Targets, ct));
    }

    [HttpPost("orchestrate")]
    [Authorize(Roles = "superadmin,omniversal.full,sovereign.full")]
    public async Task<IActionResult> Orchestrate([FromBody] EcosystemOrchestrateBody? body, CancellationToken ct)
    {
        body ??= new EcosystemOrchestrateBody();
        return Ok(await _orchestrator.OrchestrateAsync(body.CorrelationId ?? HttpContext.TraceIdentifier, body.Phases, ct));
    }

    [HttpGet("monitor")]
    [Authorize(Roles = "core.read,settlement.execute")]
    public async Task<IActionResult> Monitor([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.MonitorAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpGet("deploy-manifest")]
    [Authorize(Roles = "superadmin,omniversal.full")]
    public async Task<IActionResult> DeployManifest([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.DeployManifestAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpGet("regulatory/dashboard")]
    [Authorize(Roles = "core.read,compliance.execute")]
    public async Task<IActionResult> RegulatoryDashboard([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.GetRegulatoryDashboardAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpPost("regulatory/validate")]
    [Authorize(Roles = "compliance.execute,superadmin")]
    public async Task<IActionResult> RegulatoryValidate([FromBody] EcosystemValidateBody? body, CancellationToken ct)
    {
        body ??= new EcosystemValidateBody();
        return Ok(await _orchestrator.ValidateRegulatoryAsync(body.CorrelationId ?? HttpContext.TraceIdentifier, body.FailClosed, ct));
    }

    [HttpGet("control-planes")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> ControlPlanes(CancellationToken ct) =>
        Ok(await _orchestrator.GetControlPlanesAsync(ct));

    [HttpPost("apply-parallel")]
    [Authorize(Roles = "superadmin,omniversal.full")]
    public async Task<IActionResult> ApplyParallel([FromBody] EcosystemApplyParallelBody? body, CancellationToken ct)
    {
        body ??= new EcosystemApplyParallelBody();
        return Ok(await _orchestrator.ApplyParallelAsync(
            body.CorrelationId ?? HttpContext.TraceIdentifier,
            body.Parallel,
            body.Repeat,
            ct));
    }

    [HttpGet("life/ladder")]
    [Authorize(Roles = "core.read,settlement.execute")]
    public async Task<IActionResult> LifeLadder([FromQuery] string? correlationId, [FromQuery] bool sealEvidence, CancellationToken ct) =>
        Ok(await _orchestrator.GetLifeLadderAsync(correlationId ?? HttpContext.TraceIdentifier, sealEvidence, ct));

    [HttpGet("life/ladder/dashboard")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> LifeLadderDashboard([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.GetLifeLadderDashboardAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpGet("life/ladder/rungs/{rung}")]
    [Authorize(Roles = "core.read")]
    public async Task<IActionResult> LifeLadderRung(string rung, [FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.GetLifeRungAsync(rung, correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpPost("life/ladder/validate")]
    [Authorize(Roles = "compliance.execute,superadmin")]
    public async Task<IActionResult> LifeLadderValidate([FromBody] EcosystemLifeValidateBody? body, CancellationToken ct)
    {
        body ??= new EcosystemLifeValidateBody();
        return Ok(await _orchestrator.ValidateLifeLadderAsync(
            body.CorrelationId ?? HttpContext.TraceIdentifier,
            body.FailClosed,
            body.AllowAmber,
            ct));
    }

    [HttpGet("life/cutover-gate")]
    [Authorize(Roles = "core.read,settlement.execute")]
    public async Task<IActionResult> LifeCutoverGate([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.GetLifeCutoverGateAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    public sealed class EcosystemValidateBody
    {
        public bool FailClosed { get; set; } = true;
        public string? CorrelationId { get; set; }
    }

    public sealed class EcosystemCrossIntegrateBody
    {
        public List<string>? Targets { get; set; }
        public string? CorrelationId { get; set; }
    }

    public sealed class EcosystemOrchestrateBody
    {
        public List<string>? Phases { get; set; }
        public string? CorrelationId { get; set; }
    }

    public sealed class EcosystemApplyParallelBody
    {
        public int Parallel { get; set; } = 40;
        public int Repeat { get; set; } = 5;
        public string? CorrelationId { get; set; }
    }

    public sealed class EcosystemLifeValidateBody
    {
        public bool FailClosed { get; set; } = true;
        public bool AllowAmber { get; set; } = false;
        public string? CorrelationId { get; set; }
    }
}
