using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.Activation.Models;
using KoreNet.Activation.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.Activation.Controllers;

/// <summary>
/// Phase 2: Activation API Controller
/// Version: 7777.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// Endpoints:
/// - POST /activation/start - Start activation (GENESIS_LOCKED -> ACTIVATION_PENDING)
/// - POST /activation/complete - Complete activation (ACTIVATION_PENDING -> ACTIVE)
/// - GET /activation/status/{epochId} - Get current activation status
/// - GET /activation/history/{epochId} - Get activation history
/// - POST /activation/suspend - Suspend activation
/// - POST /activation/resume - Resume activation
/// - POST /activation/deactivate - Deactivate epoch
/// </summary>
[ApiController]
[Route("api/[controller]")]
[Produces("application/json")]
public class ActivationController : ControllerBase
{
    private readonly IActivationService _activationService;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly ILogger<ActivationController> _logger;

    public ActivationController(
        IActivationService activationService,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        ILogger<ActivationController> logger)
    {
        _activationService = activationService;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _logger = logger;
    }

    /// <summary>
    /// Start activation process (GENESIS_LOCKED -> ACTIVATION_PENDING)
    /// </summary>
    /// <param name="request">Activation start request</param>
    /// <returns>Activation response with new state</returns>
    [HttpPost("start")]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public async Task<ActionResult<ActivationResponse>> StartActivation([FromBody] ActivationStartRequest request)
    {
        var traceId = $"ACT-START-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation("API: POST /activation/start - EpochId: {EpochId}, TraceId: {TraceId}",
            request.EpochId, traceId);

