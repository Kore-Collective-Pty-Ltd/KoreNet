using Microsoft.AspNetCore.Mvc;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Services;

namespace KoreNet.SAPaymentVisibility.Module.Controllers;

[ApiController]
[Route("api/v1/sa-visibility")]
[Produces("application/json")]
public class SAPaymentVisibilityController : ControllerBase
{
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly ISamosReconciliationService _samosService;
    private readonly ILedgerPostingVerificationService _ledgerService;
    private readonly IComplianceHoldDetectionService _complianceService;
    private readonly IValueDateValidationService _valueDateService;
    private readonly IChannelSyncValidationService _channelSyncService;
    private readonly ISuspenseAccountDetectionService _suspenseService;
    private readonly IBankservAfricaReturnReasonParser _returnReasonParser;
    private readonly IImmutableAuditLogger _auditLogger;

    public SAPaymentVisibilityController(
        ISAPaymentVisibilityStateService stateService,
        ISamosReconciliationService samosService,
        ILedgerPostingVerificationService ledgerService,
        IComplianceHoldDetectionService complianceService,
        IValueDateValidationService valueDateService,
        IChannelSyncValidationService channelSyncService,
        ISuspenseAccountDetectionService suspenseService,
        IBankservAfricaReturnReasonParser returnReasonParser,
        IImmutableAuditLogger auditLogger)
    {
        _stateService = stateService;
        _samosService = samosService;
        _ledgerService = ledgerService;
        _complianceService = complianceService;
        _valueDateService = valueDateService;
        _channelSyncService = channelSyncService;
        _suspenseService = suspenseService;
        _returnReasonParser = returnReasonParser;
        _auditLogger = auditLogger;
    }

    /// <summary>
    /// Initiate.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("initiate")]
    public async Task<ActionResult<SAPaymentVisibilityEntry>> Initiate([FromBody] SAPaymentInitiationRequest request, CancellationToken ct)
    {
        var entry = await _stateService.InitiateAsync(request, ct);
        return CreatedAtAction(nameof(GetByKoreId), new { koreId = entry.KoreId }, entry);
    }

    /// <summary>
    /// Get By Kore Id.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{koreId}")]
    public async Task<ActionResult<SAPaymentVisibilityEntry>> GetByKoreId(string koreId, CancellationToken ct)
    {
        var entry = await _stateService.GetByKoreIdAsync(koreId, ct);
        if (entry == null) return NotFound();
        return Ok(entry);
    }

    /// <summary>
    /// Transition.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/transition")]
    public async Task<ActionResult<SAPaymentVisibilityEntry>> Transition(
        string koreId,
        [FromBody] TransitionRequest request,
        CancellationToken ct)
    {
        var entry = await _stateService.TransitionAsync(koreId, request.TargetState, request.Trigger, request.Metadata, ct);
        return Ok(entry);
    }

    /// <summary>
    /// Get History.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{koreId}/history")]
    public async Task<ActionResult<List<SAPaymentStateTransition>>> GetHistory(string koreId, CancellationToken ct)
    {
        var history = await _stateService.GetTransitionHistoryAsync(koreId, ct);
        return Ok(history);
    }

    /// <summary>
    /// Get By State.
    /// </summary>
    /// <param name="state">The state parameter.</param>
    /// <param name="rail">The rail parameter.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("by-state/{state}")]
    public async Task<ActionResult<List<SAPaymentVisibilityEntry>>> GetByState(
        SAPaymentState state,
        [FromQuery] PasaRailType? rail,
        [FromQuery] int limit = 100,
        CancellationToken ct = default)
    {
        var entries = await _stateService.GetByStateAsync(state, rail, limit, ct);
        return Ok(entries);
    }

    /// <summary>
    /// Reconcile Samos.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/samos-reconcile")]
    public async Task<ActionResult<SamosReconciliationRecord>> ReconcileSamos(
        string koreId,
        [FromBody] SamosReconcileRequest request,
        CancellationToken ct)
    {
        var record = await _samosService.ReconcileSettlementAsync(koreId, request.SamosReference, request.Amount, request.SettlementDate, ct);
        return Ok(record);
    }

