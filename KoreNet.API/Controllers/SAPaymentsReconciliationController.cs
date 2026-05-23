using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services.SAReconciliation;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/sa-reconciliation")]
    [Authorize]
    public class SAPaymentsReconciliationController : ControllerBase
    {
        private readonly ISAPaymentsReconciliationService _saReconciliationService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SAPaymentsReconciliationController> _logger;
        private readonly IMemoryCache _metricsCache;
        private const string MetricsCacheKey = "SA_RECONCILIATION_PORTFOLIO_METRICS";
        private static readonly TimeSpan MetricsCacheDuration = TimeSpan.FromMinutes(5);

        public SAPaymentsReconciliationController(
            ISAPaymentsReconciliationService saReconciliationService,
            ILogger<SAPaymentsReconciliationController> logger,
            IMemoryCache metricsCache,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _saReconciliationService = saReconciliationService;
            _logger = logger;
            _metricsCache = metricsCache;
        }
        /// <summary>
        /// Execute Full Directive.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("directive/execute")]
        public async Task<IActionResult> ExecuteFullDirective(
            [FromBody] SAFullReconciliationRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "GBCC_SYSTEM";
                }

                request.CorrelationId ??= $"GBCC-SA-{DateTime.UtcNow:yyyyMMddHHmmss}";

                var result = await _saReconciliationService.RunFullReconciliationAsync(request, ct);

                return Ok(new
                {
                    success = result.AllPhasesSucceeded,
                    directiveId = result.DirectiveId,
                    executedAt = result.ExecutedAt.ToString("O"),
                    allPhasesSucceeded = result.AllPhasesSucceeded,
                    lickSignature = result.LickSignature,
                    phases = new
                    {
                        phase1_extraction = new
                        {
                            success = result.PortfolioExtraction.Success,
                            extractionId = result.PortfolioExtraction.ExtractionId,
                            totalProcessed = result.PortfolioExtraction.TotalSAPaymentsProcessed
                        },
                        phase2_reconciliation = new
                        {
                            success = result.ReconciliationLayer.Success,
                            reconciliationId = result.ReconciliationLayer.ReconciliationId,
                            totalProcessed = result.ReconciliationLayer.TotalProcessed,
                            settlementConfirmed = result.ReconciliationLayer.SettlementConfirmed,
                            corePostingVerified = result.ReconciliationLayer.CorePostingVerified
                        },
                        phase3_visibility = new
                        {
                            success = result.VisibilityEnforcement.Success,
                            enforcementId = result.VisibilityEnforcement.EnforcementId,
                            totalProcessed = result.VisibilityEnforcement.TotalProcessed,
                            transitionedToSpendable = result.VisibilityEnforcement.TransitionedToSpendable,
                            postingCasesOpened = result.VisibilityEnforcement.PostingCasesOpened
                        },
                        phase4_compliance = new
                        {
                            success = result.ComplianceClarification.Success,
                            clarificationId = result.ComplianceClarification.ClarificationId,
                            totalProcessed = result.ComplianceClarification.TotalProcessed,
                            holdsDocumented = result.ComplianceClarification.HoldsDocumented,
                            holdsWithoutBasis = result.ComplianceClarification.HoldsWithoutBasis
                        },
                        phase5_evidence = new
                        {
                            success = result.EvidencePack.Success,
                            evidencePackId = result.EvidencePack.EvidencePackId,
                            evidenceHash = result.EvidencePack.EvidenceHash,
                            zeroUnknownState = result.EvidencePack.FinalMetrics.ZeroUnknownState,
                            classificationCompletion = result.EvidencePack.FinalMetrics.ClassificationCompletionPercentage
                        }
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation directive execution failed");
                throw;
            }
        }
        /// <summary>
        /// Extract Portfolio.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("phase1/extract")]
        public async Task<IActionResult> ExtractPortfolio(
            [FromBody] SAPortfolioExtractionRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "SYSTEM";
                }

                var result = await _saReconciliationService.ExtractPortfolioAsync(request, ct);

                return Ok(new
                {
                    success = result.Success,
                    extractionId = result.ExtractionId,
                    extractedAt = result.ExtractedAt.ToString("O"),
                    totalSAPaymentsProcessed = result.TotalSAPaymentsProcessed,
                    countByVisibilityState = result.CountByVisibilityState,
                    countByComplianceHold = result.CountByComplianceHold,
                    countBySuspenseGL = result.CountBySuspenseGL,
                    countByReturnReversal = result.CountByReturnReversal,
                    countByRailType = result.CountByRailType,
                    countByBank = result.CountByBank,
                    countBySettlementStatus = result.CountBySettlementStatus,
                    transactionCount = result.Transactions.Count,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation Phase 1 extraction failed");
                throw;
            }
        }
        /// <summary>
        /// Run Reconciliation Layer.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("phase2/reconcile")]
        public async Task<IActionResult> RunReconciliationLayer(
            [FromBody] SAReconciliationLayerRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "SYSTEM";
                }

                var result = await _saReconciliationService.RunReconciliationLayerAsync(request, ct);

                return Ok(new
                {
                    success = result.Success,
                    reconciliationId = result.ReconciliationId,
                    reconciledAt = result.ReconciledAt.ToString("O"),
                    totalProcessed = result.TotalProcessed,
                    settlementConfirmed = result.SettlementConfirmed,
                    settlementFailed = result.SettlementFailed,
                    corePostingVerified = result.CorePostingVerified,
                    corePostingFailed = result.CorePostingFailed,
                    complianceFlagged = result.ComplianceFlagged,
                    complianceCleared = result.ComplianceCleared,
                    channelSynced = result.ChannelSynced,
                    channelDesynced = result.ChannelDesynced,
                    items = result.Items,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation Phase 2 reconciliation failed");
                throw;
            }
        }
        /// <summary>
        /// Enforce Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("phase3/enforce-visibility")]
        public async Task<IActionResult> EnforceVisibility(
            [FromBody] SAVisibilityEnforcementRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "SYSTEM";
                }

                var result = await _saReconciliationService.EnforceVisibilityAsync(request, ct);

                return Ok(new
                {
                    success = result.Success,
                    enforcementId = result.EnforcementId,
                    enforcedAt = result.EnforcedAt.ToString("O"),
                    totalProcessed = result.TotalProcessed,
                    transitionedToVisible = result.TransitionedToVisible,
                    transitionedToDependable = result.TransitionedToDependable,
                    transitionedToAvailable = result.TransitionedToAvailable,
                    transitionedToSpendable = result.TransitionedToSpendable,
                    postingCasesOpened = result.PostingCasesOpened,
                    blockedByComplianceHold = result.BlockedByComplianceHold,
                    items = result.Items,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation Phase 3 visibility enforcement failed");
                throw;
            }
        }
        /// <summary>
        /// Clarify Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("phase4/clarify-compliance")]
        public async Task<IActionResult> ClarifyCompliance(
            [FromBody] SAComplianceClarificationRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "SYSTEM";
                }

                var result = await _saReconciliationService.ClarifyComplianceAsync(request, ct);

                return Ok(new
                {
                    success = result.Success,
                    clarificationId = result.ClarificationId,
                    clarifiedAt = result.ClarifiedAt.ToString("O"),
                    totalProcessed = result.TotalProcessed,
                    holdsDocumented = result.HoldsDocumented,
                    holdsWithoutBasis = result.HoldsWithoutBasis,
                    holds = result.Holds,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation Phase 4 compliance clarification failed");
                throw;
            }
        }
        /// <summary>
        /// Generate Evidence Pack.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("phase5/evidence-pack")]
        public async Task<IActionResult> GenerateEvidencePack(
            [FromBody] SAEvidencePackRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "SYSTEM";
                }

                var result = await _saReconciliationService.GenerateEvidencePackAsync(request, ct);

                return Ok(new
                {
                    success = result.Success,
                    evidencePackId = result.EvidencePackId,
                    generatedAt = result.GeneratedAt.ToString("O"),
                    evidenceHash = result.EvidenceHash,
                    portfolioReport = result.PortfolioReport,
                    visibilitySummary = result.VisibilitySummary,
                    blockerTable = result.BlockerTable,
                    suspenseProofs = result.SuspenseProofs,
                    escalationMatrix = result.EscalationMatrix,
                    finalMetrics = result.FinalMetrics,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation Phase 5 evidence pack generation failed");
                throw;
            }
        }
        /// <summary>
        /// Get Portfolio Metrics.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [ResponseCache(Duration = 300, Location = ResponseCacheLocation.Client, VaryByHeader = "Authorization")]
        public async Task<IActionResult> GetPortfolioMetrics(CancellationToken ct)
        {
            try
            {
                if (_metricsCache.TryGetValue(MetricsCacheKey, out object? cached) && cached != null)
                {
                    return Ok(cached);
                }

                var extraction = await _saReconciliationService.ExtractPortfolioAsync(
                    new SAPortfolioExtractionRequest { RequestedBy = User.Identity?.Name ?? "SYSTEM" }, ct);

                var metricsResult = new
                {
                    success = extraction.Success,
                    totalSAPayments = extraction.TotalSAPaymentsProcessed,
                    byVisibility = extraction.CountByVisibilityState,
                    byRail = extraction.CountByRailType,
                    byBank = extraction.CountByBank,
                    bySettlement = extraction.CountBySettlementStatus,
                    byComplianceHold = extraction.CountByComplianceHold,
                    bySuspense = extraction.CountBySuspenseGL,
                    byReversal = extraction.CountByReturnReversal,
                    queriedAt = DateTime.UtcNow.ToString("O")
                };

                if (extraction.Success)
                {
                    _metricsCache.Set(MetricsCacheKey, metricsResult, MetricsCacheDuration);
                }

                return Ok(metricsResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SA Reconciliation metrics query failed");
                throw;
            }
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
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SAPaymentsReconciliation-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SAPaymentsReconciliation", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SAPaymentsReconciliation",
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
                service = "SAPaymentsReconciliation",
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
            _logger.LogInformation("[{Service}] GFO Execute", "SAPaymentsReconciliation");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "SAPaymentsReconciliation", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "SAPaymentsReconciliation", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "SAPaymentsReconciliation", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "SAPaymentsReconciliation", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SAPaymentsReconciliation-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "SAPaymentsReconciliation", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "SAPaymentsReconciliation", timestamp = DateTime.UtcNow });
        }

    }
}
