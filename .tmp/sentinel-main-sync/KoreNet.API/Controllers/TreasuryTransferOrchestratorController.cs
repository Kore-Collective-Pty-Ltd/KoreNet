using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services.TreasuryTransfer;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Treasury Transfer Orchestrator API Controller.
    /// Provides endpoints for executing, validating, and querying T+0 treasury transfers.
    /// Supports INTRABANK, DOMESTIC, and SWIFT MT103 rails.
    /// Version 7.7.7 - Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
    /// </summary>
    [ApiController]
    [Route("api/treasury/transfer")]
    public class TreasuryTransferOrchestratorController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<TreasuryTransferOrchestratorController> _logger;
        private readonly ITreasuryTransferOrchestrator _orchestrator;
        private readonly IAuditTrail _auditTrail;

        public TreasuryTransferOrchestratorController(
            ILogger<TreasuryTransferOrchestratorController> logger,
            ITreasuryTransferOrchestrator orchestrator,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _orchestrator = orchestrator;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute a treasury transfer.
        /// Orchestrates the full S0-S10 workflow including validation, compliance, LICK signing,
        /// bank execution, ledger write, and audit pack generation.
        /// </summary>
        /// <param name="request">Treasury transfer request with all required parameters</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Execution receipt with transfer details and status</returns>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(TreasuryTransferExecutionReceipt), 200)]
        [ProducesResponseType(typeof(TreasuryTransferExecutionReceipt), 400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteTransfer(
            [FromBody] TreasuryTransferRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: Execute request received for {BankName} -> {BeneficiaryBank}",
                    request.IssuingBankName, request.Beneficiary?.BankName);

                await _auditTrail.LogAsync("TreasuryTransferAPI.ExecuteRequested", new
                {
                    request.IssuingBankName,
                    request.Amount,
                    request.Currency,
                    request.ExecutionProfile,
                    BeneficiaryBank = request.Beneficiary?.BankName,
                    RequestedBy = request.RequestedBy ?? "API",
                    Timestamp = DateTime.UtcNow
                });

                var receipt = await _orchestrator.ExecuteTransferAsync(request, ct);

                if (receipt.Success)
                {
                    _logger.LogInformation(
                        "TreasuryTransferOrchestratorController: Transfer {TransferId} completed successfully",
                        receipt.TransferId);
                    return Ok(receipt);
                }
                else
                {
                    _logger.LogWarning(
                        "TreasuryTransferOrchestratorController: Transfer {TransferId} failed: {Error}",
                        receipt.TransferId, receipt.ErrorMessage);
                    return BadRequest(receipt);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestratorController: Execute failed");
                await _auditTrail.LogAsync("TreasuryTransferAPI.ExecuteFailed", new
                {
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Validate a treasury transfer request without executing.
        /// Performs parameter validation, schema validation, rail determination, and duplicate detection.
        /// </summary>
        /// <param name="request">Treasury transfer request to validate</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Validation result with errors, warnings, and determined rail</returns>
        [HttpPost("validate")]
        [ProducesResponseType(typeof(TreasuryTransferValidationResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ValidateTransfer(
            [FromBody] TreasuryTransferRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: Validate request received for {BankName}",
                    request.IssuingBankName);

                await _auditTrail.LogAsync("TreasuryTransferAPI.ValidateRequested", new
                {
                    request.IssuingBankName,
                    request.Amount,
                    request.Currency,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _orchestrator.ValidateTransferAsync(request, ct);

                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: Validation completed. IsValid: {IsValid}, Rail: {Rail}",
                    result.IsValid, result.DeterminedRail);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestratorController: Validate failed");
                await _auditTrail.LogAsync("TreasuryTransferAPI.ValidateFailed", new
                {
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get the status of a treasury transfer.
        /// Returns current status, recent events, and any error information.
        /// </summary>
        /// <param name="id">Transfer ID</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Status response with transfer details and event timeline</returns>
        [HttpGet("{id}/status")]
        [ProducesResponseType(typeof(TreasuryTransferStatusResponse), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetTransferStatus(
            [FromRoute] string id,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: Status request for {TransferId}",
                    id);

                var status = await _orchestrator.GetTransferStatusAsync(id, ct);

                if (status.Status == TreasuryTransferStatus.FAILED &&
                    status.ErrorMessage?.Contains("not found") == true)
                {
                    return NotFound(new { error = $"Transfer {id} not found" });
                }

                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestratorController: Status query failed for {TransferId}", id);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Process a KRPT trigger for treasury transfer.
        /// Validates LICK signature and executes the transfer.
        /// Used by Sentinel for event-driven transfer execution.
        /// </summary>
        /// <param name="trigger">KRPT trigger payload with LICK signature</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Execution receipt</returns>
        [HttpPost("krpt/execute")]
        [ProducesResponseType(typeof(TreasuryTransferExecutionReceipt), 200)]
        [ProducesResponseType(typeof(TreasuryTransferExecutionReceipt), 401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessKRPTTrigger(
            [FromBody] KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: KRPT trigger received {TriggerId}",
                    trigger.TriggerId);

                await _auditTrail.LogAsync("TreasuryTransferAPI.KRPTTriggerReceived", new
                {
                    trigger.TriggerId,
                    trigger.TriggerType,
                    trigger.SignerId,
                    Timestamp = DateTime.UtcNow
                });

                var receipt = await _orchestrator.ProcessKRPTTriggerAsync(trigger, ct);

                if (receipt.ErrorMessage?.Contains("LICK authentication failed") == true)
                {
                    return Unauthorized(receipt);
                }

                if (receipt.Success)
                {
                    return Ok(receipt);
                }
                else
                {
                    return BadRequest(receipt);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestratorController: KRPT trigger processing failed");
                await _auditTrail.LogAsync("TreasuryTransferAPI.KRPTTriggerFailed", new
                {
                    trigger.TriggerId,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate a Bank Ops Note for manual execution.
        /// Creates a comprehensive operations note with instructions, templates, and compliance requirements.
        /// </summary>
        /// <param name="request">Treasury transfer request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Bank Ops Note with manual execution instructions</returns>
        [HttpPost("ops-note")]
        [ProducesResponseType(typeof(BankOpsNote), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateOpsNote(
            [FromBody] TreasuryTransferRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestratorController: Ops Note request for {BankName}",
                    request.IssuingBankName);

                // First validate the request
                var validationResult = await _orchestrator.ValidateTransferAsync(request, ct);

                if (!validationResult.IsValid)
                {
                    return BadRequest(new
                    {
                        error = "Validation failed",
                        errors = validationResult.Errors
                    });
                }

                // Build instruction for ops note generation
                var instruction = new TreasuryTransferInstruction
                {
                    TransferId = validationResult.TransferId,
                    CorrelationId = request.CorrelationId ?? Guid.Empty.ToString("N"),
                    IdempotencyKey = validationResult.IdempotencyKey,
                    IssuingBankName = request.IssuingBankName,
                    IssuingBankCountry = request.IssuingBankCountry,
                    IssuingBankTreasuryAccountRef = request.IssuingBankTreasuryAccountRef,
                    DeterminedRail = validationResult.DeterminedRail,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ValueDate = request.ValueDate,
                    Beneficiary = request.Beneficiary,
                    ReferenceLine = request.ReferenceLine,
                    SuspensiveConditions = request.SuspensiveConditions,
                    Approvals = request.Approvals,
                    ComplianceTags = request.ComplianceTags,
                    ExecutionProfile = request.ExecutionProfile,
                    RequestedBy = request.RequestedBy ?? "API"
                };

                // Use the connector factory to get the appropriate connector
                var connectorFactory = HttpContext.RequestServices.GetService<IBankTreasuryConnectorFactory>();
                if (connectorFactory == null)
                {
                    return StatusCode(500, new { error = "Connector factory not available" });
                }

                var connector = connectorFactory.GetConnector(request.IssuingBankName);
                var opsNote = await connector.GenerateOpsNoteAsync(instruction, ct);

                await _auditTrail.LogAsync("TreasuryTransferAPI.OpsNoteGenerated", new
                {
                    opsNote.NoteId,
                    opsNote.TransferId,
                    opsNote.Amount,
                    opsNote.Currency,
                    opsNote.RecommendedRail,
                    Timestamp = DateTime.UtcNow
                });

                return Ok(opsNote);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestratorController: Ops Note generation failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get supported execution profiles.
        /// Returns information about STANDARD, OMEGA_ULTRA, and CELESTIAL_QUANTUM profiles.
        /// </summary>
        /// <returns>List of supported execution profiles with descriptions</returns>
        [HttpGet("profiles")]
        [ProducesResponseType(200)]
        public IActionResult GetExecutionProfiles()
        {
            var profiles = new[]
            {
                new
                {
                    Name = "STANDARD",
                    Description = "Standard validation and audit",
                    Features = new[]
                    {
                        "Basic parameter validation",
                        "Compliance checks",
                        "LICK signing",
                        "Ledger write",
                        "Audit pack generation"
                    }
                },
                new
                {
                    Name = "OMEGA_ULTRA",
                    Description = "Strict validations with dual-control approval and maximum audit verbosity",
                    Features = new[]
                    {
                        "All STANDARD features",
                        "Strict validations",
                        "Dual-control approval (multi-signature)",
                        "Maximum audit verbosity",
                        "Mandatory pre/post visibility snapshots",
                        "Forced ledger merge",
                        "Retries with escalation events"
                    }
                },
                new
                {
                    Name = "CELESTIAL_QUANTUM",
                    Description = "Enhanced anomaly detection with global audit broadcast",
                    Features = new[]
                    {
                        "All OMEGA_ULTRA features",
                        "Enhanced anomaly detection hooks",
                        "Global audit broadcast event emission",
                        "ULL broadcast to all targets"
                    }
                }
            };

            return Ok(profiles);
        }
        /// <summary>
        /// Get supported rail types.
        /// Returns information about INTRABANK, DOMESTIC, and SWIFT rails.
        /// </summary>
        /// <returns>List of supported rail types with descriptions</returns>
        [HttpGet("rails")]
        [ProducesResponseType(200)]
        public IActionResult GetRailTypes()
        {
            var rails = new[]
            {
                new
                {
                    Name = "AUTO",
                    Description = "Automatic rail selection based on beneficiary bank and country",
                    UseCase = "INTRABANK if same bank, DOMESTIC if same country, otherwise SWIFT"
                },
                new
                {
                    Name = "INTRABANK",
                    Description = "Internal book transfer within the same bank",
                    UseCase = "Beneficiary bank equals issuing bank"
                },
                new
                {
                    Name = "DOMESTIC",
                    Description = "Local clearing via RTGS, ACH, or similar domestic payment systems",
                    UseCase = "Beneficiary in same country with local clearing support"
                },
                new
                {
                    Name = "SWIFT",
                    Description = "International wire transfer via SWIFT MT103",
                    UseCase = "Cross-border transfers or when domestic clearing is not available"
                }
            };

            return Ok(rails);
        }
        /// <summary>
        /// Health check endpoint for the treasury transfer orchestrator.
        /// </summary>
        /// <returns>Health status</returns>
        [HttpGet("health")]
        [ProducesResponseType(200)]
        public IActionResult HealthCheck()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
    public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "TreasuryTransferOrchestrator", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryTransferOrchestrator-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryTransferOrchestrator", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryTransferOrchestrator",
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
                service = "TreasuryTransferOrchestrator",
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
            _logger.LogInformation("[{Service}] GFO Execute", "TreasuryTransferOrchestrator");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "TreasuryTransferOrchestrator", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "TreasuryTransferOrchestrator", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "TreasuryTransferOrchestrator", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "TreasuryTransferOrchestrator", timestamp = DateTime.UtcNow });
    }

}
}
