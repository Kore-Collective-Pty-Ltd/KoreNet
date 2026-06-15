using Microsoft.AspNetCore.Mvc;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;
using KoreNet.Sentinel.Services;

namespace KoreNet.Sentinel.Controllers;

/// <summary>
/// Controller for Sentinel operations.
/// Phase 4-5: Autonomous anomaly detection and evidence capture.
/// </summary>
[ApiController]
[Route("api/[controller]")]
public class SentinelController : ControllerBase
{
    private readonly ISentinelModeService _modeService;
    private readonly IAnomalyDetectionService _anomalyService;
    private readonly IOpsPackGeneratorService _opsPackService;
    private readonly IAutonomousExecutionService _autonomousService;
    private readonly ILogger<SentinelController> _logger;

    public SentinelController(
        ISentinelModeService modeService,
        IAnomalyDetectionService anomalyService,
        IOpsPackGeneratorService opsPackService,
        IAutonomousExecutionService autonomousService,
        ILogger<SentinelController> logger)
    {
        _modeService = modeService;
        _anomalyService = anomalyService;
        _opsPackService = opsPackService;
        _autonomousService = autonomousService;
        _logger = logger;
    }

    /// <summary>
    /// Gets the current Sentinel mode.
    /// </summary>
    [HttpGet("mode")]
    public async Task<ActionResult<SentinelMode>> GetMode()
    {
        var mode = await _modeService.GetCurrentModeAsync();
        return Ok(mode);
    }

    /// <summary>
    /// Gets the current Sentinel mode configuration.
    /// </summary>
    [HttpGet("mode/config")]
    public async Task<ActionResult<SentinelModeConfig>> GetModeConfig()
    {
        var config = await _modeService.GetModeConfigAsync();
        return Ok(config);
    }

