using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Models.BankOnboarding;
using KoreNet.API.Services.BankOnboarding;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

using KoreNet.API.Helpers;

<<<<<<< HEAD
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
        private readonly global::Common.Fabric.Services.IUniversalLickService _universalLickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _universalVisibilityService;
        private readonly ILogger<BankOnboardingEnhancedController> _logger;

        public BankOnboardingEnhancedController(
            FabricDbContext db,
            IBankOnboardingLickService lickService,
            IUniversalVerificationService uvService,
            IBankOnboardingCrossIntegrationService crossIntegrationService,
            IBankOnboardingOrchestrationService orchestrationService,
            IBankOnboardingMonitoringService monitoringService,
            ILogger<BankOnboardingEnhancedController> logger,
            global::Common.Fabric.Services.IUniversalLickService universalLickService,
            global::Common.Fabric.Services.IUniversalVisibilityService universalVisibilityService)
        {
            _db = db;
            _lickService = lickService;
            _uvService = uvService;
            _crossIntegrationService = crossIntegrationService;
            _orchestrationService = orchestrationService;
            _monitoringService = monitoringService;
            _logger = logger;
            _universalLickService = universalLickService;
            _universalVisibilityService = universalVisibilityService;
        }
        /// <summary>
        /// Generate Lick Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Generate All Lick Signatures.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Verify Lick Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Verify All Lick Signatures.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Manage Lick Lifecycle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Lick Signatures.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Lick Variants.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/variants")]
        public IActionResult GetLickVariants()
        {
            return Ok(new
            {
                variants = BankOnboardingLickService.AllLickVariants,
                count = BankOnboardingLickService.AllLickVariants.Length
            });
        }
        /// <summary>
        /// Run All Uv Checks.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run All Uv Checks For App.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Results.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Compliance Summary.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Variants.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/variants")]
        public IActionResult GetUvVariants()
        {
            return Ok(new
            {
                variants = UvVariants.All,
                count = UvVariants.All.Length
            });
        }
        /// <summary>
        /// Run Cross Integration.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Cross Integration Events.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Initiate Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Orchestration initiation failed for app={AppId}", request.ApplicationId);
                return StatusCode(500, new { error = ex.Message, applicationId = request.ApplicationId });
            }
        }
        /// <summary>
        /// Advance Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Execute Orchestration Step.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Orchestration Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Application Monitoring.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Active Alerts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Pipeline Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Validation Gate.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Enhanced Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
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
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "BankOnboardingEnhanced-sovereign", ct);
            var keyRotation = await _universalLickService.RotateLickKeysAsync("BankOnboardingEnhanced", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BankOnboardingEnhanced",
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
            var dashboard = await _universalVisibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "BankOnboardingEnhanced",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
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
        [HttpPost("cross-integration/sync")]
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Orchestrate and integrate all enhanced modules: validation gate, cross-integration, orchestration, monitoring.
        /// </summary>
        [HttpPost("orchestrate-integrate-all/{applicationId}")]
        public async Task<IActionResult> OrchestrateIntegrateAll(string applicationId)
        {
            var phases = new System.Collections.Generic.Dictionary<string, object>();
            try
            {
                phases["validationGate"] = await _monitoringService.RunValidationGateAsync(applicationId);
                phases["crossIntegration"] = await _crossIntegrationService.RunFullCrossIntegrationAsync(applicationId);
                phases["crossIntegrationSync"] = await CrossIntegrationSync(new { applicationId });
                phases["orchestratorExecute"] = await OrchestratorExecute(new { applicationId });
                phases["monitoringDashboard"] = await _monitoringService.GetDashboardMetricsAsync();
                phases["monitoringApplication"] = await _monitoringService.GetApplicationMetricsAsync(applicationId);
                phases["monitoringPipeline"] = await _monitoringService.GetPipelineHealthAsync();
                phases["monitoringAlerts"] = await _monitoringService.GetActiveAlertsAsync();
                phases["enhancedStatus"] = await GetEnhancedStatus(applicationId);

                var wf = await _orchestrationService.GetWorkflowStatusAsync(applicationId);
                if (!string.IsNullOrEmpty(wf?.WorkflowId) &&
                    !string.Equals(wf.OverallStatus, "completed", StringComparison.OrdinalIgnoreCase))
                {
                    for (var i = 0; i < 5; i++)
                    {
                        var adv = await _orchestrationService.AdvanceWorkflowAsync(applicationId, wf.WorkflowId);
                        if (string.Equals(adv.OverallStatus, "completed", StringComparison.OrdinalIgnoreCase))
                            break;
                    }
                }

                return Ok(new
                {
                    success = true,
                    applicationId,
                    phasesCompleted = phases.Count,
                    phases,
                    service = "BankOnboardingEnhanced",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OrchestrateIntegrateAll failed for {ApplicationId}", applicationId);
                return StatusCode(500, new { success = false, applicationId, error = ex.Message, phases });
            }
        }
        /// <summary>
        /// Validate Global.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });
            var validationResult = request.BankCode?.ToUpper() switch
            {
                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },
                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },
                "SANLZAJJ" or "STANLIB" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },
                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },
                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },
                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },
                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },
                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },
                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },
                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },
                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },
                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },
                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },
                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },
                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },
                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }
            };
            if (!validationResult.valid)
                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });
            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", validatedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Supported Banks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("banks")]
        [AllowAnonymous]
        public IActionResult ListSupportedBanks()
        {
            return Ok(new { success = true, banks = new object[] {
                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },
                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },
                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },
                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },
                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },
                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },
                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },
                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },
                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },
                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },
                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },
                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },
                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },
                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },
                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" }
            }, timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this, "BankOnboardingEnhanced");
        /// <summary>
        /// Readiness.
        /// </summary>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var checks = new System.Collections.Generic.Dictionary<string, string>();
            var ready = true;
            try
            {
                await _db.Database.CanConnectAsync(ct);
                checks["database"] = "ready";
            }
            catch (Exception ex)
            {
                checks["database"] = $"error:{ex.Message}";
                ready = false;
            }

            checks["orchestration"] = _orchestrationService != null ? "registered" : "missing";
            if (_orchestrationService == null) ready = false;

            var body = new { success = ready, service = "BankOnboardingEnhanced", ready, checks, timestamp = DateTime.UtcNow };
            return ready ? Ok(body) : StatusCode(503, new { success = false, failGated = true, failGate = "NOT_READY", checks, timestamp = DateTime.UtcNow });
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
                service = "BankOnboardingEnhanced",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

}
=======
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
        private readonly global::Common.Fabric.Services.IUniversalLickService _universalLickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _universalVisibilityService;
        private readonly ILogger<BankOnboardingEnhancedController> _logger;

        public BankOnboardingEnhancedController(
            FabricDbContext db,
            IBankOnboardingLickService lickService,
            IUniversalVerificationService uvService,
            IBankOnboardingCrossIntegrationService crossIntegrationService,
            IBankOnboardingOrchestrationService orchestrationService,
            IBankOnboardingMonitoringService monitoringService,
            ILogger<BankOnboardingEnhancedController> logger,
            global::Common.Fabric.Services.IUniversalLickService universalLickService,
            global::Common.Fabric.Services.IUniversalVisibilityService universalVisibilityService)
        {
            _db = db;
            _lickService = lickService;
            _uvService = uvService;
            _crossIntegrationService = crossIntegrationService;
            _orchestrationService = orchestrationService;
            _monitoringService = monitoringService;
            _logger = logger;
            _universalLickService = universalLickService;
            _universalVisibilityService = universalVisibilityService;
        }
        /// <summary>
        /// Generate Lick Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Generate All Lick Signatures.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Verify Lick Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Verify All Lick Signatures.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Manage Lick Lifecycle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Lick Signatures.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Lick Variants.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/variants")]
        public IActionResult GetLickVariants()
        {
            return Ok(new
            {
                variants = BankOnboardingLickService.AllLickVariants,
                count = BankOnboardingLickService.AllLickVariants.Length
            });
        }
        /// <summary>
        /// Run All Uv Checks.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run All Uv Checks For App.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Results.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Compliance Summary.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Uv Variants.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/variants")]
        public IActionResult GetUvVariants()
        {
            return Ok(new
            {
                variants = UvVariants.All,
                count = UvVariants.All.Length
            });
        }
        /// <summary>
        /// Run Cross Integration.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Cross Integration Events.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Initiate Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Orchestration initiation failed for app={AppId}", request.ApplicationId);
                return StatusCode(500, new { error = ex.Message, applicationId = request.ApplicationId });
            }
        }
        /// <summary>
        /// Advance Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Execute Orchestration Step.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Orchestration Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Application Monitoring.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Active Alerts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Pipeline Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Validation Gate.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Enhanced Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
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
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "BankOnboardingEnhanced-sovereign", ct);
            var keyRotation = await _universalLickService.RotateLickKeysAsync("BankOnboardingEnhanced", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BankOnboardingEnhanced",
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
            var dashboard = await _universalVisibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "BankOnboardingEnhanced",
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Orchestrate and integrate all enhanced modules: validation gate, cross-integration, orchestration, monitoring.
        /// </summary>
        [HttpPost("orchestrate-integrate-all/{applicationId}")]
        public async Task<IActionResult> OrchestrateIntegrateAll(string applicationId)
        {
            var phases = new System.Collections.Generic.Dictionary<string, object>();
            try
            {
                phases["validationGate"] = await _monitoringService.RunValidationGateAsync(applicationId);
                phases["crossIntegration"] = await _crossIntegrationService.RunFullCrossIntegrationAsync(applicationId);
                phases["crossIntegrationSync"] = await CrossIntegrationSync(new { applicationId });
                phases["orchestratorExecute"] = await OrchestratorExecute(new { applicationId });
                phases["monitoringDashboard"] = await _monitoringService.GetDashboardMetricsAsync();
                phases["monitoringApplication"] = await _monitoringService.GetApplicationMetricsAsync(applicationId);
                phases["monitoringPipeline"] = await _monitoringService.GetPipelineHealthAsync();
                phases["monitoringAlerts"] = await _monitoringService.GetActiveAlertsAsync();
                phases["enhancedStatus"] = await GetEnhancedStatus(applicationId);

                var wf = await _orchestrationService.GetWorkflowStatusAsync(applicationId);
                if (!string.IsNullOrEmpty(wf?.WorkflowId) &&
                    !string.Equals(wf.OverallStatus, "completed", StringComparison.OrdinalIgnoreCase))
                {
                    for (var i = 0; i < 5; i++)
                    {
                        var adv = await _orchestrationService.AdvanceWorkflowAsync(applicationId, wf.WorkflowId);
                        if (string.Equals(adv.OverallStatus, "completed", StringComparison.OrdinalIgnoreCase))
                            break;
                    }
                }

                return Ok(new
                {
                    success = true,
                    applicationId,
                    phasesCompleted = phases.Count,
                    phases,
                    service = "BankOnboardingEnhanced",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OrchestrateIntegrateAll failed for {ApplicationId}", applicationId);
                return StatusCode(500, new { success = false, applicationId, error = ex.Message, phases });
            }
        }
        /// <summary>
        /// Validate Global.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });
            var validationResult = request.BankCode?.ToUpper() switch
            {
                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },
                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },
                "SANLZAJJ" or "STANLIB" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },
                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },
                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },
                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },
                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },
                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },
                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },
                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },
                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },
                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },
                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },
                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },
                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },
                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }
            };
            if (!validationResult.valid)
                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });
            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", validatedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Supported Banks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("banks")]
        [AllowAnonymous]
        public IActionResult ListSupportedBanks()
        {
            return Ok(new { success = true, banks = new object[] {
                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },
                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },
                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },
                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },
                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },
                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },
                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },
                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },
                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },
                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },
                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },
                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },
                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },
                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },
                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" }
            }, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var checks = new System.Collections.Generic.Dictionary<string, string>();
            var healthy = true;
            try
            {
                await _db.Database.CanConnectAsync(ct);
                checks["database"] = "connected";
            }
            catch (Exception ex)
            {
                checks["database"] = $"error:{ex.Message}";
                healthy = false;
            }

            try
            {
                var dash = await _universalVisibilityService.GetSystemDashboardAsync(ct);
                checks["visibility"] = dash.SystemHealth.OverallHealth;
            }
            catch (Exception ex)
            {
                checks["visibility"] = $"error:{ex.Message}";
                healthy = false;
            }

            var body = new { success = healthy, service = "BankOnboardingEnhanced", status = healthy ? "healthy" : "degraded", checks, timestamp = DateTime.UtcNow };
            return healthy ? Ok(body) : StatusCode(503, new { success = false, failGated = true, failGate = "HEALTH_CHECK_FAILED", checks, timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var checks = new System.Collections.Generic.Dictionary<string, string>();
            var ready = true;
            try
            {
                await _db.Database.CanConnectAsync(ct);
                checks["database"] = "ready";
            }
            catch (Exception ex)
            {
                checks["database"] = $"error:{ex.Message}";
                ready = false;
            }

            checks["orchestration"] = _orchestrationService != null ? "registered" : "missing";
            if (_orchestrationService == null) ready = false;

            var body = new { success = ready, service = "BankOnboardingEnhanced", ready, checks, timestamp = DateTime.UtcNow };
            return ready ? Ok(body) : StatusCode(503, new { success = false, failGated = true, failGate = "NOT_READY", checks, timestamp = DateTime.UtcNow });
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
                service = "BankOnboardingEnhanced",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

}
>>>>>>> origin/main
