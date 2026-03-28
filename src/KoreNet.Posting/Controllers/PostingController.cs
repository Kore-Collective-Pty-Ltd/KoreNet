using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.Posting.Models;
using KoreNet.Posting.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.Posting.Controllers;

/// <summary>
/// Phase 2: Posting API Controller
/// Version: 7777.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// Endpoints:
/// - POST /posting/apply - Apply a posting entry (debit or credit)
/// - POST /posting/check-admissibility - Check if posting is admissible
/// - GET /posting/balance/{vaultId}/{epochId} - Get balance snapshot
/// - POST /posting/reconcile - Reconcile vault balance
/// - GET /posting/history - Get posting history
/// - GET /posting/{postingId} - Get specific posting
/// - GET /posting/verify-chain/{vaultId}/{epochId} - Verify hash chain integrity
/// </summary>
[ApiController]
[Route("api/[controller]")]
[Produces("application/json")]
public class PostingController : ControllerBase
{
    private readonly IPostingEngine _postingEngine;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly ILogger<PostingController> _logger;

    public PostingController(
        IPostingEngine postingEngine,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        ILogger<PostingController> logger)
    {
        _postingEngine = postingEngine;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _logger = logger;
    }

    /// <summary>
    /// Apply a posting entry (debit or credit)
    /// Posting only allowed in ACTIVE state
    /// </summary>
    /// <param name="request">Posting apply request</param>
    /// <returns>Posting response with balance changes</returns>
    [HttpPost("apply")]
    [ProducesResponseType(typeof(PostingResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(PostingResponse), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public async Task<ActionResult<PostingResponse>> ApplyPosting([FromBody] PostingApplyRequest request)
    {
        var traceId = $"POST-APPLY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: POST /posting/apply - VaultId: {VaultId}, Type: {Type}, Amount: {Amount} {Currency}, TraceId: {TraceId}",
            request.VaultId, request.Type, request.Amount, request.Currency, traceId);

        if (string.IsNullOrEmpty(request.VaultId))
        {
            return BadRequest(new PostingResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "VaultId is required"
            });
        }

        if (string.IsNullOrEmpty(request.EpochId))
        {
            return BadRequest(new PostingResponse
            {
                Success = false,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "EpochId is required"
            });
        }

        if (request.Amount <= 0)
        {
            return BadRequest(new PostingResponse
            {
                Success = false,
                ErrorCode = "INVALID_AMOUNT",
                ErrorMessage = "Amount must be greater than zero"
            });
        }

        if (!SupportedCurrencies.IsSupported(request.Currency))
        {
            return BadRequest(new PostingResponse
            {
                Success = false,
                ErrorCode = "UNSUPPORTED_CURRENCY",
                ErrorMessage = $"Currency {request.Currency} is not supported. Supported: {string.Join(", ", SupportedCurrencies.All)}"
            });
        }

        await _auditTrail.LogAsync("Posting.API.ApplyRequested", new
        {
            traceId,
            request.VaultId,
            request.EpochId,
            request.TransactionId,
            type = request.Type.ToString(),
            request.Amount,
            request.Currency,
            postedBy = request.PostedBy,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _postingEngine.ApplyPostingAsync(request);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Check if a posting is admissible before applying
    /// </summary>
    /// <param name="request">Admissibility check request</param>
    /// <returns>Admissibility check response</returns>
    [HttpPost("check-admissibility")]
    [ProducesResponseType(typeof(AdmissibilityCheckResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(AdmissibilityCheckResponse), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<AdmissibilityCheckResponse>> CheckAdmissibility([FromBody] AdmissibilityCheckRequest request)
    {
        var traceId = $"POST-ADMIS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: POST /posting/check-admissibility - VaultId: {VaultId}, Type: {Type}, Amount: {Amount} {Currency}, TraceId: {TraceId}",
            request.VaultId, request.Type, request.Amount, request.Currency, traceId);

        if (string.IsNullOrEmpty(request.VaultId) || string.IsNullOrEmpty(request.EpochId))
        {
            return BadRequest(new AdmissibilityCheckResponse
            {
                IsAdmissible = false,
                Admissibility = PostingAdmissibility.REJECTED,
                RejectionReason = "VaultId and EpochId are required"
            });
        }

        var result = await _postingEngine.CheckAdmissibilityAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Get current balance snapshot for a vault
    /// </summary>
    /// <param name="vaultId">Vault identifier</param>
    /// <param name="epochId">Epoch identifier</param>
    /// <returns>Balance snapshot</returns>
    [HttpGet("balance/{vaultId}/{epochId}")]
    [ProducesResponseType(typeof(BalanceSnapshot), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<ActionResult<BalanceSnapshot>> GetBalanceSnapshot(string vaultId, string epochId)
    {
        var traceId = $"POST-BAL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: GET /posting/balance/{VaultId}/{EpochId}, TraceId: {TraceId}",
            vaultId, epochId, traceId);

        var result = await _postingEngine.GetBalanceSnapshotAsync(vaultId, epochId);
        return Ok(result);
    }

    /// <summary>
    /// Reconcile vault balance against expected value
    /// </summary>
    /// <param name="request">Reconciliation request</param>
    /// <returns>Reconciliation response</returns>
    [HttpPost("reconcile")]
    [ProducesResponseType(typeof(ReconciliationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ReconciliationResponse), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<ReconciliationResponse>> Reconcile([FromBody] ReconciliationRequest request)
    {
        var traceId = $"POST-RECON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: POST /posting/reconcile - VaultId: {VaultId}, Expected: {Expected} {Currency}, TraceId: {TraceId}",
            request.VaultId, request.ExpectedBalance, request.Currency, traceId);

        if (string.IsNullOrEmpty(request.VaultId) || string.IsNullOrEmpty(request.EpochId))
        {
            return BadRequest(new ReconciliationResponse
            {
                Success = false,
                Status = ReconciliationStatus.RECONCILIATION_ERROR,
                ErrorCode = "INVALID_REQUEST",
                ErrorMessage = "VaultId and EpochId are required"
            });
        }

        await _auditTrail.LogAsync("Posting.API.ReconcileRequested", new
        {
            traceId,
            request.VaultId,
            request.EpochId,
            request.ExpectedBalance,
            request.Currency,
            reconciledBy = request.ReconciledBy,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var result = await _postingEngine.ReconcileAsync(request);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get posting history for a vault
    /// </summary>
    /// <param name="vaultId">Vault identifier</param>
    /// <param name="epochId">Optional epoch identifier</param>
    /// <param name="fromDate">Optional start date filter</param>
    /// <param name="toDate">Optional end date filter</param>
    /// <param name="type">Optional posting type filter</param>
    /// <param name="limit">Maximum number of records (default: 100)</param>
    /// <param name="offset">Offset for pagination (default: 0)</param>
    /// <returns>Posting history response</returns>
    [HttpGet("history")]
    [ProducesResponseType(typeof(PostingHistoryResponse), StatusCodes.Status200OK)]
    public async Task<ActionResult<PostingHistoryResponse>> GetPostingHistory(
        [FromQuery] string vaultId,
        [FromQuery] string? epochId = null,
        [FromQuery] DateTime? fromDate = null,
        [FromQuery] DateTime? toDate = null,
        [FromQuery] PostingType? type = null,
        [FromQuery] int limit = 100,
        [FromQuery] int offset = 0)
    {
        var traceId = $"POST-HIST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: GET /posting/history - VaultId: {VaultId}, Limit: {Limit}, Offset: {Offset}, TraceId: {TraceId}",
            vaultId, limit, offset, traceId);

        if (string.IsNullOrEmpty(vaultId))
        {
            return BadRequest(new PostingHistoryResponse
            {
                VaultId = string.Empty,
                Entries = new List<PostingEntry>(),
                TotalCount = 0,
                ReturnedCount = 0,
                HasMore = false
            });
        }

        var request = new PostingHistoryRequest
        {
            VaultId = vaultId,
            EpochId = epochId,
            FromDate = fromDate,
            ToDate = toDate,
            Type = type,
            Limit = Math.Min(limit, 1000),
            Offset = offset
        };

        var result = await _postingEngine.GetPostingHistoryAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Get a specific posting entry by ID
    /// </summary>
    /// <param name="postingId">Posting identifier</param>
    /// <returns>Posting entry</returns>
    [HttpGet("{postingId}")]
    [ProducesResponseType(typeof(PostingEntry), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<ActionResult<PostingEntry>> GetPosting(string postingId)
    {
        var traceId = $"POST-GET-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: GET /posting/{PostingId}, TraceId: {TraceId}",
            postingId, traceId);

        var result = await _postingEngine.GetPostingByIdAsync(postingId);

        if (result == null)
        {
            return NotFound(new { message = $"Posting {postingId} not found" });
        }

        return Ok(result);
    }

    /// <summary>
    /// Verify hash chain integrity for a vault
    /// </summary>
    /// <param name="vaultId">Vault identifier</param>
    /// <param name="epochId">Epoch identifier</param>
    /// <returns>Hash chain verification result</returns>
    [HttpGet("verify-chain/{vaultId}/{epochId}")]
    [ProducesResponseType(typeof(HashChainVerificationResponse), StatusCodes.Status200OK)]
    public async Task<ActionResult<HashChainVerificationResponse>> VerifyHashChain(string vaultId, string epochId)
    {
        var traceId = $"POST-VERIFY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        Response.Headers["x-sentinel-trace"] = traceId;

        _logger.LogInformation(
            "API: GET /posting/verify-chain/{VaultId}/{EpochId}, TraceId: {TraceId}",
            vaultId, epochId, traceId);

        await _auditTrail.LogAsync("Posting.API.VerifyChainRequested", new
        {
            traceId,
            vaultId,
            epochId,
            clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            timestamp = DateTime.UtcNow
        });

        var isValid = await _postingEngine.VerifyHashChainAsync(vaultId, epochId);

        return Ok(new HashChainVerificationResponse
        {
            VaultId = vaultId,
            EpochId = epochId,
            IsValid = isValid,
            VerifiedAtUtc = DateTime.UtcNow,
            TraceId = traceId
        });
    }
}

public class HashChainVerificationResponse
{
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public DateTime VerifiedAtUtc { get; set; }
    public string TraceId { get; set; } = string.Empty;
}
