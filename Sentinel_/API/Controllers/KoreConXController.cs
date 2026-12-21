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

    /// <summary>
    /// Get Defense Layer Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Truth Layer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Execute Defraud Sniff Analysis.
    /// </summary>
    /// <param name="trigger">The trigger parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Sync With Global Nodes.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Execute Emergency Override.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate UCC Filing.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Quantum Proof.
    /// </summary>
    /// <param name="ledgerEntryId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Get Active Defense Triggers.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Compliance Frameworks.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Initialize Defense Layers.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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
