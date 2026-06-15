using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Controller for forced credit operations including trace, fix, and settlement operations.
    /// Read-only endpoints (list, summary, trace, status) allow anonymous access for internal operations.
    /// Write operations (fix, push-to-settlement, etc.) require authorization.
    /// </summary>
    [ApiController]
    [Route("api/v1/forced-credit")]
    public class ForcedCreditController : ControllerBase
    {
        private readonly IForcedCreditService _forcedCreditService;
        private readonly IRbzFicComplianceService _complianceService;
        private readonly ISniffSniffAiService _sniffSniffService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<ForcedCreditController> _logger;

        public ForcedCreditController(
            IForcedCreditService forcedCreditService,
            IRbzFicComplianceService complianceService,
            ISniffSniffAiService sniffSniffService,
            IAuditTrail auditTrail,
            ILogger<ForcedCreditController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _forcedCreditService = forcedCreditService;
            _complianceService = complianceService;
            _sniffSniffService = sniffSniffService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [Authorize]
        /// <summary>
        /// Apply Forced Credit All.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("apply-all")]
        public async Task<IActionResult> ApplyForcedCreditAll([FromBody] ForcedCreditRequest request)
        {
            await _auditTrail.LogAsync("ForcedCreditInitiated", new
            {
                requestId = request.RequestId,
                totalAmount = request.TotalAmount,
                currency = request.Currency,
                priority = request.Priority,
                initiator = request.InitiatorKoreId
            });

            var rbzFicValidation = await _complianceService.ValidateRegulatoryPreAuthorizationAsync(request);
            if (!rbzFicValidation.IsAuthorized)
            {
                await _auditTrail.LogAsync("ForcedCreditBlocked", new
                {
                    requestId = request.RequestId,
                    reason = "RBZ/FIC pre-authorization failed",
                    validationResult = rbzFicValidation
                });

                return BadRequest(new
                {
                    success = false,
                    error = "RBZ/FIC pre-authorization required for forced credit operations",
                    validationDetails = rbzFicValidation
                });
            }

            var analysisRequest = new TransactionAnalysisRequest
            {
                TransactionId = request.RequestId,
                Amount = request.TotalAmount,
                Currency = request.Currency,
                AccountId = request.InitiatorKoreId,
                TransactionDate = DateTime.UtcNow
            };


            var sniffSniffAnalysis = await _sniffSniffService.AnalyzeTransactionAsync(analysisRequest);

            if (!sniffSniffAnalysis.IsValid || sniffSniffAnalysis.RiskScore > 0.7m)
            {
                await _auditTrail.LogAsync("ForcedCreditFlagged", new
                {
                    requestId = request.RequestId,
                    fraudScore = sniffSniffAnalysis.RiskScore,
                    analysis = sniffSniffAnalysis.Analysis,
                    detectedPatterns = sniffSniffAnalysis.Flags
                });

                return BadRequest(new
                {
                    success = false,
                    error = "Forced credit blocked by SniffSniff AI - manual review required",
                    analysis = sniffSniffAnalysis
                });
            }

            var result = await _forcedCreditService.ExecuteForcedCreditAsync(request);

            await _auditTrail.LogAsync("ForcedCreditCompleted", new
            {
                requestId = request.RequestId,
                success = result.Success,
                executedAmount = result.ExecutedAmount,
                sniffSniffScore = sniffSniffAnalysis.RiskScore
            });

            return Ok(result);
        }

        [AllowAnonymous]
        /// <summary>
        /// Get Forced Credit Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetForcedCreditStatus()
        {
            var status = await _forcedCreditService.GetSystemStatusAsync();
            return Ok(new
            {
                status = "ready",
                rbzConnected = status.RbzConnected,
                ficConnected = status.FicConnected,
                sniffSniffActive = status.SniffSniffActive,
                timestamp = DateTime.UtcNow
            });
        }

        [Authorize]
        /// <summary>
        /// Emergency Override.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("emergency-override")]
        public async Task<IActionResult> EmergencyOverride([FromBody] EmergencyOverrideRequest request)
        {
            await _auditTrail.LogAsync("EmergencyOverrideRequested", new
            {
                overrideId = request.OverrideId,
                reason = request.Reason,
                amount = request.Amount,
                initiator = request.InitiatorKoreId,
                regulatoryAuth = request.RegulatoryAuthorizationCode
            });

            var validation = await _complianceService.ValidateEmergencyOverrideAsync(request);
            if (!validation.IsValid)
            {
                return BadRequest(new
                {
                    success = false,
                    error = "Emergency override validation failed",
                    details = validation
                });
            }

            var result = await _forcedCreditService.ExecuteEmergencyOverrideAsync(request);
            return Ok(result);
        }

        /// <summary>
        /// List forced credits within a lookback window with optional filtering by currency or bank.
        /// </summary>
        [AllowAnonymous]
        [HttpGet("list")]
        public async Task<IActionResult> ListForcedCredits(
            [FromQuery] int lookbackHours = 72,
            [FromQuery] string? currency = null,
            [FromQuery] string? bankName = null)
        {
            var hasCurrencyFilter = !string.IsNullOrWhiteSpace(currency);
            var hasBankFilter = !string.IsNullOrWhiteSpace(bankName);
            _logger.LogInformation("Listing forced credits: lookback={LookbackHours}h, hasCurrencyFilter={HasCurrencyFilter}, hasBankFilter={HasBankFilter}",
                lookbackHours, hasCurrencyFilter, hasBankFilter);

            var credits = await _forcedCreditService.GetForcedCreditsByLookbackAsync(lookbackHours, currency, bankName);

            await _auditTrail.LogAsync("ForcedCreditListQueried", new
            {
                lookbackHours,
                currency,
                bankName,
                resultCount = credits.Count
            });

            return Ok(new
            {
                success = true,
                lookbackHours,
                currency,
                bankName,
                count = credits.Count,
                credits
            });
        }

        /// <summary>
        /// Get detailed information about a specific forced credit by ID.
        /// </summary>
        [AllowAnonymous]
        [HttpGet("{id:guid}")]
        public async Task<IActionResult> GetForcedCreditById(Guid id)
        {
            var credit = await _forcedCreditService.GetForcedCreditByIdAsync(id);
            if (credit == null)
            {
                return NotFound(new { success = false, error = $"Forced credit with ID {id} not found" });
            }

            await _auditTrail.LogAsync("ForcedCreditDetailQueried", new
            {
                forcedCreditId = id,
                correlationId = credit.CorrelationId
            });

            return Ok(new { success = true, credit });
        }

        /// <summary>
        /// Get detailed information about a forced credit by correlation ID.
        /// </summary>
        [AllowAnonymous]
        [HttpGet("by-correlation/{correlationId}")]
        public async Task<IActionResult> GetForcedCreditByCorrelationId(string correlationId)
        {
            var credit = await _forcedCreditService.GetForcedCreditByCorrelationIdAsync(correlationId);
            if (credit == null)
            {
                return NotFound(new { success = false, error = $"Forced credit with correlation ID {correlationId} not found" });
            }

            await _auditTrail.LogAsync("ForcedCreditDetailQueried", new
            {
                correlationId,
                forcedCreditId = credit.Id
            });

            return Ok(new { success = true, credit });
        }

        /// <summary>
        /// List forced credits by status (e.g., PENDING, SETTLED, COMPLETED).
        /// </summary>
        [AllowAnonymous]
        [HttpGet("by-status/{status}")]
        public async Task<IActionResult> GetForcedCreditsByStatus(string status)
        {
            var credits = await _forcedCreditService.GetForcedCreditsByStatusAsync(status);

            return Ok(new
            {
                success = true,
                status,
                count = credits.Count,
                credits
            });
        }

        /// <summary>
        /// List forced credits by classification (e.g., IN_VAULT_ONLY, IN_BANK_COMMON_OR_SUSPENSE).
        /// </summary>
        [AllowAnonymous]
        [HttpGet("by-classification/{classification}")]
        public async Task<IActionResult> GetForcedCreditsByClassification(string classification)
        {
            var credits = await _forcedCreditService.GetForcedCreditsByClassificationAsync(classification);

            return Ok(new
            {
                success = true,
                classification,
                count = credits.Count,
                credits
            });
        }

        /// <summary>
        /// Get a summary of forced credits within a lookback window.
        /// </summary>
        [AllowAnonymous]
        [HttpGet("summary")]
        public async Task<IActionResult> GetForcedCreditSummary([FromQuery] int lookbackHours = 72)
        {
            var summary = await _forcedCreditService.GetForcedCreditSummaryAsync(lookbackHours);

            await _auditTrail.LogAsync("ForcedCreditSummaryQueried", new
            {
                lookbackHours,
                totalCount = summary.TotalCount
            });

            return Ok(new { success = true, summary });
        }

        /// <summary>
        /// Trace a forced credit end-to-end through the settlement pipeline.
        /// </summary>
        [AllowAnonymous]
        [HttpGet("{id:guid}/trace")]
        public async Task<IActionResult> TraceForcedCredit(Guid id)
        {
            var trace = await _forcedCreditService.TraceForcedCreditAsync(id);
            if (trace == null)
            {
                return NotFound(new { success = false, error = $"Forced credit with ID {id} not found" });
            }

            await _auditTrail.LogAsync("ForcedCreditTraced", new
            {
                forcedCreditId = id,
                correlationId = trace.CorrelationId,
                currentState = trace.CurrentState,
                isComplete = trace.IsComplete
            });

            return Ok(new { success = true, trace });
        }

        // Fix/Repair Endpoints - Production Operations

        /// <summary>
        /// Auto-fix a forced credit based on its current classification.
        /// Routes to appropriate fix method (push-to-settlement, release-from-suspense, etc.)
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/fix")]
        public async Task<IActionResult> FixForcedCredit(Guid id)
        {
            _logger.LogInformation("Fix requested for forced credit {Id}", id);

            var result = await _forcedCreditService.FixForcedCreditAsync(id);

            await _auditTrail.LogAsync("ForcedCreditFixAttempted", new
            {
                forcedCreditId = id,
                operation = result.Operation,
                success = result.Success,
                previousClassification = result.PreviousClassification,
                newClassification = result.NewClassification,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
        }

        /// <summary>
        /// Push a forced credit to Universal Settlement with LICK signing.
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/push-to-settlement")]
        public async Task<IActionResult> PushToUniversalSettlement(Guid id)
        {
            _logger.LogInformation("Push to Universal Settlement requested for forced credit {Id}", id);

            var result = await _forcedCreditService.PushToUniversalSettlementAsync(id);

            await _auditTrail.LogAsync("ForcedCreditPushToSettlement", new
            {
                forcedCreditId = id,
                success = result.Success,
                settlementReference = result.SettlementReference,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
        }

        /// <summary>
        /// Release a forced credit from bank suspense to customer ledger.
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/release-from-suspense")]
        public async Task<IActionResult> ReleaseFromSuspense(Guid id)
        {
            _logger.LogInformation("Release from suspense requested for forced credit {Id}", id);

            var result = await _forcedCreditService.ReleaseFromSuspenseAsync(id);

            await _auditTrail.LogAsync("ForcedCreditReleaseFromSuspense", new
            {
                forcedCreditId = id,
                success = result.Success,
                bankReference = result.BankReference,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
        }

        /// <summary>
        /// Trigger posting authority for a forced credit on customer ledger.
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/trigger-posting-authority")]
        public async Task<IActionResult> TriggerPostingAuthority(Guid id)
        {
            _logger.LogInformation("Trigger posting authority requested for forced credit {Id}", id);

            var result = await _forcedCreditService.TriggerPostingAuthorityAsync(id);

            await _auditTrail.LogAsync("ForcedCreditTriggerPostingAuthority", new
            {
                forcedCreditId = id,
                success = result.Success,
                bankReference = result.BankReference,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
        }

        /// <summary>
        /// Sync visibility for a forced credit and verify via OpenBanking.
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/sync-visibility")]
        public async Task<IActionResult> SyncVisibility(Guid id)
        {
            _logger.LogInformation("Sync visibility requested for forced credit {Id}", id);

            var result = await _forcedCreditService.SyncVisibilityAsync(id);

            await _auditTrail.LogAsync("ForcedCreditSyncVisibility", new
            {
                forcedCreditId = id,
                success = result.Success,
                newClassification = result.NewClassification,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
        }

        /// <summary>
        /// Apply LICK signatures (Sovereign, Standard, Universal) to a forced credit.
        /// </summary>
        [Authorize]
        [HttpPost("{id:guid}/apply-lick-signatures")]
        public async Task<IActionResult> ApplyLickSignatures(Guid id, [FromQuery] string vaultType = "standard")
        {
            _logger.LogInformation("Apply LICK signatures requested for forced credit {Id} with vault type {VaultType}", id, vaultType);

            var result = await _forcedCreditService.ApplyLickSignaturesAsync(id, vaultType);

            await _auditTrail.LogAsync("ForcedCreditApplyLickSignatures", new
            {
                forcedCreditId = id,
                vaultType,
                success = result.Success,
                lickSignature = result.LickSignature,
                error = result.Error
            });

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, result });
            }

            return Ok(new { success = true, result });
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
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
                service = "ForcedCredit",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
<<<<<<< HEAD
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
=======
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ForcedCredit-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ForcedCredit", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ForcedCredit",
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
                service = "ForcedCredit",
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
=======
    [HttpPost("cross-integration/sync")]
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}

}