    /// <summary>
    /// Get Unmatched Samos.
    /// </summary>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("samos/unmatched")]
    public async Task<ActionResult<List<SamosReconciliationRecord>>> GetUnmatchedSamos(
        [FromQuery] int maxAgeHours = 72,
        CancellationToken ct = default)
    {
        var records = await _samosService.GetUnmatchedRecordsAsync(maxAgeHours, ct);
        return Ok(records);
    }

    /// <summary>
    /// Run Batch Samos Reconciliation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("samos/batch-reconcile")]
    public async Task<ActionResult> RunBatchSamosReconciliation([FromBody] BatchReconcileRequest request, CancellationToken ct)
    {
        await _samosService.RunBatchReconciliationAsync(request.SettlementDate, ct);
        return Accepted();
    }

    /// <summary>
    /// Verify Posting.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="postingData">The postingData parameter.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/verify-posting")]
    public async Task<ActionResult<LedgerVerificationResult>> VerifyPosting(
        string koreId,
        [FromBody] LedgerPostingData postingData,
        CancellationToken ct)
    {
        postingData.KoreId = koreId;
        var result = await _ledgerService.VerifyPostingAsync(koreId, postingData, ct);
        return Ok(result);
    }

    /// <summary>
    /// Compliance Screen.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="screeningData">The screeningData parameter.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/compliance-screen")]
    public async Task<ActionResult<ComplianceHoldResult>> ComplianceScreen(
        string koreId,
        [FromBody] ComplianceScreeningData screeningData,
        CancellationToken ct)
    {
        var result = await _complianceService.DetectAndApplyHoldAsync(koreId, screeningData, ct);
        return Ok(result);
    }

    /// <summary>
    /// Release Compliance Hold.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/compliance-release")]
    public async Task<ActionResult<SAPaymentVisibilityEntry>> ReleaseComplianceHold(
        string koreId,
        [FromBody] ComplianceReleaseRequest request,
        CancellationToken ct)
    {
        var entry = await _complianceService.ReleaseHoldAsync(koreId, request.ReleasedBy, request.ReleaseReason, ct);
        return Ok(entry);
    }

    /// <summary>
    /// Get Active Holds.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("compliance/active-holds")]
    public async Task<ActionResult<List<SAPaymentVisibilityEntry>>> GetActiveHolds(CancellationToken ct)
    {
        var holds = await _complianceService.GetActiveHoldsAsync(ct);
        return Ok(holds);
    }

    /// <summary>
    /// Get Overdue Holds.
    /// </summary>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("compliance/overdue-holds")]
    public async Task<ActionResult<List<SAPaymentVisibilityEntry>>> GetOverdueHolds(
        [FromQuery] int thresholdMinutes = 120,
        CancellationToken ct = default)
    {
        var holds = await _complianceService.GetOverdueHoldsAsync(thresholdMinutes, ct);
        return Ok(holds);
    }

    /// <summary>
    /// Validate Value Date.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-value-date")]
    public ActionResult<ValueDateValidationResult> ValidateValueDate([FromBody] ValueDateValidateRequest request)
    {
        var result = _valueDateService.Validate(request.ValueDate, request.Rail, request.SubmissionTimestamp);
        return Ok(result);
    }

