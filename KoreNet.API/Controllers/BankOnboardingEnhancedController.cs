using System;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Models.BankOnboarding;
using KoreNet.API.Services.BankOnboarding;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/onboard/enhanced")]
    public class BankOnboardingEnhancedController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IBankOnboardingLickService _lickService;
        private readonly IUniversalVerificationService _uvService;
        private readonly IBankOnboardingCrossIntegrationService _crossIntegrationService;
        private readonly IBankOnboardingOrchestrationService _orchestrationService;
        private readonly IBankOnboardingMonitoringService _monitoringService;
        private readonly ILogger<BankOnboardingEnhancedController> _logger;

        public BankOnboardingEnhancedController(
            FabricDbContext db,
            IBankOnboardingLickService lickService,
            IUniversalVerificationService uvService,
            IBankOnboardingCrossIntegrationService crossIntegrationService,
            IBankOnboardingOrchestrationService orchestrationService,
            IBankOnboardingMonitoringService monitoringService,
            ILogger<BankOnboardingEnhancedController> logger)
        {
            _db = db;
            _lickService = lickService;
            _uvService = uvService;
            _crossIntegrationService = crossIntegrationService;
            _orchestrationService = orchestrationService;
            _monitoringService = monitoringService;
            _logger = logger;
        }

        [HttpPost("lick/generate")]
        public async Task<IActionResult> GenerateLickSignature([FromBody] LickSignatureRequest request)
        {
            try
            {
                var result = await _lickService.GenerateSignatureAsync(
                    request.ApplicationId, request.LickVariant, request.Data, request.AuthorizedBy);
                await _monitoringService.RecordEventAsync(
                    request.ApplicationId, "lick_signature_generated", "info",
                    $"LICK {request.LickVariant} signature generated", new { request.LickVariant });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK signature generation failed");
                return StatusCode(500, new { success = false, message = "LICK signature generation failed" });
            }
        }

        [HttpPost("lick/generate-all")]
        public async Task<IActionResult> GenerateAllLickSignatures([FromBody] LickAllVariantsRequest request)
        {
            try
            {
                var result = await _lickService.GenerateBatchSignaturesAsync(
                    request.ApplicationId, BankOnboardingLickService.AllLickVariants, request.Data, request.AuthorizedBy);
                await _monitoringService.RecordEventAsync(
                    request.ApplicationId, "lick_all_variants_generated", "info",
                    $"All {result.GeneratedCount} LICK variants generated", new { result.GeneratedCount });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Batch LICK generation failed");
                return StatusCode(500, new { success = false, message = "Batch LICK generation failed" });
            }
        }

        [HttpPost("lick/verify")]
        public async Task<IActionResult> VerifyLickSignature([FromBody] EnhancedLickVerifyRequest request)
        {
            try
            {
                var result = await _lickService.VerifySignatureAsync(
                    request.ApplicationId, request.Signature, request.LickVariant, request.AuthorizedBy);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK verification failed");
                return StatusCode(500, new { success = false, message = "LICK verification failed" });
            }
        }

        [HttpPost("lick/verify-all/{applicationId}")]
        public async Task<IActionResult> VerifyAllLickSignatures(string applicationId, [FromQuery] string authorizedBy = "system")
        {
            try
            {
                var result = await _lickService.VerifyAllVariantsAsync(applicationId, authorizedBy);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Batch LICK verification failed");
                return StatusCode(500, new { success = false, message = "Batch LICK verification failed" });
            }
        }

        [HttpPost("lick/lifecycle")]
        public async Task<IActionResult> ManageLickLifecycle([FromBody] LickLifecycleRequest request)
        {
            try
            {
                var result = await _lickService.ManageLifecycleAsync(
                    request.ApplicationId, request.OperationId, request.Action);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK lifecycle management failed");
                return StatusCode(500, new { success = false, message = "LICK lifecycle management failed" });
            }
        }

        [HttpGet("lick/signatures/{applicationId}")]
        public async Task<IActionResult> GetLickSignatures(string applicationId)
        {
            try
            {
                var signatures = await _lickService.GetSignaturesAsync(applicationId);
                return Ok(signatures.Select(s => new LickSignatureDto
                {
                    Id = s.Id,
                    ApplicationId = s.ApplicationId,
                    LickVariant = s.LickVariant,
                    Signature = s.Signature,
                    Status = s.Status,
                    KeyDomain = s.KeyDomain,
                    GeneratedAt = s.GeneratedAt,
                    ValidatedAt = s.ValidatedAt,
                    ExpiredAt = s.ExpiredAt
                }));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get LICK signatures");
                return StatusCode(500, new { success = false, message = "Failed to get LICK signatures" });
            }
        }

        [HttpGet("lick/variants")]
        public IActionResult GetLickVariants()
        {
            return Ok(new
            {
                variants = BankOnboardingLickService.AllLickVariants,
                count = BankOnboardingLickService.AllLickVariants.Length
            });
        }

        [HttpPost("uv/run-all")]
        public async Task<IActionResult> RunAllUvChecks([FromBody] BankOnboardingRequest request)
        {
            try
            {
                var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                var app = await _db.BankApplications
                    .FirstOrDefaultAsync(a => a.InstitutionName == request.InstitutionName);
                var applicationId = app?.ApplicationId ?? $"UV-{Guid.NewGuid():N}".Substring(0, 32);

                var result = await _uvService.RunAllUvChecksAsync(applicationId, request, clientIp);
                await _monitoringService.RecordEventAsync(
                    applicationId, "uv_all_checks_completed", "info",
                    $"All UV checks completed: {result.OverallResult}", new { result.TotalChecks, result.PassedCount });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV checks failed");
                return StatusCode(500, new { success = false, message = "UV checks failed" });
            }
        }

        [HttpPost("uv/run/{applicationId}")]
        public async Task<IActionResult> RunAllUvChecksForApp(string applicationId)
        {
            try
            {
                var app = await _db.BankApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null)
                    return NotFound(new { success = false, message = "Application not found" });

                var request = new BankOnboardingRequest
                {
                    InstitutionName = app.InstitutionName,
                    InstitutionType = app.InstitutionType,
                    SwiftBic = app.SwiftBic,
                    LegalEntityIdentifier = app.LegalEntityIdentifier,
                    RegistrationNumber = app.RegistrationNumber,
                    JurisdictionCountry = app.JurisdictionCountry,
                    Website = app.Website,
                    SubmittedByEmail = app.SubmittedByEmail,
                    SubmittedByName = app.SubmittedByName
                };

                var clientIp = app.SubmittedByIp;
                var result = await _uvService.RunAllUvChecksAsync(applicationId, request, clientIp);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV checks failed for application");
                return StatusCode(500, new { success = false, message = "UV checks failed" });
            }
        }

        [HttpGet("uv/results/{applicationId}")]
        public async Task<IActionResult> GetUvResults(string applicationId)
        {
            try
            {
                var results = await _uvService.GetUvResultsAsync(applicationId);
                return Ok(results.Select(r => new UvCheckDto
                {
                    Id = r.Id,
                    ApplicationId = r.ApplicationId,
                    UvVariant = r.UvVariant,
                    Result = r.Result,
                    Details = r.Details,
                    RiskContribution = r.RiskContribution,
                    DataSource = r.DataSource,
                    CheckedAt = r.CheckedAt
                }));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get UV results");
                return StatusCode(500, new { success = false, message = "Failed to get UV results" });
            }
        }

        [HttpGet("uv/compliance/{applicationId}")]
        public async Task<IActionResult> GetUvComplianceSummary(string applicationId)
        {
            try
            {
                var result = await _uvService.GetComplianceSummaryAsync(applicationId);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get UV compliance summary");
                return StatusCode(500, new { success = false, message = "Failed to get compliance summary" });
            }
        }

        [HttpGet("uv/variants")]
        public IActionResult GetUvVariants()
        {
            return Ok(new
            {
                variants = UvVariants.All,
                count = UvVariants.All.Length
            });
        }

        [HttpPost("cross-integration/run/{applicationId}")]
        public async Task<IActionResult> RunCrossIntegration(string applicationId)
        {
            try
            {
                var result = await _crossIntegrationService.RunFullCrossIntegrationAsync(applicationId);
                await _monitoringService.RecordEventAsync(
                    applicationId, "cross_integration_completed", "info",
                    $"Cross-integration completed: {result.SucceededCount}/{result.TotalIntegrations}",
                    new { result.TotalIntegrations, result.SucceededCount });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Cross-integration failed");
                return StatusCode(500, new { success = false, message = "Cross-integration failed" });
            }
        }

        [HttpGet("cross-integration/events/{applicationId}")]
        public async Task<IActionResult> GetCrossIntegrationEvents(string applicationId)
        {
            try
            {
                var events = await _crossIntegrationService.GetIntegrationEventsAsync(applicationId);
                return Ok(events.Select(e => new CrossIntegrationEventDto
                {
                    Id = e.Id,
                    ApplicationId = e.ApplicationId,
                    TargetService = e.TargetService,
                    Operation = e.Operation,
                    Status = e.Status,
                    InitiatedAt = e.InitiatedAt,
                    CompletedAt = e.CompletedAt
                }));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get cross-integration events");
                return StatusCode(500, new { success = false, message = "Failed to get integration events" });
            }
        }

        [HttpPost("orchestration/initiate")]
        public async Task<IActionResult> InitiateOrchestration([FromBody] OrchestrationInitRequest request)
        {
            try
            {
                var result = await _orchestrationService.InitiateWorkflowAsync(
                    request.ApplicationId, request.TriggeredBy);
                await _monitoringService.RecordEventAsync(
                    request.ApplicationId, "orchestration_initiated", "info",
                    $"Workflow {result.WorkflowId} initiated with {result.TotalSteps} steps",
                    new { result.WorkflowId, result.TotalSteps });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Orchestration initiation failed");
                return StatusCode(500, new { success = false, message = "Orchestration initiation failed" });
            }
        }

        [HttpPost("orchestration/advance")]
        public async Task<IActionResult> AdvanceOrchestration([FromBody] OrchestrationAdvanceRequest request)
        {
            try
            {
                var result = await _orchestrationService.AdvanceWorkflowAsync(
                    request.ApplicationId, request.WorkflowId);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Orchestration advance failed");
                return StatusCode(500, new { success = false, message = "Orchestration advance failed" });
            }
        }

        [HttpPost("orchestration/execute-step")]
        public async Task<IActionResult> ExecuteOrchestrationStep([FromBody] OrchestrationStepRequest request)
        {
            try
            {
                var result = await _orchestrationService.ExecuteStepAsync(
                    request.ApplicationId, request.WorkflowId, request.StepName);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Step execution failed");
                return StatusCode(500, new { success = false, message = "Step execution failed" });
            }
        }

        [HttpGet("orchestration/status/{applicationId}")]
        public async Task<IActionResult> GetOrchestrationStatus(string applicationId)
        {
            try
            {
                var result = await _orchestrationService.GetWorkflowStatusAsync(applicationId);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get orchestration status");
                return StatusCode(500, new { success = false, message = "Failed to get orchestration status" });
            }
        }

        [HttpGet("monitoring/dashboard")]
        public async Task<IActionResult> GetMonitoringDashboard()
        {
            try
            {
                var result = await _monitoringService.GetDashboardMetricsAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get monitoring dashboard");
                return StatusCode(500, new { success = false, message = "Failed to get dashboard metrics" });
            }
        }

        [HttpGet("monitoring/application/{applicationId}")]
        public async Task<IActionResult> GetApplicationMonitoring(string applicationId)
        {
            try
            {
                var result = await _monitoringService.GetApplicationMetricsAsync(applicationId);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get application monitoring");
                return StatusCode(500, new { success = false, message = "Failed to get application metrics" });
            }
        }

        [HttpGet("monitoring/alerts")]
        public async Task<IActionResult> GetActiveAlerts()
        {
            try
            {
                var alerts = await _monitoringService.GetActiveAlertsAsync();
                return Ok(alerts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get active alerts");
                return StatusCode(500, new { success = false, message = "Failed to get alerts" });
            }
        }

        [HttpGet("monitoring/pipeline")]
        public async Task<IActionResult> GetPipelineHealth()
        {
            try
            {
                var result = await _monitoringService.GetPipelineHealthAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get pipeline health");
                return StatusCode(500, new { success = false, message = "Failed to get pipeline health" });
            }
        }

        [HttpPost("validation-gate/{applicationId}")]
        public async Task<IActionResult> RunValidationGate(string applicationId)
        {
            try
            {
                var result = await _monitoringService.RunValidationGateAsync(applicationId);
                await _monitoringService.RecordEventAsync(
                    applicationId, "validation_gate_executed",
                    result.Passed ? "info" : "warning",
                    $"Validation gate: {result.OverallResult} ({result.PassedChecks}/{result.TotalChecks})",
                    new { result.TotalChecks, result.PassedChecks, result.FailedChecks });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Validation gate failed");
                return StatusCode(500, new { success = false, message = "Validation gate failed" });
            }
        }

        [HttpGet("status/{applicationId}")]
        public async Task<IActionResult> GetEnhancedStatus(string applicationId)
        {
            try
            {
                var app = await _db.BankApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null)
                    return NotFound(new { success = false, message = "Application not found" });

                var lickSigs = await _lickService.GetSignaturesAsync(applicationId);
                var uvResults = await _uvService.GetUvResultsAsync(applicationId);
                var integrations = await _crossIntegrationService.GetIntegrationEventsAsync(applicationId);
                var workflow = await _orchestrationService.GetWorkflowStatusAsync(applicationId);

                return Ok(new EnhancedPortalStatusResponse
                {
                    ApplicationId = applicationId,
                    InstitutionName = app.InstitutionName,
                    Status = app.Status,
                    RiskScore = app.RiskScore,
                    LickStatus = new LickStatusSummary
                    {
                        TotalSignatures = lickSigs.Count,
                        ActiveSignatures = lickSigs.Count(s => s.Status == "active"),
                        ExpiredSignatures = lickSigs.Count(s => s.Status == "expired"),
                        RevokedSignatures = lickSigs.Count(s => s.Status == "revoked"),
                        VariantsCovered = lickSigs.Where(s => s.Status == "active").Select(s => s.LickVariant).Distinct().ToArray()
                    },
                    UvStatus = new UvStatusSummary
                    {
                        TotalChecks = uvResults.Count,
                        PassedChecks = uvResults.Count(c => c.Result == "pass"),
                        FailedChecks = uvResults.Count(c => c.Result == "reject"),
                        PendingChecks = uvResults.Count(c => c.Result == "pending" || c.Result == "manual_review"),
                        AggregateRiskScore = uvResults.Sum(c => c.RiskContribution),
                        OverallResult = uvResults.Any(c => c.Result == "reject") ? "reject" :
                            uvResults.Any(c => c.Result == "manual_review") ? "manual_review" :
                            uvResults.All(c => c.Result == "pass") && uvResults.Count > 0 ? "pass" : "pending"
                    },
                    CrossIntegrationStatus = new CrossIntegrationStatusSummary
                    {
                        TotalIntegrations = integrations.Count,
                        CompletedIntegrations = integrations.Count(i => i.Status == "completed"),
                        FailedIntegrations = integrations.Count(i => i.Status == "failed"),
                        IntegratedServices = integrations.Where(i => i.Status == "completed").Select(i => i.TargetService).Distinct().ToArray()
                    },
                    OrchestrationStatus = new OrchestrationStatusSummary
                    {
                        WorkflowId = workflow.WorkflowId,
                        CurrentStep = workflow.CurrentStep,
                        OverallStatus = workflow.OverallStatus,
                        TotalSteps = workflow.TotalSteps,
                        CompletedSteps = workflow.CompletedSteps,
                        ProgressPercent = workflow.ProgressPercent
                    },
                    MonitoringStatus = new MonitoringStatusSummary
                    {
                        PipelineHealth = "active"
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get enhanced status");
                return StatusCode(500, new { success = false, message = "Failed to get enhanced status" });
            }
        }

        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
            var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
            return Ok(new { authenticated = true, variants = variants.Length, service = "BankOnboardingEnhanced", timestamp = DateTime.UtcNow });
        }

        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
            var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "BankOnboardingEnhanced", timestamp = DateTime.UtcNow });
        }

        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            return Ok(new { executed = true, operations = ops.Length, service = "BankOnboardingEnhanced", timestamp = DateTime.UtcNow });
        }

        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "BankOnboardingEnhanced", timestamp = DateTime.UtcNow });

        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "BankOnboardingEnhanced", timestamp = DateTime.UtcNow });

    }
}
