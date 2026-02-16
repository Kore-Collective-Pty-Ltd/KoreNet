using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services.SAReconciliation;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/sa-reconciliation")]
    [Authorize]
    public class SAPaymentsReconciliationController : ControllerBase
    {
        private readonly ISAPaymentsReconciliationService _saReconciliationService;

        public SAPaymentsReconciliationController(ISAPaymentsReconciliationService saReconciliationService)
        {
            _saReconciliationService = saReconciliationService;
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpGet("metrics")]
        public async Task<IActionResult> GetPortfolioMetrics(CancellationToken ct)
        {
            try
            {
                var extraction = await _saReconciliationService.ExtractPortfolioAsync(
                    new SAPortfolioExtractionRequest { RequestedBy = User.Identity?.Name ?? "SYSTEM" }, ct);

                return Ok(new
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
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }
    }
}
