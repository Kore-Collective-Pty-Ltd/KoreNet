using KoreNet.API.Helpers;
using KoreNet.API.Services.Vault;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Vault ecosystem orchestration ù Royal Dragon, corporate, crypto vault families.
/// </summary>
[ApiController]
[Route("api/v1/vault-ecosystem")]
public sealed class VaultEcosystemController : ControllerBase
{
    private readonly IVaultEcosystemOrchestrationService _orchestrator;

    public VaultEcosystemController(IVaultEcosystemOrchestrationService orchestrator) =>
        _orchestrator = orchestrator;

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.GetHealthAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness() => LiveHealthResponses.Readiness(this, "VaultEcosystem");

    [HttpGet("inventory")]
    [Authorize(Roles = "core.read,vault.read")]
    public async Task<IActionResult> Inventory(CancellationToken ct)
    {
        var inv = await _orchestrator.GetInventoryAsync(ct);
        if (inv is Dictionary<string, object> dict)
        {
            return Ok(new Dictionary<string, object>(dict)
            {
                ["success"] = true,
                ["families"] = dict.Keys.ToList(),
            });
        }

        return Ok(new { success = true, inventory = inv });
    }

    [HttpPost("validate")]
    [Authorize(Roles = "compliance.execute,vault.write")]
    public async Task<IActionResult> Validate([FromBody] VaultValidateBody? body, CancellationToken ct)
    {
        body ??= new VaultValidateBody();
        return Ok(await _orchestrator.ValidateAsync(
            body.CorrelationId ?? HttpContext.TraceIdentifier,
            body.VaultId,
            body.FailClosed,
            ct));
    }

    [HttpPost("cross-integrate")]
    [Authorize(Roles = "settlement.execute,vault.write")]
    public async Task<IActionResult> CrossIntegrate([FromBody] VaultCrossIntegrateBody? body, CancellationToken ct)
    {
        body ??= new VaultCrossIntegrateBody();
        return Ok(await _orchestrator.CrossIntegrateAsync(body.CorrelationId ?? HttpContext.TraceIdentifier, body.Targets, ct));
    }

    [HttpPost("orchestrate")]
    [Authorize(Roles = "superadmin,vault.write,sovereign.full")]
    public async Task<IActionResult> Orchestrate([FromBody] VaultOrchestrateBody? body, CancellationToken ct)
    {
        body ??= new VaultOrchestrateBody();
        return Ok(await _orchestrator.OrchestrateAsync(
            body.CorrelationId ?? HttpContext.TraceIdentifier,
            body.Phases,
            body.VaultIds,
            ct));
    }

    [HttpGet("monitor")]
    [Authorize(Roles = "core.read,vault.read")]
    public async Task<IActionResult> Monitor([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.MonitorAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpGet("deploy-manifest")]
    [Authorize(Roles = "superadmin,omniversal.full")]
    public async Task<IActionResult> DeployManifest([FromQuery] string? correlationId, CancellationToken ct) =>
        Ok(await _orchestrator.DeployManifestAsync(correlationId ?? HttpContext.TraceIdentifier, ct));

    [HttpPost("seal")]
    [Authorize(Roles = "vault.write,settlement.execute")]
    public async Task<IActionResult> Seal([FromBody] VaultSealBody body, CancellationToken ct) =>
        Ok(await _orchestrator.SealVaultOperationAsync(body.VaultId, body.PaymentId, body.Uetr, body.DocumentType, ct));

    public sealed class VaultValidateBody
    {
        public string? VaultId { get; set; }
        public bool FailClosed { get; set; } = true;
        public string? CorrelationId { get; set; }
    }

    public sealed class VaultCrossIntegrateBody
    {
        public List<string>? Targets { get; set; }
        public string? CorrelationId { get; set; }
    }

    public sealed class VaultOrchestrateBody
    {
        public List<string>? Phases { get; set; }
        public List<string>? VaultIds { get; set; }
        public string? CorrelationId { get; set; }
    }

    public sealed class VaultSealBody
    {
        public string VaultId { get; set; } = "";
        public string PaymentId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public string DocumentType { get; set; } = "VAULT_OPERATION";
    }
}
