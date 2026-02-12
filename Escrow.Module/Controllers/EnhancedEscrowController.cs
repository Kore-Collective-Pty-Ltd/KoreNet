using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Escrow.Module.Services;

namespace Escrow.Module.Controllers;

[ApiController]
[Route("api/v1/escrow")]
[Authorize]
public class EnhancedEscrowController : ControllerBase
{
    private readonly IEnhancedEscrowOrchestrationService _orchestrationService;
    private readonly ILogger<EnhancedEscrowController> _logger;

    public EnhancedEscrowController(
        IEnhancedEscrowOrchestrationService orchestrationService,
        ILogger<EnhancedEscrowController> logger)
    {
        _orchestrationService = orchestrationService;
        _logger = logger;
    }

    [HttpPost("orchestrate")]
    public async Task<IActionResult> OrchestrateEnhancedEscrow([FromBody] EnhancedEscrowRequest request)
    {
        try
        {
            _logger.LogInformation("Enhanced escrow orchestration request received: {Operation}", request.Operation);

            var result = await _orchestrationService.ProcessEnhancedEscrowAsync(request);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Enhanced escrow orchestration failed");
            return StatusCode(500, new { error = "Orchestration failed", message = ex.Message });
        }
    }

    [HttpPost("extend")]
    public async Task<IActionResult> ExtendEscrow([FromBody] ExtendEscrowRequest request)
    {
        try
        {
            var enhancedRequest = new EnhancedEscrowRequest
            {
                Operation = "Extend-Escrow",
                SourceVault = request.SourceAccount,
                DestinationVault = request.DestinationAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                Metadata = new Dictionary<string, object>
                {
                    ["beneficiary"] = request.BeneficiaryDetails,
                    ["nostroAccount"] = request.NostroAccount
                },
                SecurityContext = new Dictionary<string, object>
                {
                    ["level"] = "Military-Grade",
                    ["authentication"] = "Multi-Factor"
                },
                EscrowConditions = new Dictionary<string, object>
                {
                    ["type"] = "T+0-Settlement",
                    ["dualPosting"] = true,
                    ["lickSigning"] = true,
                    ["iso20022Compliance"] = true
                },
                RequiredSignatures = request.Signatories ?? Array.Empty<string>()
            };

            var result = await _orchestrationService.ProcessEnhancedEscrowAsync(enhancedRequest);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow extension failed");
            return StatusCode(500, new { error = "Extension failed", message = ex.Message });
        }
    }

    [HttpPost("fund")]
    public async Task<IActionResult> FundEscrow([FromBody] FundEscrowRequest request)
    {
        try
        {
            var enhancedRequest = new EnhancedEscrowRequest
            {
                Operation = "Fund-Escrow",
                SourceVault = request.SourceVault,
                DestinationVault = request.EscrowId,
                Amount = request.Amount,
                Currency = request.Currency,
                Metadata = new Dictionary<string, object>
                {
                    ["escrowId"] = request.EscrowId,
                    ["fundingSource"] = request.SourceVault
                },
                SecurityContext = new Dictionary<string, object>
                {
                    ["level"] = "Military-Grade",
                    ["multiSignature"] = true
                },
                EscrowConditions = new Dictionary<string, object>
                {
                    ["fundingType"] = "Immediate",
                    ["validation"] = "Multi-Signature"
                },
                RequiredSignatures = request.Signatories ?? Array.Empty<string>()
            };

            var result = await _orchestrationService.ProcessEnhancedEscrowAsync(enhancedRequest);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow funding failed");
            return StatusCode(500, new { error = "Funding failed", message = ex.Message });
        }
    }

    [HttpPost("release")]
    public async Task<IActionResult> ReleaseEscrow([FromBody] ReleaseEscrowRequest request)
    {
        try
        {
            var enhancedRequest = new EnhancedEscrowRequest
            {
                Operation = "Release-Escrow-T0",
                SourceVault = request.EscrowId,
                DestinationVault = request.DestinationAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                Metadata = new Dictionary<string, object>
                {
                    ["escrowId"] = request.EscrowId,
                    ["releaseType"] = "T+0-Settlement"
                },
                SecurityContext = new Dictionary<string, object>
                {
                    ["level"] = "Military-Grade",
                    ["dualPosting"] = true,
                    ["lickSigning"] = true
                },
                EscrowConditions = new Dictionary<string, object>
                {
                    ["releaseConditions"] = request.ReleaseConditions,
                    ["iso20022Patch"] = true,
                    ["ullBroadcast"] = true
                },
                RequiredSignatures = request.Signatories ?? Array.Empty<string>()
            };

            var result = await _orchestrationService.ProcessEnhancedEscrowAsync(enhancedRequest);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow release failed");
            return StatusCode(500, new { error = "Release failed", message = ex.Message });
        }
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "Healthy",
            service = "Enhanced-Escrow-Orchestration",
            version = "1.0.0",
            integrations = new[]
            {
                "KoreID",
                "KorePulse",
                "KoreRouter",
                "NVIDIA-AI-Foundry",
                "KoreAI",
                "Symbolic-AI",
                "Universal-Modules",
                "All-Personas",
                "Smart-Contracts"
            },
            level = "Military-Grade-Cross-Level-Enterprise",
            timestamp = DateTime.UtcNow
        });
    }
}

public class ExtendEscrowRequest
{
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string NostroAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public Dictionary<string, object> BeneficiaryDetails { get; set; } = new();
    public string[]? Signatories { get; set; }
}

public class FundEscrowRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public string SourceVault { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string[]? Signatories { get; set; }
}

public class ReleaseEscrowRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public Dictionary<string, object> ReleaseConditions { get; set; } = new();
    public string[]? Signatories { get; set; }
}