        if (string.IsNullOrEmpty(request.EpochId))
        {
            return BadRequest(new ActivationResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "EpochId is required"
            });
        }

        if (string.IsNullOrEmpty(request.InitiatedBy))
        {
            return BadRequest(new ActivationResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "InitiatedBy is required"
            });
        }

        await _auditTrail.LogAsync("Activation.API.StartRequested", new
        {
            traceId,
            request.EpochId,
            request.InitiatedBy,
            request.Reason,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _activationService.StartActivationAsync(request);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Complete activation process (ACTIVATION_PENDING -> ACTIVE)
    /// Requires minimum 2 authorized signers
    /// </summary>
    /// <param name="request">Activation complete request</param>
    /// <returns>Activation response with ACTIVE state</returns>
    [HttpPost("complete")]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public async Task<ActionResult<ActivationResponse>> CompleteActivation([FromBody] ActivationCompleteRequest request)
    {
        var traceId = $"ACT-COMPLETE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation("API: POST /activation/complete - EpochId: {EpochId}, TraceId: {TraceId}",
            request.EpochId, traceId);

        if (string.IsNullOrEmpty(request.EpochId))
        {
            return BadRequest(new ActivationResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "EpochId is required"
            });
        }

        if (string.IsNullOrEmpty(request.CompletedBy))
        {
            return BadRequest(new ActivationResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "CompletedBy is required"
            });
        }

        if (request.AuthorizedSigners == null || request.AuthorizedSigners.Length < 2)
        {
            return BadRequest(new ActivationResponse
            {
                Success = false,
                ErrorCode = "INSUFFICIENT_SIGNERS",
                ErrorMessage = "Minimum 2 authorized signers required to complete activation"
            });
        }

        await _auditTrail.LogAsync("Activation.API.CompleteRequested", new
        {
            traceId,
            request.EpochId,
            request.CompletedBy,
            request.Reason,
            signerCount = request.AuthorizedSigners.Length,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _activationService.CompleteActivationAsync(request);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get current activation status for an epoch
    /// </summary>
    /// <param name="epochId">Epoch identifier</param>
    /// <returns>Current activation status</returns>
    [HttpGet("status/{epochId}")]
    [ProducesResponseType(typeof(ActivationStatusResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ActivationStatusResponse>> GetActivationStatus(string epochId)
    {
        var traceId = $"ACT-STATUS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation("API: GET /activation/status/{EpochId}, TraceId: {TraceId}",
            epochId, traceId);

        var result = await _activationService.GetActivationStatusAsync(epochId);
        return Ok(result);
    }

    /// <summary>
    /// Get activation history for an epoch
    /// </summary>
    /// <param name="epochId">Epoch identifier</param>
    /// <param name="limit">Maximum number of records to return (default: 100)</param>
    /// <returns>List of activation history entries</returns>
    [HttpGet("history/{epochId}")]
    [ProducesResponseType(typeof(List<ActivationHistoryEntry>), StatusCodes.Status200OK)]
    public async Task<ActionResult<List<ActivationHistoryEntry>>> GetActivationHistory(string epochId, [FromQuery] int limit = 100)
    {
        var traceId = $"ACT-HISTORY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation("API: GET /activation/history/{EpochId}?limit={Limit}, TraceId: {TraceId}",
            epochId, limit, traceId);

        var result = await _activationService.GetActivationHistoryAsync(epochId, limit);
        return Ok(result);
    }

    /// <summary>
    /// Check if posting is allowed for an epoch
    /// </summary>
    /// <param name="epochId">Epoch identifier</param>
    /// <returns>Boolean indicating if posting is allowed</returns>
    [HttpGet("posting-allowed/{epochId}")]
    [ProducesResponseType(typeof(PostingAllowedResponse), StatusCodes.Status200OK)]
    public async Task<ActionResult<PostingAllowedResponse>> IsPostingAllowed(string epochId)
    {
        var traceId = $"ACT-POSTING-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        var isAllowed = await _activationService.IsPostingAllowedAsync(epochId);
        return Ok(new PostingAllowedResponse
        {
            EpochId = epochId,
            PostingAllowed = isAllowed,
            CheckedAtUtc = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Suspend activation (ACTIVE -> SUSPENDED)
    /// </summary>
    /// <param name="request">Suspend request</param>
    /// <returns>Activation response with SUSPENDED state</returns>
    [HttpPost("suspend")]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<ActivationResponse>> SuspendActivation([FromBody] SuspendRequest request)
    {
        var traceId = $"ACT-SUSPEND-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogWarning("API: POST /activation/suspend - EpochId: {EpochId}, TraceId: {TraceId}",
            request.EpochId, traceId);

        await _auditTrail.LogAsync("Activation.API.SuspendRequested", new
        {
            traceId,
            request.EpochId,
            request.SuspendedBy,
            request.Reason,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _activationService.SuspendActivationAsync(request.EpochId, request.SuspendedBy, request.Reason);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Resume activation (SUSPENDED -> ACTIVE)
    /// </summary>
    /// <param name="request">Resume request</param>
    /// <returns>Activation response with ACTIVE state</returns>
    [HttpPost("resume")]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<ActivationResponse>> ResumeActivation([FromBody] ResumeRequest request)
    {
        var traceId = $"ACT-RESUME-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation("API: POST /activation/resume - EpochId: {EpochId}, TraceId: {TraceId}",
            request.EpochId, traceId);

        await _auditTrail.LogAsync("Activation.API.ResumeRequested", new
        {
            traceId,
            request.EpochId,
            request.ResumedBy,
            request.Reason,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _activationService.ResumeActivationAsync(request.EpochId, request.ResumedBy, request.Reason);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Deactivate epoch (ACTIVE/SUSPENDED -> DEACTIVATED)
    /// </summary>
    /// <param name="request">Deactivate request</param>
    /// <returns>Activation response with DEACTIVATED state</returns>
    [HttpPost("deactivate")]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ActivationResponse), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<ActivationResponse>> DeactivateEpoch([FromBody] DeactivateRequest request)
    {
        var traceId = $"ACT-DEACTIVATE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogWarning("API: POST /activation/deactivate - EpochId: {EpochId}, TraceId: {TraceId}",
            request.EpochId, traceId);

        await _auditTrail.LogAsync("Activation.API.DeactivateRequested", new
        {
            traceId,
            request.EpochId,
            request.DeactivatedBy,
            request.Reason,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _activationService.DeactivateAsync(request.EpochId, request.DeactivatedBy, request.Reason);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }
}

public class PostingAllowedResponse
{
    public string EpochId { get; set; } = string.Empty;
    public bool PostingAllowed { get; set; }
    public DateTime CheckedAtUtc { get; set; }
}

public class SuspendRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string SuspendedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}

public class ResumeRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string ResumedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}

public class DeactivateRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string DeactivatedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}
