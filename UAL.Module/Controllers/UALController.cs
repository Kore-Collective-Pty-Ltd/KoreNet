using Microsoft.AspNetCore.Mvc;
using UAL.Module.Services;
using Common.Fabric.Services;

namespace UAL.Module.Controllers;

/// <summary>
/// UAL Controller - REST API endpoints for the Universal Abstraction Layer
/// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
/// </summary>
[ApiController]
[Route("api/[controller]")]
public class UALController : ControllerBase
{
    private readonly ILogger<UALController> _logger;
    private readonly IUALModuleService _ualModuleService;
    private readonly IUniversalAbstractionLayer _ual;

    public UALController(
        ILogger<UALController> logger,
        IUALModuleService ualModuleService,
        IUniversalAbstractionLayer ual)
    {
        _logger = logger;
        _ualModuleService = ualModuleService;
        _ual = ual;
    }

    /// <summary>
    /// Execute a UAL operation
    /// </summary>
    [HttpPost("execute")]
    public async Task<ActionResult<UALModuleResult>> ExecuteOperation(
        [FromBody] UALModuleRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Executing operation {Operation}", request.Operation);
        var result = await _ualModuleService.ProcessAsync(request, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Execute a batch of UAL operations
    /// </summary>
    [HttpPost("execute-batch")]
    public async Task<ActionResult<UALBatchResult>> ExecuteBatch(
        [FromBody] List<UALOperationRequest> requests,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Executing batch of {Count} operations", requests.Count);
        var result = await _ual.ExecuteBatchOperationsAsync(requests, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Process a payment through UAL
    /// </summary>
    [HttpPost("payment")]
    public async Task<ActionResult<UALPaymentResult>> ProcessPayment(
        [FromBody] UALPaymentRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Processing payment {PaymentId}", request.PaymentId);

        // TRUTH-ADOPT: durable internal-outcome decision + payment-identity
        // dedupe before the UAL payment call. Fail closed on denial.
        var instructionHash = UALTruthGuards.PaymentInstructionHash(request);
        var paymentKey = string.IsNullOrWhiteSpace(request.PaymentId)
            ? $"UAL-PAY-{instructionHash[..16]}"
            : request.PaymentId;
        string? truthExecutionId = null;
        var truthGate = await UALTruthGuards.GateAsync(
            paymentKey, "UAL.Payment.Processing", "SUBMIT_PAYMENT",
            instructionHash, request.Amount, request.Currency, cancellationToken);
        if (!truthGate.Granted)
        {
            return BadRequest(new UALPaymentResult
            {
                Success = false,
                PaymentId = request.PaymentId,
                ErrorMessage = $"Settlement-truth gate denied submission: {truthGate.Detail}"
            });
        }
        truthExecutionId = truthGate.ExecutionId;

        var result = await _ual.ProcessPaymentAsync(request, cancellationToken);
        if (result.Success)
        {
            // TRUTH-ADOPT: UAL acceptance is a TransportAck fact only.
            await UALTruthGuards.RecordTransportAckAsync(
                paymentKey, request.Amount, request.Currency, instructionHash,
                result.TransactionHash ?? result.PaymentId, cancellationToken);
            await UALTruthGuards.CompleteAsync(truthExecutionId, instructionHash, cancellationToken);
        }
        else
        {
            await UALTruthGuards.MarkFailedAsync(truthExecutionId, cancellationToken);
        }
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Get payment status
    /// </summary>
    [HttpGet("payment/{paymentId}/status")]
    public async Task<ActionResult<UALPaymentStatus>> GetPaymentStatus(
        string paymentId,
        CancellationToken cancellationToken)
    {
        var result = await _ual.GetPaymentStatusAsync(paymentId, cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Initiate a settlement through UAL
    /// </summary>
    [HttpPost("settlement")]
    public async Task<ActionResult<UALSettlementResult>> InitiateSettlement(
        [FromBody] UALSettlementRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Initiating settlement {SettlementId}", request.SettlementId);

        // TRUTH-ADOPT: durable internal-outcome decision + payment-identity
        // dedupe before the UAL settlement call. Fail closed on denial.
        var instructionHash = UALTruthGuards.SettlementInstructionHash(request);
        var settlementKey = string.IsNullOrWhiteSpace(request.SettlementId)
            ? $"UAL-SETTLE-{instructionHash[..16]}"
            : request.SettlementId;
        string? truthExecutionId = null;
        var truthGate = await UALTruthGuards.GateAsync(
            settlementKey, "UAL.Settlement.Initiation", "INITIATE_SETTLEMENT",
            instructionHash, request.Amount, request.Currency, cancellationToken);
        if (!truthGate.Granted)
        {
            return BadRequest(new UALSettlementResult
            {
                Success = false,
                SettlementId = request.SettlementId,
                ErrorMessage = $"Settlement-truth gate denied submission: {truthGate.Detail}"
            });
        }
        truthExecutionId = truthGate.ExecutionId;

        var result = await _ual.InitiateSettlementAsync(request, cancellationToken);
        if (result.Success)
        {
            // TRUTH-ADOPT: UAL acceptance is a TransportAck fact only — the
            // UAL-reported settlement fields are downstream claims, not
            // independently evidenced beneficiary credit.
            await UALTruthGuards.RecordTransportAckAsync(
                settlementKey, request.Amount, request.Currency, instructionHash,
                result.TransactionHash ?? result.SettlementId, cancellationToken);
            await UALTruthGuards.CompleteAsync(truthExecutionId, instructionHash, cancellationToken);
        }
        else
        {
            await UALTruthGuards.MarkFailedAsync(truthExecutionId, cancellationToken);
        }
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Get settlement status
    /// </summary>
    [HttpGet("settlement/{settlementId}/status")]
    public async Task<ActionResult<UALSettlementStatus>> GetSettlementStatus(
        string settlementId,
        CancellationToken cancellationToken)
    {
        var result = await _ual.GetSettlementStatusAsync(settlementId, cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Create an escrow through UAL
    /// </summary>
    [HttpPost("escrow")]
    public async Task<ActionResult<UALEscrowResult>> CreateEscrow(
        [FromBody] UALEscrowRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Creating escrow for {Amount} {Currency}", request.Amount, request.Currency);
        var result = await _ual.CreateEscrowAsync(request, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Release an escrow through UAL
    /// </summary>
    [HttpPost("escrow/{escrowId}/release")]
    public async Task<ActionResult<UALEscrowReleaseResult>> ReleaseEscrow(
        string escrowId,
        [FromBody] List<string> signerIds,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Releasing escrow {EscrowId}", escrowId);
        var result = await _ual.ReleaseEscrowAsync(escrowId, signerIds, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Authenticate a request through UAL
    /// </summary>
    [HttpPost("authenticate")]
    public async Task<ActionResult<UALAuthResult>> Authenticate(
        [FromBody] UALAuthRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Authenticating request for signer {SignerId}", request.SignerId);
        var result = await _ual.AuthenticateAsync(request, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Validate multi-signature through UAL
    /// </summary>
    [HttpPost("validate-multisig")]
    public async Task<ActionResult<UALMultiSigResult>> ValidateMultiSignature(
        [FromBody] UALMultiSigRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Validating multi-signature with {Count} signatures", request.Signatures.Count);
        var result = await _ual.ValidateMultiSignatureAsync(request, cancellationToken);
        return result.IsValid ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Get system dashboard through UAL
    /// </summary>
    [HttpGet("dashboard")]
    public async Task<ActionResult<UALDashboardData>> GetDashboard(CancellationToken cancellationToken)
    {
        var result = await _ual.GetSystemDashboardAsync(cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Get system health through UAL
    /// </summary>
    [HttpGet("system-health")]
    public async Task<ActionResult<UALHealthData>> GetSystemHealth(CancellationToken cancellationToken)
    {
        var result = await _ual.GetSystemHealthAsync(cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Trace a transaction through UAL
    /// </summary>
    [HttpGet("trace/{transactionId}")]
    public async Task<ActionResult<UALTransactionTrace>> TraceTransaction(
        string transactionId,
        CancellationToken cancellationToken)
    {
        var result = await _ual.TraceTransactionAsync(transactionId, cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Validate compliance through UAL
    /// </summary>
    [HttpPost("compliance/validate")]
    public async Task<ActionResult<UALComplianceResult>> ValidateCompliance(
        [FromBody] UALComplianceRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Validating compliance for entity {EntityId}", request.EntityId);
        var result = await _ual.ValidateComplianceAsync(request, cancellationToken);
        return result.IsCompliant ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Generate compliance report through UAL
    /// </summary>
    [HttpGet("compliance/report")]
    public async Task<ActionResult<UALComplianceReport>> GenerateComplianceReport(
        [FromQuery] DateTime startDate,
        [FromQuery] DateTime endDate,
        CancellationToken cancellationToken)
    {
        var result = await _ual.GenerateComplianceReportAsync(startDate, endDate, cancellationToken);
        return Ok(result);
    }

    /// <summary>
    /// Reconcile an entity through UAL
    /// </summary>
    [HttpPost("reconcile")]
    public async Task<ActionResult<UALReconciliationResult>> Reconcile(
        [FromQuery] string entityId,
        [FromQuery] UALEntityType entityType,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Reconciling {EntityType} {EntityId}", entityType, entityId);
        var result = await _ual.ReconcileAsync(entityId, entityType, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Reconcile a batch of entities through UAL
    /// </summary>
    [HttpPost("reconcile-batch")]
    public async Task<ActionResult<UALBatchReconciliationResult>> ReconcileBatch(
        [FromBody] List<string> entityIds,
        [FromQuery] UALEntityType entityType,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Reconciling batch of {Count} {EntityType} entities", entityIds.Count, entityType);
        var result = await _ual.ReconcileBatchAsync(entityIds, entityType, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Broadcast to ULL through UAL
    /// </summary>
    [HttpPost("broadcast")]
    public async Task<ActionResult<UALBroadcastResult>> BroadcastToULL(
        [FromQuery] string entityId,
        [FromQuery] UALEntityType entityType,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Broadcasting {EntityType} {EntityId} to ULL", entityType, entityId);
        var result = await _ual.BroadcastToULLAsync(entityId, entityType, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Orchestrate a workflow through UAL
    /// </summary>
    [HttpPost("orchestrate")]
    public async Task<ActionResult<UALOrchestrationResult>> OrchestrateWorkflow(
        [FromBody] UALWorkflowRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("UAL: Orchestrating workflow {WorkflowType}", request.WorkflowType);
        var result = await _ual.OrchestrateWorkflowAsync(request, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Get UAL module health
    /// </summary>
    [HttpGet("module-health")]
    public async Task<ActionResult<UALModuleHealthResult>> GetModuleHealth()
    {
        var result = await _ualModuleService.GetHealthAsync();
        return Ok(result);
    }

    /// <summary>
    /// Get UAL module capabilities
    /// </summary>
    [HttpGet("capabilities")]
    public async Task<ActionResult<UALModuleCapabilities>> GetCapabilities()
    {
        var result = await _ualModuleService.GetCapabilitiesAsync();
        return Ok(result);
    }
}
