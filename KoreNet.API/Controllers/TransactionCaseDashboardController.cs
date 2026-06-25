using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services.Dashboard;
using Fabric.Data.Entities.Dashboard;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/transaction-case-dashboard")]
    public partial class TransactionCaseDashboardController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<TransactionCaseDashboardController> _logger;
        private readonly IDashboardService _dashboardService;

        public TransactionCaseDashboardController(
            ILogger<TransactionCaseDashboardController> logger,
            IDashboardService dashboardService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _dashboardService = dashboardService;
        }
        /// <summary>
        /// Get Dashboard Summary.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("summary")]
        public async Task<IActionResult> GetDashboardSummary()
        {
            try
            {
                var summary = await _dashboardService.GetDashboardSummaryAsync();
                return Ok(summary);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting dashboard summary");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Board View.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("views/board")]
        public async Task<IActionResult> GetBoardView()
        {
            try
            {
                var view = await _dashboardService.GetBoardViewAsync();
                return Ok(new { items = view, count = view.Count, view = "BoardView", filters = new[] { "tier>=2", "materiality in (HIGH,MEDIUM)" } });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting board view");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Regulator View.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("views/regulator")]
        public async Task<IActionResult> GetRegulatorView()
        {
            try
            {
                var view = await _dashboardService.GetRegulatorViewAsync();
                return Ok(new { items = view, count = view.Count, view = "RegulatorView", filters = new[] { "tier>=3" } });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting regulator view");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Ops Cockpit View.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("views/ops-cockpit")]
        public async Task<IActionResult> GetOpsCockpitView()
        {
            try
            {
                var view = await _dashboardService.GetOpsCockpitViewAsync();
                return Ok(new { items = view, count = view.Count, view = "OpsCockpit", filters = Array.Empty<string>() });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting ops cockpit view");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Transaction Cases.
        /// </summary>
        /// <param name="queryParams">The query parameters.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cases")]
        public async Task<IActionResult> GetTransactionCases([FromQuery] TransactionCaseQueryParams queryParams)
        {
            try
            {
                var result = await _dashboardService.GetTransactionCasesAsync(queryParams);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction cases");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Transaction Case.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cases/{koreId}")]
        public async Task<IActionResult> GetTransactionCase(string koreId)
        {
            try
            {
                var transactionCase = await _dashboardService.GetTransactionCaseAsync(koreId);
                if (transactionCase == null)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }
                return Ok(transactionCase);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction case: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Create Transaction Case.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cases")]
        public async Task<IActionResult> CreateTransactionCase([FromBody] CreateTransactionCaseRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "KoreId is required" });
                }

                var exists = await _dashboardService.TransactionCaseExistsAsync(request.KoreId);
                if (exists)
                {
                    return Conflict(new { error = $"Transaction case already exists: {request.KoreId}" });
                }

                var created = await _dashboardService.CreateTransactionCaseAsync(request);
                return CreatedAtAction(nameof(GetTransactionCase), new { koreId = created.KoreId }, created);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating transaction case");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Update Transaction Case.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("cases/{koreId}")]
        public async Task<IActionResult> UpdateTransactionCase(string koreId, [FromBody] UpdateTransactionCaseRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.UpdateTransactionCaseAsync(koreId, request);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating transaction case: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Delete Transaction Case.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("cases/{koreId}")]
        public async Task<IActionResult> DeleteTransactionCase(string koreId)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                await _dashboardService.DeleteTransactionCaseAsync(koreId);
                return NoContent();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deleting transaction case: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Escalate Tier.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cases/{koreId}/escalate")]
        public async Task<IActionResult> EscalateTier(string koreId, [FromBody] EscalateTierRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.EscalateTierAsync(koreId, request.Action, request.Outcome);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error escalating transaction case: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Update Ack Status.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("cases/{koreId}/ack-status")]
        public async Task<IActionResult> UpdateAckStatus(string koreId, [FromBody] UpdateAckStatusRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.UpdateAckStatusAsync(koreId, request.AckStatus, request.AckTypesSeen);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating ACK status: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Update Last Contact.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("cases/{koreId}/last-contact")]
        public async Task<IActionResult> UpdateLastContact(string koreId, [FromBody] UpdateLastContactRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.UpdateLastContactAsync(koreId, request.ContactAt, request.ResponseClassification);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating last contact: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Add Evidence Pack.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cases/{koreId}/evidence-pack")]
        public async Task<IActionResult> AddEvidencePack(string koreId, [FromBody] AddEvidencePackRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.AddEvidencePackAsync(koreId, request.EvidencePackUri);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error adding evidence pack: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Set Audit Hash Manifest.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("cases/{koreId}/audit-hash-manifest")]
        public async Task<IActionResult> SetAuditHashManifest(string koreId, [FromBody] SetAuditHashManifestRequest request)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var updated = await _dashboardService.SetAuditHashManifestAsync(koreId, request.AuditHashManifestUri);
                return Ok(updated);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting audit hash manifest: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Escalation Events.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cases/{koreId}/escalation-events")]
        public async Task<IActionResult> GetEscalationEvents(string koreId)
        {
            try
            {
                var exists = await _dashboardService.TransactionCaseExistsAsync(koreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {koreId}" });
                }

                var events = await _dashboardService.GetEscalationEventsForCaseAsync(koreId);
                return Ok(new { items = events, count = events.Count, koreId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting escalation events: {KoreId}", koreId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Create Escalation Event.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalation-events")]
        public async Task<IActionResult> CreateEscalationEvent([FromBody] CreateEscalationEventRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "KoreId is required" });
                }

                var exists = await _dashboardService.TransactionCaseExistsAsync(request.KoreId);
                if (!exists)
                {
                    return NotFound(new { error = $"Transaction case not found: {request.KoreId}" });
                }

                var created = await _dashboardService.CreateEscalationEventAsync(request);
                return CreatedAtAction(nameof(GetEscalationEvent), new { eventId = created.EventId }, created);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating escalation event");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Escalation Event.
        /// </summary>
        /// <param name="eventId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("escalation-events/{eventId}")]
        public async Task<IActionResult> GetEscalationEvent(string eventId)
        {
            try
            {
                var escalationEvent = await _dashboardService.GetEscalationEventAsync(eventId);
                if (escalationEvent == null)
                {
                    return NotFound(new { error = $"Escalation event not found: {eventId}" });
                }
                return Ok(escalationEvent);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting escalation event: {EventId}", eventId);
                return StatusCode(500, new { error = ex.Message });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TransactionCaseDashboard-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TransactionCaseDashboard", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TransactionCaseDashboard",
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
                service = "TransactionCaseDashboard",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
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
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "TransactionCaseDashboard", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class EscalateTierRequest
    {
        public string Action { get; set; } = EscalationActions.TIER_UPGRADE;
        public string Outcome { get; set; } = EscalationOutcomes.SUCCESS;
    }

    public class UpdateAckStatusRequest
    {
        public string AckStatus { get; set; } = string.Empty;
        public string[]? AckTypesSeen { get; set; }
    }

    public class UpdateLastContactRequest
    {
        public DateTime ContactAt { get; set; }
        public string? ResponseClassification { get; set; }
    }

    public class AddEvidencePackRequest
    {
        public string EvidencePackUri { get; set; } = string.Empty;
    }

    public class SetAuditHashManifestRequest
    {
        public string AuditHashManifestUri { get; set; } = string.Empty;
    }
}