    /// <summary>
    /// Validate Channel Sync.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="channelData">The channelData parameter.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/channel-sync")]
    public async Task<ActionResult<ChannelSyncResult>> ValidateChannelSync(
        string koreId,
        [FromBody] ChannelStateData channelData,
        CancellationToken ct)
    {
        var result = await _channelSyncService.ValidateAsync(koreId, channelData, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get Channel Divergences.
    /// </summary>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("channel-sync/divergences")]
    public async Task<ActionResult<List<ChannelSyncDivergence>>> GetChannelDivergences(
        [FromQuery] int maxAgeHours = 24,
        CancellationToken ct = default)
    {
        var divergences = await _channelSyncService.DetectDivergencesAsync(maxAgeHours, ct);
        return Ok(divergences);
    }

    /// <summary>
    /// Mark Reconciled.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/mark-reconciled")]
    public async Task<ActionResult<SAPaymentVisibilityEntry>> MarkReconciled(string koreId, CancellationToken ct)
    {
        var entry = await _channelSyncService.MarkReconciledAsync(koreId, ct);
        return Ok(entry);
    }

    /// <summary>
    /// Check Suspense.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="checkData">The checkData parameter.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{koreId}/suspense-check")]
    public async Task<ActionResult<SuspenseDetectionResult>> CheckSuspense(
        string koreId,
        [FromBody] SuspenseCheckData checkData,
        CancellationToken ct)
    {
        var result = await _suspenseService.DetectAsync(koreId, checkData, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get Unresolved Suspense.
    /// </summary>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("suspense/unresolved")]
    public async Task<ActionResult<List<SuspenseDetectionRecord>>> GetUnresolvedSuspense(
        [FromQuery] int maxAgeHours = 72,
        CancellationToken ct = default)
    {
        var records = await _suspenseService.GetUnresolvedAsync(maxAgeHours, ct);
        return Ok(records);
    }

    /// <summary>
    /// Resolve Suspense.
    /// </summary>
    /// <param name="detectionId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("suspense/{detectionId}/resolve")]
    public async Task<ActionResult<SuspenseDetectionRecord>> ResolveSuspense(
        long detectionId,
        [FromBody] SuspenseResolveRequest request,
        CancellationToken ct)
    {
        var record = await _suspenseService.ResolveAsync(detectionId, request.ResolutionAction, ct);
        return Ok(record);
    }

    /// <summary>
    /// Parse Return Code.
    /// </summary>
    /// <param name="code">The code parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("return-code/{code}")]
    public ActionResult<BankservAfricaReturnCode> ParseReturnCode(string code)
    {
        var result = _returnReasonParser.ParseReturnCode(code);
        return Ok(result);
    }

    /// <summary>
    /// Get Audit Trail.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{koreId}/audit-trail")]
    public async Task<ActionResult<List<SAPaymentAuditRecord>>> GetAuditTrail(string koreId, CancellationToken ct)
    {
        var trail = await _auditLogger.GetAuditTrailAsync(koreId, ct);
        return Ok(trail);
    }

    /// <summary>
    /// Verify Audit Chain.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{koreId}/verify-audit-chain")]
    public async Task<ActionResult<AuditChainResult>> VerifyAuditChain(string koreId, CancellationToken ct)
    {
        var valid = await _auditLogger.VerifyHashChainAsync(koreId, ct);
        return Ok(new AuditChainResult { KoreId = koreId, ChainValid = valid });
    }

    /// <summary>
    /// Verify Full Hash Chain.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{koreId}/verify-full-hash-chain")]
    public async Task<ActionResult<HashChainVerificationReport>> VerifyFullHashChain(string koreId, CancellationToken ct)
    {
        var report = await _ledgerService.VerifyFullHashChainAsync(koreId, ct);
        return Ok(report);
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public ActionResult Health() => Ok(new { status = "healthy", service = "sa-payment-visibility", version = "77.7.7" });
}

public sealed class TransitionRequest
{
    public SAPaymentState TargetState { get; set; }
    public string Trigger { get; set; } = string.Empty;
    public Dictionary<string, object>? Metadata { get; set; }
}

public sealed class SamosReconcileRequest
{
    public string SamosReference { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateOnly SettlementDate { get; set; }
}

public sealed class BatchReconcileRequest
{
    public DateOnly SettlementDate { get; set; }
}

public sealed class ComplianceReleaseRequest
{
    public string ReleasedBy { get; set; } = string.Empty;
    public string ReleaseReason { get; set; } = string.Empty;
}

public sealed class ValueDateValidateRequest
{
    public DateOnly ValueDate { get; set; }
    public PasaRailType Rail { get; set; }
    public DateTime? SubmissionTimestamp { get; set; }
}

public sealed class SuspenseResolveRequest
{
    public string ResolutionAction { get; set; } = string.Empty;
}

public sealed class AuditChainResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool ChainValid { get; set; }
}
