using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class OrchestratorController : ControllerBase
    {
        private readonly IOrchestratorService _orchestratorService;
        private readonly ILogger<OrchestratorController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public OrchestratorController(IOrchestratorService orchestratorService, ILogger<OrchestratorController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _orchestratorService = orchestratorService;
            _logger = logger;
        }
        /// <summary>
        /// Initiate Workflow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("workflow/initiate")]
        public async Task<IActionResult> InitiateWorkflow([FromBody] WorkflowInitRequest request, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("workflow/initiate", new Dictionary<string, object>
            {
                ["workflowType"] = request.WorkflowType ?? string.Empty,
                ["transactionId"] = request.TransactionId ?? string.Empty
            }, ct);

            return Ok(new { success = true, workflowType = request.WorkflowType, result, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Get Workflow Status.
        /// </summary>
        /// <param name="workflowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("workflow/{workflowId}/status")]
        public async Task<IActionResult> GetWorkflowStatus(string workflowId, CancellationToken ct = default)
        {
            var status = await _orchestratorService.GetStatusAsync(workflowId, ct);
            return Ok(new { success = true, workflowId, status, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Advance Workflow.
        /// </summary>
        /// <param name="workflowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("workflow/{workflowId}/advance")]
        public async Task<IActionResult> AdvanceWorkflow(string workflowId, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("workflow/advance", new Dictionary<string, object>
            {
                ["workflowId"] = workflowId
            }, ct);

            return Ok(new { success = true, workflowId, result, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Rollback Workflow.
        /// </summary>
        /// <param name="workflowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("workflow/{workflowId}/rollback")]
        public async Task<IActionResult> RollbackWorkflow(string workflowId, [FromBody] RollbackRequest request, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("workflow/rollback", new Dictionary<string, object>
            {
                ["workflowId"] = workflowId,
                ["targetStep"] = request.TargetStep ?? string.Empty,
                ["reason"] = request.Reason ?? string.Empty
            }, ct);

            return Ok(new { success = true, workflowId, rollbackTo = request.TargetStep, reason = request.Reason, result, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Kip Resync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("kip/resync")]
        public async Task<IActionResult> KipResync([FromBody] OrchestratorKipResyncRequest request, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("kip/resync", new Dictionary<string, object>
            {
                ["transactionId"] = request.TransactionId ?? string.Empty
            }, ct);

            return Ok(new { success = true, transactionId = request.TransactionId, result, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Gfo Replay.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/replay")]
        public async Task<IActionResult> GfoReplay([FromBody] OrchestratorGfoReplayRequest request, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("gfo/replay", new Dictionary<string, object>
            {
                ["mode"] = request.Mode ?? "PATCH",
                ["txnScope"] = request.TxnScope ?? "FAILED_ONLY",
                ["sessionId"] = request.SessionId ?? string.Empty
            }, ct);

            return Ok(new { success = true, mode = request.Mode ?? "PATCH", txnScope = request.TxnScope ?? "FAILED_ONLY", sessionId = request.SessionId, result, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Invisibility Blanket Lift.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("blanket-lift")]
        public async Task<IActionResult> InvisibilityBlanketLift([FromBody] BlanketLiftRequest request, CancellationToken ct = default)
        {
            var result = await _orchestratorService.ExecuteAsync("blanket-lift", new Dictionary<string, object>
            {
                ["transactionId"] = request.TransactionId ?? string.Empty,
                ["beneficiaryAccount"] = request.BeneficiaryAccount ?? string.Empty
            }, ct);

            return Ok(new { success = true, transactionId = request.TransactionId, beneficiaryAccount = request.BeneficiaryAccount, result, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> Health()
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
        public async Task<IActionResult> Readiness()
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
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "Orchestrator",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Orchestrator-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Orchestrator", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Orchestrator",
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
                service = "Orchestrator",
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
}

    public class WorkflowInitRequest
    {
        public string WorkflowType { get; set; } = "PAYMENT";
        public string TransactionId { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class RollbackRequest
    {
        public string TargetStep { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class OrchestratorKipResyncRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Mode { get; set; } = "OMNIFINAL_MX";
    }

    public class OrchestratorGfoReplayRequest
    {
        public string Mode { get; set; } = "PATCH";
        public string TxnScope { get; set; } = "FAILED_ONLY";
        public string SessionId { get; set; } = string.Empty;
    }

    public class BlanketLiftRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
    
    }
}
