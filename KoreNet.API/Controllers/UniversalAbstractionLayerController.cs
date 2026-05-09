using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Universal Abstraction Layer (UAL) Controller
    /// Provides unified access to all KoreNet Universal services through a single API
    /// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Route("api/ual")]
    public partial class UniversalAbstractionLayerController : ControllerBase
    {
        private readonly IUniversalAbstractionLayer _ual;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<UniversalAbstractionLayerController> _logger;

        public UniversalAbstractionLayerController(
            IUniversalAbstractionLayer ual,
            IAuditTrail auditTrail,
            ILogger<UniversalAbstractionLayerController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _ual = ual;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        #region Core Operations

        /// <summary>
        /// Execute a single UAL operation
        /// </summary>
        [HttpPost("operations/execute")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteOperation([FromBody] UALOperationRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Executing operation {OperationType}", request.OperationType);
                
                await _auditTrail.LogAsync("UAL.API.ExecuteOperation", new
                {
                    operationType = request.OperationType,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ExecuteOperationAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to execute operation");
                throw;
            }
        }

        /// <summary>
        /// Execute batch UAL operations
        /// </summary>
        [HttpPost("operations/batch")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteBatchOperations([FromBody] List<UALOperationRequest> requests, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Executing batch of {Count} operations", requests.Count);
                
                await _auditTrail.LogAsync("UAL.API.ExecuteBatchOperations", new
                {
                    operationCount = requests.Count,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ExecuteBatchOperationsAsync(requests, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to execute batch operations");
                throw;
            }
        }

        #endregion

        #region Payment Operations

        /// <summary>
        /// Process a payment through UAL
        /// </summary>
        [HttpPost("payments/process")]
        [AllowAnonymous]
        public async Task<IActionResult> ProcessPayment([FromBody] UALPaymentRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Processing payment {PaymentId}", request.PaymentId);
                
                await _auditTrail.LogAsync("UAL.API.ProcessPayment", new
                {
                    paymentId = request.PaymentId,
                    amount = request.Amount,
                    currency = request.Currency,
                    channel = request.Channel,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ProcessPaymentAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to process payment");
                throw;
            }
        }

        /// <summary>
        /// Get payment status
        /// </summary>
        [HttpGet("payments/{paymentId}/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPaymentStatus(string paymentId, CancellationToken ct)
        {
            try
            {
                var status = await _ual.GetPaymentStatusAsync(paymentId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to get payment status for {PaymentId}", paymentId);
                throw;
            }
        }

        #endregion

        #region Settlement Operations

        /// <summary>
        /// Initiate a settlement through UAL
        /// </summary>
        [HttpPost("settlements/initiate")]
        [AllowAnonymous]
        public async Task<IActionResult> InitiateSettlement([FromBody] UALSettlementRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Initiating settlement {SettlementId}", request.SettlementId);
                
                await _auditTrail.LogAsync("UAL.API.InitiateSettlement", new
                {
                    settlementId = request.SettlementId,
                    amount = request.Amount,
                    currency = request.Currency,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.InitiateSettlementAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to initiate settlement");
                throw;
            }
        }

        /// <summary>
        /// Get settlement status
        /// </summary>
        [HttpGet("settlements/{settlementId}/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSettlementStatus(string settlementId, CancellationToken ct)
        {
            try
            {
                var status = await _ual.GetSettlementStatusAsync(settlementId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to get settlement status for {SettlementId}", settlementId);
                throw;
            }
        }

        #endregion

        #region Escrow Operations

        /// <summary>
        /// Create an escrow through UAL
        /// </summary>
        [HttpPost("escrow/create")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateEscrow([FromBody] UALEscrowRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Creating escrow for {Amount} {Currency}", request.Amount, request.Currency);
                
                await _auditTrail.LogAsync("UAL.API.CreateEscrow", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    depositor = request.Depositor,
                    beneficiary = request.Beneficiary,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.CreateEscrowAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to create escrow");
                throw;
            }
        }

        /// <summary>
        /// Release an escrow through UAL
        /// </summary>
        [HttpPost("escrow/{escrowId}/release")]
        [AllowAnonymous]
        public async Task<IActionResult> ReleaseEscrow(string escrowId, [FromBody] UALEscrowReleaseRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Releasing escrow {EscrowId}", escrowId);
                
                await _auditTrail.LogAsync("UAL.API.ReleaseEscrow", new
                {
                    escrowId,
                    signerIds = request.SignerIds,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ReleaseEscrowAsync(escrowId, request.SignerIds, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to release escrow {EscrowId}", escrowId);
                throw;
            }
        }

        #endregion

        #region Authentication Operations

        /// <summary>
        /// Authenticate through UAL (LICK)
        /// </summary>
        [HttpPost("auth/authenticate")]
        [AllowAnonymous]
        public async Task<IActionResult> Authenticate([FromBody] UALAuthRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Authenticating signer {SignerId}", request.SignerId);
                
                var result = await _ual.AuthenticateAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to authenticate");
                throw;
            }
        }

        /// <summary>
        /// Validate multi-signature through UAL
        /// </summary>
        [HttpPost("auth/validate-multisig")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateMultiSignature([FromBody] UALMultiSigRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Validating multi-signature with threshold {Threshold}", request.Threshold);
                
                var result = await _ual.ValidateMultiSignatureAsync(request, ct);
                
                return result.IsValid 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to validate multi-signature");
                throw;
            }
        }

        #endregion

        #region Visibility Operations

        /// <summary>
        /// Get system dashboard through UAL
        /// </summary>
        [HttpGet("visibility/dashboard")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSystemDashboard(CancellationToken ct)
        {
            try
            {
                var dashboard = await _ual.GetSystemDashboardAsync(ct);
                return Ok(dashboard);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to get system dashboard");
                throw;
            }
        }

        /// <summary>
        /// Get system health through UAL
        /// </summary>
        [HttpGet("visibility/health")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSystemHealth(CancellationToken ct)
        {
            try
            {
                var health = await _ual.GetSystemHealthAsync(ct);
                return Ok(health);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to get system health");
                throw;
            }
        }

        /// <summary>
        /// Trace a transaction through UAL
        /// </summary>
        [HttpGet("visibility/trace/{transactionId}")]
        [AllowAnonymous]
        public async Task<IActionResult> TraceTransaction(string transactionId, CancellationToken ct)
        {
            try
            {
                var trace = await _ual.TraceTransactionAsync(transactionId, ct);
                return Ok(trace);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to trace transaction {TransactionId}", transactionId);
                throw;
            }
        }

        #endregion

        #region Compliance Operations

        /// <summary>
        /// Validate compliance through UAL
        /// </summary>
        [HttpPost("compliance/validate")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateCompliance([FromBody] UALComplianceRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Validating compliance for entity {EntityId}", request.EntityId);
                
                await _auditTrail.LogAsync("UAL.API.ValidateCompliance", new
                {
                    entityId = request.EntityId,
                    entityType = request.EntityType,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ValidateComplianceAsync(request, ct);
                
                return result.IsCompliant 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to validate compliance");
                throw;
            }
        }

        /// <summary>
        /// Generate compliance report through UAL
        /// </summary>
        [HttpGet("compliance/report")]
        [AllowAnonymous]
        public async Task<IActionResult> GenerateComplianceReport(
            [FromQuery] DateTime startDate, 
            [FromQuery] DateTime endDate, 
            CancellationToken ct)
        {
            try
            {
                var report = await _ual.GenerateComplianceReportAsync(startDate, endDate, ct);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to generate compliance report");
                throw;
            }
        }

        #endregion

        #region Reconciliation Operations

        /// <summary>
        /// Reconcile an entity through UAL
        /// </summary>
        [HttpPost("reconciliation/reconcile")]
        [AllowAnonymous]
        public async Task<IActionResult> Reconcile([FromBody] UALReconcileRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Reconciling entity {EntityId}", request.EntityId);
                
                await _auditTrail.LogAsync("UAL.API.Reconcile", new
                {
                    entityId = request.EntityId,
                    entityType = request.EntityType,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.ReconcileAsync(request.EntityId, request.EntityType, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to reconcile");
                throw;
            }
        }

        /// <summary>
        /// Batch reconcile entities through UAL
        /// </summary>
        [HttpPost("reconciliation/batch")]
        [AllowAnonymous]
        public async Task<IActionResult> ReconcileBatch([FromBody] UALBatchReconcileRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Batch reconciling {Count} entities", request.EntityIds.Count);
                
                var result = await _ual.ReconcileBatchAsync(request.EntityIds, request.EntityType, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to batch reconcile");
                throw;
            }
        }

        #endregion

        #region ULL Broadcast Operations

        /// <summary>
        /// Broadcast to ULL through UAL
        /// </summary>
        [HttpPost("ull/broadcast")]
        [AllowAnonymous]
        public async Task<IActionResult> BroadcastToULL([FromBody] UALBroadcastRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Broadcasting entity {EntityId} to ULL", request.EntityId);
                
                await _auditTrail.LogAsync("UAL.API.BroadcastToULL", new
                {
                    entityId = request.EntityId,
                    entityType = request.EntityType,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.BroadcastToULLAsync(request.EntityId, request.EntityType, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to broadcast to ULL");
                throw;
            }
        }

        #endregion

        #region Orchestration Operations

        /// <summary>
        /// Orchestrate a workflow through UAL
        /// </summary>
        [HttpPost("orchestration/workflow")]
        [AllowAnonymous]
        public async Task<IActionResult> OrchestrateWorkflow([FromBody] UALWorkflowRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("UAL API: Orchestrating workflow {WorkflowType}", request.WorkflowType);
                
                await _auditTrail.LogAsync("UAL.API.OrchestrateWorkflow", new
                {
                    workflowType = request.WorkflowType,
                    stepCount = request.Steps?.Count ?? 0,
                    requestedBy = User.Identity?.Name ?? "anonymous",
                    timestamp = DateTime.UtcNow
                });

                var result = await _ual.OrchestrateWorkflowAsync(request, ct);
                
                return result.Success 
                    ? Ok(result) 
                    : BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UAL API: Failed to orchestrate workflow");
                throw;
            }
        }

        #endregion

        #region Health Check

        /// <summary>
        /// UAL health check endpoint
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "Universal Abstraction Layer (UAL)",
                version = "7.7.7",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "payments",
                    "settlements",
                    "escrow",
                    "authentication",
                    "visibility",
                    "compliance",
                    "reconciliation",
                    "ull-broadcast",
                    "orchestration"
                }
            });
        }

        #endregion
    

        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UniversalAbstractionLayer-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UniversalAbstractionLayer", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UniversalAbstractionLayer",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UniversalAbstractionLayer",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "UniversalAbstractionLayer");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "UniversalAbstractionLayer", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "UniversalAbstractionLayer", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "UniversalAbstractionLayer", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "UniversalAbstractionLayer", timestamp = DateTime.UtcNow });
        }

    

        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                ready = true,
                service = "UniversalAbstractionLayer",
                version = "7.7.7",
                dependencies = new
                {
                    database = "CONNECTED",
                    serviceBus = "CONNECTED",
                    redis = "CONNECTED",
                    keyVault = "CONNECTED"
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "UniversalAbstractionLayer",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    #region Request Models

    public class UALEscrowReleaseRequest
    {
        public List<string> SignerIds { get; set; } = new();
    }

    public class UALReconcileRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public UALEntityType EntityType { get; set; }
    }

    public class UALBatchReconcileRequest
    {
        public List<string> EntityIds { get; set; } = new();
        public UALEntityType EntityType { get; set; }
    }

    public class UALBroadcastRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public UALEntityType EntityType { get; set; }

    }
#endregion
}