    /// <summary>
    /// Changes the Sentinel operational mode.
    /// </summary>
    [HttpPost("mode")]
    public async Task<ActionResult<ChangeModeResult>> ChangeMode([FromBody] ChangeModeRequest request)
    {
        _logger.LogInformation("Mode change requested to {NewMode} by {RequestedBy}", request.NewMode, request.RequestedBy);
        var result = await _modeService.ChangeModeAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Gets the current Sentinel status report.
    /// </summary>
    [HttpGet("status")]
    public async Task<ActionResult<SentinelStatusReport>> GetStatus()
    {
        var report = await _modeService.GetStatusReportAsync();
        return Ok(report);
    }

    /// <summary>
    /// Detects anomalies for a transaction.
    /// </summary>
    [HttpPost("anomaly/detect")]
    public async Task<ActionResult<DetectAnomalyResult>> DetectAnomaly([FromBody] DetectAnomalyRequest request)
    {
        _logger.LogInformation("Anomaly detection requested for transaction {TransactionId}", request.TransactionId);
        var result = await _anomalyService.DetectAnomalyAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Detects non-posting anomaly for a transaction.
    /// </summary>
    [HttpPost("anomaly/detect/non-posting")]
    public async Task<ActionResult<DetectAnomalyResult>> DetectNonPosting(
        [FromQuery] string transactionId,
        [FromQuery] string vaultId,
        [FromQuery] string epochId)
    {
        var result = await _anomalyService.DetectNonPostingAsync(transactionId, vaultId, epochId);
        return Ok(result);
    }

    /// <summary>
    /// Detects soft lock anomaly for a transaction.
    /// </summary>
    [HttpPost("anomaly/detect/soft-lock")]
    public async Task<ActionResult<DetectAnomalyResult>> DetectSoftLock(
        [FromQuery] string transactionId,
        [FromQuery] string vaultId,
        [FromQuery] string epochId)
    {
        var result = await _anomalyService.DetectSoftLockAsync(transactionId, vaultId, epochId);
        return Ok(result);
    }

    /// <summary>
    /// Detects availability suppression anomaly for a transaction.
    /// </summary>
    [HttpPost("anomaly/detect/availability-suppression")]
    public async Task<ActionResult<DetectAnomalyResult>> DetectAvailabilitySuppression(
        [FromQuery] string transactionId,
        [FromQuery] string vaultId,
        [FromQuery] string epochId)
    {
        var result = await _anomalyService.DetectAvailabilitySuppressionAsync(transactionId, vaultId, epochId);
        return Ok(result);
    }

    /// <summary>
    /// Scans a vault for anomalies.
    /// </summary>
    [HttpPost("anomaly/scan/{vaultId}")]
    public async Task<ActionResult<List<DetectedAnomaly>>> ScanVault(
        string vaultId,
        [FromQuery] string epochId)
    {
        var anomalies = await _anomalyService.ScanVaultForAnomaliesAsync(vaultId, epochId);
        return Ok(anomalies);
    }

    /// <summary>
    /// Gets all active anomalies.
    /// </summary>
    [HttpGet("anomaly/active")]
    public async Task<ActionResult<List<DetectedAnomaly>>> GetActiveAnomalies([FromQuery] string? epochId = null)
    {
        var anomalies = await _anomalyService.GetActiveAnomaliesAsync(epochId);
        return Ok(anomalies);
    }

    /// <summary>
    /// Acknowledges an anomaly.
    /// </summary>
    [HttpPost("anomaly/{anomalyId}/acknowledge")]
    public async Task<ActionResult<bool>> AcknowledgeAnomaly(
        string anomalyId,
        [FromQuery] string acknowledgedBy)
    {
        var result = await _anomalyService.AcknowledgeAnomalyAsync(anomalyId, acknowledgedBy);
        return Ok(result);
    }

    /// <summary>
    /// Resolves an anomaly.
    /// </summary>
    [HttpPost("anomaly/{anomalyId}/resolve")]
    public async Task<ActionResult<bool>> ResolveAnomaly(
        string anomalyId,
        [FromQuery] string resolvedBy,
        [FromQuery] string resolution)
    {
        var result = await _anomalyService.ResolveAnomalyAsync(anomalyId, resolvedBy, resolution);
        return Ok(result);
    }

    /// <summary>
    /// Generates an ops pack for an anomaly.
    /// </summary>
    [HttpPost("ops-pack/generate")]
    public async Task<ActionResult<GenerateOpsPackResult>> GenerateOpsPack([FromBody] GenerateOpsPackRequest request)
    {
        _logger.LogInformation("Ops pack generation requested for anomaly {AnomalyId}, type {PackType}", request.AnomalyId, request.PackType);
        var result = await _opsPackService.GenerateOpsPackAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Gets an ops pack by ID.
    /// </summary>
    [HttpGet("ops-pack/{opsPackId}")]
    public async Task<ActionResult<OpsPack>> GetOpsPack(string opsPackId)
    {
        var pack = await _opsPackService.GetOpsPackAsync(opsPackId);
        if (pack == null)
        {
            return NotFound();
        }
        return Ok(pack);
    }

    /// <summary>
    /// Gets all ops packs for an anomaly.
    /// </summary>
    [HttpGet("ops-pack/anomaly/{anomalyId}")]
    public async Task<ActionResult<List<OpsPack>>> GetOpsPacksForAnomaly(string anomalyId)
    {
        var packs = await _opsPackService.GetOpsPacksForAnomalyAsync(anomalyId);
        return Ok(packs);
    }

    /// <summary>
    /// Executes autonomous actions for an anomaly.
    /// </summary>
    [HttpPost("autonomous/execute/{anomalyId}")]
    public async Task<ActionResult<AutonomousExecutionResult>> ExecuteAutonomous(string anomalyId)
    {
        _logger.LogInformation("Autonomous execution requested for anomaly {AnomalyId}", anomalyId);
        var result = await _autonomousService.ExecuteAutonomousActionsAsync(anomalyId);
        return Ok(result);
    }

    /// <summary>
    /// Checks if auto-escalation is allowed for a tier.
    /// </summary>
    [HttpGet("autonomous/can-escalate/{currentTier}")]
    public async Task<ActionResult<bool>> CanAutoEscalate(int currentTier)
    {
        var result = await _autonomousService.CanAutoEscalateAsync(currentTier);
        return Ok(result);
    }

    /// <summary>
    /// Auto-escalates an anomaly to the next tier.
    /// </summary>
    [HttpPost("autonomous/escalate/{anomalyId}")]
    public async Task<ActionResult<AutonomousEscalationResult>> AutoEscalate(
        string anomalyId,
        [FromQuery] string reason)
    {
        _logger.LogInformation("Auto-escalation requested for anomaly {AnomalyId}: {Reason}", anomalyId, reason);
        var result = await _autonomousService.AutoEscalateAsync(anomalyId, reason);
        return Ok(result);
    }

    /// <summary>
    /// Processes human gate approval.
    /// </summary>
    [HttpPost("autonomous/human-gate/{requestId}/approve")]
    public async Task<ActionResult<bool>> ApproveHumanGate(
        string requestId,
        [FromQuery] string approvedBy)
    {
        _logger.LogInformation("Human gate approval for request {RequestId} by {ApprovedBy}", requestId, approvedBy);
        var result = await _autonomousService.ProcessHumanGateApprovalAsync(requestId, approvedBy);
        return Ok(result);
    }
}
