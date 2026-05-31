using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/sovereign/bankbridge/omega-ultra")]
[Authorize]
public class SovereignBankBridgeOmegaUltraController : ControllerBase
{
    private readonly ISovereignBankBridgeOmegaUltraOrchestrator _orchestrator;
    private readonly ILogger<SovereignBankBridgeOmegaUltraController> _logger;

    public SovereignBankBridgeOmegaUltraController(
        ISovereignBankBridgeOmegaUltraOrchestrator orchestrator,
        ILogger<SovereignBankBridgeOmegaUltraController> logger)
    {
        _orchestrator = orchestrator;
        _logger = logger;
    }

    [HttpPost("ecosystem")]
    [HttpPost("orchestrate-ecosystem")]
    public async Task<IActionResult> OrchestrateEcosystem(
        [FromBody] SovereignBankBridgeEcosystemRequest? request,
        CancellationToken ct = default)
    {
        request ??= new SovereignBankBridgeEcosystemRequest();
        _logger.LogInformation("[OmegaUltra] ecosystem correlation={CorrelationId}", request.CorrelationId);
        var result = await _orchestrator.RunEcosystemAsync(request, HttpContext, ct);
        if (!result.Success)
            return SovereignFailGate.Gateway("OMEGA_ULTRA_ECOSYSTEM_INCOMPLETE", "One or more phases failed",
                new { result.CorrelationId, result.Failures, result.Phases, result.Summary });

        return Ok(new
        {
            success = true,
            failGated = true,
            status = "SOVEREIGN_BANKBRIDGE_OMEGA_ULTRA_COMPLETE",
            apexGrade = result.ApexGrade,
            correlationId = result.CorrelationId,
            phases = result.Phases,
            summary = result.Summary,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("omnifinal/{phase}")]
    public async Task<IActionResult> OmniFinalPhase(string phase, [FromBody] OmniFinalPhaseRequest request, CancellationToken ct)
    {
        var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
        var swift = Request.Headers["X-Swift-Code"].FirstOrDefault() ?? "FIRNZAJJ";
        var result = await _orchestrator.RunSingleOmniFinalPhaseAsync(
            phase, request.KoreId, request.Uetr, swift, correlationId, ct);
        if (result.Status != "COMPLETED")
            return StatusCode(result.HttpStatus ?? 422, new { success = false, phase = result.Phase, detail = result.Detail });
        return Ok(new { success = true, phase = result.Phase, detail = result.Detail, correlationId });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        success = true,
        service = "SovereignBankBridgeOmegaUltra",
        tier = "SOVEREIGN_OMEGA_ULTRA",
        phases = SovereignBankBridgeOmegaUltraOrchestrator.OmniFinalPhases,
    });
}

public class OmniFinalPhaseRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
}
