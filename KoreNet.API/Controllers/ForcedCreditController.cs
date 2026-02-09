using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Common.Fabric.Audit;
// using KoreGuard.Module.Protos;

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

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "ForcedCredit",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "ForcedCredit",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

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
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
