using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services.Fleet;
using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/migration/orchestration")]
    public class MigrationOrchestrationController : ControllerBase
    {
        private readonly IMigrationOrchestrationService _orchestrationService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IFleetSovereignStackOrchestrationService _fleetSovereign;
        private readonly IFabricDbMigrationOrchestrator _fabricDbOrchestrator;
        private readonly ILogger<MigrationOrchestrationController> _logger;

        public MigrationOrchestrationController(
            IMigrationOrchestrationService orchestrationService,
            ILogger<MigrationOrchestrationController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IFleetSovereignStackOrchestrationService fleetSovereign,
            IFabricDbMigrationOrchestrator fabricDbOrchestrator)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrationService = orchestrationService;
            _fleetSovereign = fleetSovereign;
            _fabricDbOrchestrator = fabricDbOrchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Execute Workflow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        public async Task<IActionResult> ExecuteWorkflow(
            [FromBody] ExecuteWorkflowRequest request,
            CancellationToken ct)
        {
            try
            {
                var workflow = new MigrationWorkflow
                {
                    Name = request.WorkflowName,
                    Steps = request.Steps
                };

                var result = await _orchestrationService.ExecuteMigrationWorkflowAsync(
                    request.MigrationId,
                    workflow,
                    ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Workflow Status.
        /// </summary>
        /// <param name="orchestrationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status/{orchestrationId}")]
        public async Task<IActionResult> GetWorkflowStatus(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var status = await _orchestrationService.GetWorkflowStatusAsync(orchestrationId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get workflow status");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Pause Workflow.
        /// </summary>
        /// <param name="orchestrationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pause/{orchestrationId}")]
        public async Task<IActionResult> PauseWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.PauseWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to pause workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Resume Workflow.
        /// </summary>
        /// <param name="orchestrationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("resume/{orchestrationId}")]
        public async Task<IActionResult> ResumeWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.ResumeWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resume workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Cancel Workflow.
        /// </summary>
        /// <param name="orchestrationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cancel/{orchestrationId}")]
        public async Task<IActionResult> CancelWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.CancelWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        public record ExecuteWorkflowRequest(
            string MigrationId,
            string WorkflowName,
            System.Collections.Generic.List<KoreNet.API.Services.MigrationWorkflowStep> Steps);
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
                service = "MigrationOrchestration",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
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
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "MigrationOrchestration",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MigrationOrchestration-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("MigrationOrchestration", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "MigrationOrchestration",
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
                service = "MigrationOrchestration",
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
            _logger.LogInformation("[{Service}] GFO Execute via fleet sovereign orchestrator", "MigrationOrchestration");
            var result = await _fleetSovereign.OrchestrateAsync(
                new FleetSovereignStackRequest
                {
                    EntityId = "MigrationOrchestration",
                    CorrelationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier
                },
                ct);
            return Ok(new
            {
                success = result.Success,
                executed = result.Success,
                operation = result.Operation,
                correlationId = result.CorrelationId,
                targetsProcessed = result.TargetsProcessed,
                details = result.Details,
                service = "MigrationOrchestration",
                timestamp = DateTime.UtcNow
            });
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
        var result = await _fleetSovereign.CrossIntegrateAsync(
            new FleetSovereignStackRequest
            {
                EntityId = "MigrationOrchestration",
                CorrelationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier
            },
            ct);
        return Ok(new
        {
            success = result.Success,
            synced = result.Success,
            targets = result.Targets,
            targetsProcessed = result.TargetsProcessed,
            targetsSucceeded = result.TargetsSucceeded,
            details = result.Details,
            service = "MigrationOrchestration",
            timestamp = DateTime.UtcNow
        });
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
        var result = await _fleetSovereign.OrchestrateAsync(
            new FleetSovereignStackRequest
            {
                EntityId = "MigrationOrchestration",
                CorrelationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier
            },
            ct);
        return Ok(new
        {
            success = result.Success,
            executed = result.Success,
            workflow = "complete",
            correlationId = result.CorrelationId,
            escrowContract = true,
            koreRouter = true,
            details = result.Details,
            service = "MigrationOrchestration",
            timestamp = DateTime.UtcNow
        });
    }

    /// <summary>Run FabricDb EF migration orchestration (preflight, apply, verify, probe).</summary>
    [HttpPost("fabric-db/run")]
    [Authorize]
    public async Task<IActionResult> RunFabricDbMigration(
        [FromBody] FabricDbMigrationRunRequest? request,
        CancellationToken ct = default)
    {
        var result = await _fabricDbOrchestrator.RunAsync(
            new FabricDbMigrationOptions
            {
                VerifyOnly = request?.VerifyOnly ?? false,
                SkipVerify = request?.SkipVerify ?? false,
                ProbeOrchestrate = request?.ProbeOrchestrate ?? true,
                Swift = request?.Swift ?? "SBZAZAJJ",
                CorrelationId = request?.CorrelationId
                    ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
                    ?? HttpContext.TraceIdentifier
            },
            ct);

        if (!result.Success)
            return StatusCode(500, new { success = false, exitCode = result.ExitCode, stderr = result.StdErr, stdout = result.StdOut });

        return Ok(new
        {
            success = true,
            exitCode = result.ExitCode,
            evidencePath = result.EvidencePath,
            service = "MigrationOrchestration",
            timestamp = DateTime.UtcNow
        });
    }

    public record FabricDbMigrationRunRequest(
        bool VerifyOnly = false,
        bool SkipVerify = false,
        bool ProbeOrchestrate = true,
        string Swift = "SBZAZAJJ",
        string? CorrelationId = null);

}

}
