using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Common.Fabric.Audit;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/forced-credit")]
    [Authorize]
    public class ForcedCreditController : ControllerBase
    {
        private readonly IForcedCreditService _forcedCreditService;
        private readonly IRbzFicComplianceService _complianceService;
        private readonly ISniffSniffAiService _sniffSniffService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<ForcedCreditController> _logger;

        public ForcedCreditController(
            IForcedCreditService forcedCreditService,
            IRbzFicComplianceService complianceService,
            ISniffSniffAiService sniffSniffService,
            IAuditTrail auditTrail,
            ILogger<ForcedCreditController> logger)
        {
            _forcedCreditService = forcedCreditService;
            _complianceService = complianceService;
            _sniffSniffService = sniffSniffService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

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
        [HttpGet("list")]
        public async Task<IActionResult> ListForcedCredits(
            [FromQuery] int lookbackHours = 72,
            [FromQuery] string? currency = null,
            [FromQuery] string? bankName = null)
        {
            var sanitizedCurrency = SanitizeLogInput(currency);
            var sanitizedBankName = SanitizeLogInput(bankName);
            _logger.LogInformation("Listing forced credits: lookback={LookbackHours}h, currency={Currency}, bank={Bank}",
                lookbackHours, sanitizedCurrency, sanitizedBankName);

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

        private static string? SanitizeLogInput(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return input;
            
            return input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ");
        }
    }
}
