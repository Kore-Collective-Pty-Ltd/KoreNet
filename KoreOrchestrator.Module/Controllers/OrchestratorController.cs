using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

[ApiController]
[Route("api/orchestrator")]
[Authorize]
public class OrchestratorController : ControllerBase
{
    private readonly ILogger<OrchestratorController> _logger;
    private readonly IKoreOrchestratorService _orchestrator;

    public OrchestratorController(
        ILogger<OrchestratorController> logger,
        IKoreOrchestratorService orchestrator)
    {
        _logger = logger;
        _orchestrator = orchestrator;
    }

    [HttpPost("execute")]
    public async Task<ActionResult<OrchestrationResponse>> ExecuteOrchestration(
        [FromBody] OrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Received orchestration request {RequestId}", request.RequestId);

        try
        {
            var response = await _orchestrator.ExecuteOrchestrationAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Orchestration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("capabilities")]
    public async Task<ActionResult<List<OrchestratorCapability>>> GetCapabilities(
        [FromQuery] AccessLevel level = AccessLevel.Basic)
    {
        var capabilities = await _orchestrator.GetCapabilitiesAsync(level);
        return Ok(capabilities);
    }

    [HttpPost("validate")]
    public async Task<ActionResult<ValidationResult>> ValidateRequest([FromBody] OrchestrationRequest request)
    {
        var result = await _orchestrator.ValidateRequestAsync(request);
        return Ok(result);
    }

    [HttpGet("metrics/{serviceName}")]
    public async Task<ActionResult<MonitoringMetrics>> GetMetrics(string serviceName)
    {
        var metrics = await _orchestrator.GetMetricsAsync(serviceName);
        return Ok(metrics);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new { status = "healthy", timestamp = DateTime.UtcNow });
    }

    [HttpPost("payment")]
    public async Task<ActionResult<OrchestrationResponse>> OrchestratePayment(
        [FromBody] PaymentOrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Orchestrating payment with military-grade validation");

        try
        {
            var orchestrationRequest = new OrchestrationRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                UserId = User.Identity?.Name ?? "system",
                Level = AccessLevel.Military,
                EnableBlockchainIntegration = true,
                EnableCrossLevelIntegration = true,
                Parameters = new Dictionary<string, object>
                {
                    ["payment_request"] = request.PaymentRequest,
                    ["orchestration_mode"] = "comprehensive",
                    ["validation_level"] = "military_grade",
                    ["compliance_checks"] = new[] { "AML", "KYC", "sanctions" },
                    ["routing_strategy"] = "optimal"
                }
            };

            var response = await _orchestrator.ExecuteOrchestrationAsync(orchestrationRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Payment orchestration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("vault")]
    public async Task<ActionResult<OrchestrationResponse>> OrchestrateVault(
        [FromBody] VaultOrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Orchestrating vault operation with multi-sig support");

        try
        {
            var orchestrationRequest = new OrchestrationRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                UserId = User.Identity?.Name ?? "system",
                Level = AccessLevel.Military,
                VaultId = request.VaultOperation.GetValueOrDefault("vault_id")?.ToString(),
                EnableBlockchainIntegration = true,
                Parameters = new Dictionary<string, object>
                {
                    ["vault_operation"] = request.VaultOperation,
                    ["orchestration_mode"] = "secure",
                    ["multi_sig_required"] = true,
                    ["audit_trail"] = true
                }
            };

            var response = await _orchestrator.ExecuteOrchestrationAsync(orchestrationRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Vault orchestration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("blockchain")]
    public async Task<ActionResult<OrchestrationResponse>> OrchestrateBlockchain(
        [FromBody] BlockchainOrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Orchestrating blockchain transaction with consensus validation");

        try
        {
            var orchestrationRequest = new OrchestrationRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                UserId = User.Identity?.Name ?? "system",
                Level = AccessLevel.Military,
                EnableBlockchainIntegration = true,
                EscrowContractAddress = request.BlockchainRequest.GetValueOrDefault("escrow_contract")?.ToString(),
                Parameters = new Dictionary<string, object>
                {
                    ["blockchain_request"] = request.BlockchainRequest,
                    ["orchestration_mode"] = "comprehensive",
                    ["consensus_required"] = true,
                    ["smart_contract_validation"] = true
                }
            };

            var response = await _orchestrator.ExecuteOrchestrationAsync(orchestrationRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Blockchain orchestration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class PaymentOrchestrationRequest
{
    public Dictionary<string, object> PaymentRequest { get; set; } = new();
}

public class VaultOrchestrationRequest
{
    public Dictionary<string, object> VaultOperation { get; set; } = new();
}

public class BlockchainOrchestrationRequest
{
    public Dictionary<string, object> BlockchainRequest { get; set; } = new();
}
