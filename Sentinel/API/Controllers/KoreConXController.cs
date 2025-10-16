using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class KoreConXController : ControllerBase
{
    private readonly IKoreConXService _koreConXService;
    private readonly ILogger<KoreConXController> _logger;

    public KoreConXController(IKoreConXService koreConXService, ILogger<KoreConXController> logger)
    {
        _koreConXService = koreConXService;
        _logger = logger;
    }

    [HttpGet("defense-status")]
    public async Task<IActionResult> GetDefenseLayerStatus()
    {
        try
        {
            var status = await _koreConXService.GetDefenseLayerStatusAsync();
            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving KoreConX defense status");
            return StatusCode(500, new { error = "Failed to retrieve defense status" });
        }
    }

    [HttpPost("validate-truth-layer")]
    public async Task<IActionResult> ValidateTruthLayer([FromBody] TruthLayerValidationRequest request)
    {
        try
        {
            var result = await _koreConXService.ValidateTruthLayerAsync(request.TransactionId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating truth layer");
            return StatusCode(500, new { error = "Truth layer validation failed" });
        }
    }

    [HttpPost("defraud-sniff-analysis")]
    public async Task<IActionResult> ExecuteDefraudSniffAnalysis([FromBody] KrptTrigger trigger)
    {
        try
        {
            var result = await _koreConXService.ExecuteDefraudSniffAnalysisAsync(trigger);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Defraud-Sniff analysis");
            return StatusCode(500, new { error = "Defraud-Sniff analysis failed" });
        }
    }

    [HttpPost("sync-global-nodes")]
    public async Task<IActionResult> SyncWithGlobalNodes()
    {
        try
        {
            var result = await _koreConXService.SyncWithGlobalNodesAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error synchronizing with global nodes");
            return StatusCode(500, new { error = "Global node synchronization failed" });
        }
    }

    [HttpPost("emergency-override")]
    [Authorize(Roles = "KoreSafeAdmin,EmergencyOverride")]
    public async Task<IActionResult> ExecuteEmergencyOverride([FromBody] EmergencyOverrideRequest request)
    {
        try
        {
            _logger.LogWarning("Emergency override requested by user for asset {AssetId}", request.AssetId);
            var result = await _koreConXService.ExecuteEmergencyOverrideAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing emergency override");
            return StatusCode(500, new { error = "Emergency override failed" });
        }
    }

    [HttpPost("validate-ucc-filing")]
    public async Task<IActionResult> ValidateUCCFiling([FromBody] KoreConXUCCFilingRequest request)
    {
        try
        {
            var result = await _koreConXService.ValidateUCCFilingAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating UCC filing");
            return StatusCode(500, new { error = "UCC filing validation failed" });
        }
    }

    [HttpPost("validate-quantum-proof")]
    public async Task<IActionResult> ValidateQuantumProof([FromBody] string ledgerEntryId)
    {
        try
        {
            var result = await _koreConXService.ValidateQuantumProofAsync(ledgerEntryId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating quantum proof");
            return StatusCode(500, new { error = "Quantum proof validation failed" });
        }
    }

    [HttpGet("active-defense-triggers")]
    public async Task<IActionResult> GetActiveDefenseTriggers()
    {
        try
        {
            var triggers = await _koreConXService.GetActiveDefenseTriggersAsync();
            return Ok(triggers);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active defense triggers");
            return StatusCode(500, new { error = "Failed to retrieve active defense triggers" });
        }
    }

    [HttpPost("validate-compliance")]
    public async Task<IActionResult> ValidateComplianceFrameworks([FromBody] string transactionId)
    {
        try
        {
            var result = await _koreConXService.ValidateComplianceFrameworksAsync(transactionId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating compliance frameworks");
            return StatusCode(500, new { error = "Compliance validation failed" });
        }
    }

    [HttpPost("initialize-defense-layers")]
    [Authorize(Roles = "SystemAdmin")]
    public async Task<IActionResult> InitializeDefenseLayers()
    {
        try
        {
            var result = await _koreConXService.InitializeDefenseLayersAsync();
            return Ok(new { initialized = result, message = "KoreConX Defense Layers initialized successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initializing defense layers");
            return StatusCode(500, new { error = "Defense layer initialization failed" });
        }
    }
}
