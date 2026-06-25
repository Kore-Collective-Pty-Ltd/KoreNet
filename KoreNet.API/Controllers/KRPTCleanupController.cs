using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Fabric.Data.Services;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// KRPT Cleanup Controller - Manages KRPT trigger cleanup and Sentinel operator pruning
    /// Per 06-krpt-cleanup-procedure.md and 07-sentinel-operator-prune.md
    /// Accessible only to high-trust roles (SentinelSupervisor, SentinelAdmin, SystemAdministrator, CEO, CTO, ComplianceOfficer)
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize(Roles = "SentinelSupervisor,SentinelAdmin,SystemAdministrator,CEO,CTO,ComplianceOfficer")]
    public partial class KRPTCleanupController : ControllerBase
    {
        private readonly IKRPTCleanupService _krptCleanupService;
        private readonly ISentinelOperatorPruneService _sentinelPruneService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KRPTCleanupController> _logger;

        public KRPTCleanupController(
            IKRPTCleanupService krptCleanupService,
            ISentinelOperatorPruneService sentinelPruneService,
            ILogger<KRPTCleanupController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _krptCleanupService = krptCleanupService;
            _sentinelPruneService = sentinelPruneService;
            _logger = logger;
        }
        /// <summary>
        /// Preview KRPT cleanup - shows what would be archived without making changes (dry run)
        /// </summary>
        [HttpPost("krpt/preview")]
        [ProducesResponseType(typeof(KRPTCleanupPreviewResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        [ProducesResponseType(StatusCodes.Status403Forbidden)]
        public async Task<IActionResult> PreviewKRPTCleanup(
            [FromBody] KRPTCleanupApiRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("KRPT cleanup preview requested by {User}", User.Identity?.Name);

            var cleanupRequest = new KRPTCleanupRequest
            {
                StaleDays = request.StaleDays,
                DryRun = false,
                RequestedBy = User.Identity?.Name ?? "anonymous",
                RequestedByRole = GetUserRole(),
                IncludeDecommissionedVaults = request.IncludeDecommissionedVaults,
                IncludeOrphanedOperators = request.IncludeOrphanedOperators
            };

            var result = await _krptCleanupService.PreviewCleanupAsync(cleanupRequest, ct);
            return Ok(result);
        }
        /// <summary>
        /// Execute KRPT cleanup - archives stale triggers, events, and queue items
        /// Per 06-krpt-cleanup-procedure.md: Mark stale records as IsArchived=1 and move to archive table
        /// </summary>
        [HttpPost("krpt/execute")]
        [ProducesResponseType(typeof(KRPTCleanupResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        [ProducesResponseType(StatusCodes.Status403Forbidden)]
        public async Task<IActionResult> ExecuteKRPTCleanup(
            [FromBody] KRPTCleanupApiRequest request,
            CancellationToken ct)
        {
            var userName = User.Identity?.Name ?? "anonymous";
            var userRole = GetUserRole();

            _logger.LogInformation("KRPT cleanup execution requested by {User} ({Role}). DryRun: {DryRun}",
                userName, userRole, request.DryRun);

            var cleanupRequest = new KRPTCleanupRequest
            {
                StaleDays = request.StaleDays,
                DryRun = request.DryRun,
                RequestedBy = userName,
                RequestedByRole = userRole,
                IncludeDecommissionedVaults = request.IncludeDecommissionedVaults,
                IncludeOrphanedOperators = request.IncludeOrphanedOperators
            };

            var result = await _krptCleanupService.ExecuteCleanupAsync(cleanupRequest, ct);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }
        /// <summary>
        /// Export KRPT data before archival - creates a full backup of all KRPT records
        /// Per 06-krpt-cleanup-procedure.md: A full-log export before any archival
        /// </summary>
        [HttpPost("krpt/export")]
        [ProducesResponseType(typeof(KRPTCleanupExportResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        public async Task<IActionResult> ExportKRPTData(
            [FromBody] KRPTExportApiRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("KRPT export requested by {User}", User.Identity?.Name);

            var cleanupJobId = request.CleanupJobId ?? $"KRPT-EXPORT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var result = await _krptCleanupService.ExportBeforeArchivalAsync(cleanupJobId, ct);
            return Ok(result);
        }
        /// <summary>
        /// Get stale KRPT triggers that would be archived
        /// </summary>
        [HttpGet("krpt/stale-triggers")]
        [ProducesResponseType(typeof(List<Fabric.Data.Entities.KRPTTriggerEntity>), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetStaleTriggers(
            [FromQuery] int staleDays = 90,
            CancellationToken ct = default)
        {
            var triggers = await _krptCleanupService.GetStaleTriggers(staleDays, ct);
            return Ok(triggers);
        }
        /// <summary>
        /// Get stale KRPT events that would be archived
        /// </summary>
        [HttpGet("krpt/stale-events")]
        [ProducesResponseType(typeof(List<Fabric.Data.Entities.KRPTEventEntity>), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetStaleEvents(
            [FromQuery] int staleDays = 90,
            CancellationToken ct = default)
        {
            var events = await _krptCleanupService.GetStaleEvents(staleDays, ct);
            return Ok(events);
        }
        /// <summary>
        /// Get stale KRPT queue items that would be archived
        /// </summary>
        [HttpGet("krpt/stale-queue")]
        [ProducesResponseType(typeof(List<Fabric.Data.Entities.KRPTQueueEntity>), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetStaleQueueItems(
            [FromQuery] int staleDays = 90,
            CancellationToken ct = default)
        {
            var queueItems = await _krptCleanupService.GetStaleQueueItems(staleDays, ct);
            return Ok(queueItems);
        }
        /// <summary>
        /// Preview Sentinel operator pruning - shows unauthorized operators without making changes
        /// Per 07-sentinel-operator-prune.md: List all Sentinel operators and identify unauthorized ones
        /// </summary>
        [HttpPost("sentinel/preview")]
        [ProducesResponseType(typeof(SentinelPrunePreviewResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        [ProducesResponseType(StatusCodes.Status403Forbidden)]
        public async Task<IActionResult> PreviewSentinelPrune(
            [FromBody] SentinelPruneApiRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Sentinel operator prune preview requested by {User}", User.Identity?.Name);

            var pruneRequest = new SentinelPruneRequest
            {
                DryRun = false,
                RequestedBy = User.Identity?.Name ?? "anonymous",
                RequestedByRole = GetUserRole(),
                ReviewKRPTActions = request.ReviewKRPTActions
            };

            var result = await _sentinelPruneService.PreviewPruneAsync(pruneRequest, ct);
            return Ok(result);
        }
        /// <summary>
        /// Execute Sentinel operator pruning - disables unauthorized operators and revokes their access
        /// Per 07-sentinel-operator-prune.md: Disable Sentinel role, revoke API keys/tokens, log to AuditSentinelOperator
        /// </summary>
        [HttpPost("sentinel/execute")]
        [ProducesResponseType(typeof(SentinelPruneResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        [ProducesResponseType(StatusCodes.Status403Forbidden)]
        public async Task<IActionResult> ExecuteSentinelPrune(
            [FromBody] SentinelPruneApiRequest request,
            CancellationToken ct)
        {
            var userName = User.Identity?.Name ?? "anonymous";
            var userRole = GetUserRole();

            _logger.LogInformation("Sentinel operator prune execution requested by {User} ({Role}). DryRun: {DryRun}",
                userName, userRole, request.DryRun);

            var pruneRequest = new SentinelPruneRequest
            {
                DryRun = request.DryRun,
                RequestedBy = userName,
                RequestedByRole = userRole,
                ReviewKRPTActions = request.ReviewKRPTActions
            };

            var result = await _sentinelPruneService.ExecutePruneAsync(pruneRequest, ct);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }
        /// <summary>
        /// Get list of unauthorized Sentinel operators
        /// Per 07-sentinel-operator-prune.md: For each operator NOT on the allowed list
        /// </summary>
        [HttpGet("sentinel/unauthorized")]
        [ProducesResponseType(typeof(List<Fabric.Data.Entities.SentinelOperatorEntity>), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetUnauthorizedOperators(CancellationToken ct)
        {
            var operators = await _sentinelPruneService.GetUnauthorizedOperatorsAsync(ct);
            return Ok(operators);
        }
        /// <summary>
        /// Get list of canonical allowed Sentinel operators
        /// Per 07-sentinel-operator-prune.md: Bryan under all official Kore identities + designated high-trust ops
        /// </summary>
        [HttpGet("sentinel/canonical-allowed")]
        [ProducesResponseType(typeof(List<Fabric.Data.Entities.SentinelOperatorEntity>), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetCanonicalAllowedOperators(CancellationToken ct)
        {
            var operators = await _sentinelPruneService.GetCanonicalAllowedOperatorsAsync(ct);
            return Ok(operators);
        }
        /// <summary>
        /// Authorize a Sentinel operator - adds them to the allowed list
        /// Per 07-sentinel-operator-prune.md: All new Sentinel operators must be explicitly approved by CEO
        /// </summary>
        [HttpPost("sentinel/authorize")]
        [Authorize(Roles = "CEO")]
        [ProducesResponseType(typeof(Fabric.Data.Entities.SentinelOperatorEntity), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        [ProducesResponseType(StatusCodes.Status403Forbidden)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> AuthorizeOperator(
            [FromBody] AuthorizeOperatorRequest request,
            CancellationToken ct)
        {
            var authorizedBy = User.Identity?.Name ?? "anonymous";

            _logger.LogInformation("Sentinel operator authorization requested for {OperatorId} by {AuthorizedBy}",
                request.OperatorId, authorizedBy);

            try
            {
                var op = await _sentinelPruneService.AuthorizeOperatorAsync(
                    request.OperatorId, authorizedBy, request.Notes, ct);
                return Ok(op);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Operator {request.OperatorId} not found" });
            }
        }
        /// <summary>
        /// Review KRPT actions for a specific operator - checks for anomalies
        /// Per 07-sentinel-operator-prune.md: Review KRPT actions historically linked to removed operators for anomalies
        /// </summary>
        [HttpGet("sentinel/review-krpt/{operatorId}")]
        [ProducesResponseType(typeof(KRPTAnomalyReviewResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> ReviewKRPTActionsForOperator(
            string operatorId,
            CancellationToken ct)
        {
            _logger.LogInformation("KRPT anomaly review requested for operator {OperatorId}", operatorId);

            var result = await _sentinelPruneService.ReviewKRPTActionsForOperatorAsync(operatorId, ct);
            return Ok(result);
        }

        private string GetUserRole()
        {
            var roleClaims = User.Claims
                .Where(c => c.Type == System.Security.Claims.ClaimTypes.Role)
                .Select(c => c.Value)
                .ToList();

            if (roleClaims.Contains("CEO")) return "CEO";
            if (roleClaims.Contains("CTO")) return "CTO";
            if (roleClaims.Contains("SentinelSupervisor")) return "SentinelSupervisor";
            if (roleClaims.Contains("SentinelAdmin")) return "SentinelAdmin";
            if (roleClaims.Contains("SystemAdministrator")) return "SystemAdministrator";
            if (roleClaims.Contains("ComplianceOfficer")) return "ComplianceOfficer";

            return roleClaims.FirstOrDefault() ?? "Unknown";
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KRPTCleanup-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KRPTCleanup", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KRPTCleanup",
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
                service = "KRPTCleanup",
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
        public IActionResult Metrics() => Ok(new { service = "KRPTCleanup", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region API Request Models

    public class KRPTCleanupApiRequest
    {
        public int StaleDays { get; set; } = 90;
        public bool DryRun { get; set; } = false;
        public bool IncludeDecommissionedVaults { get; set; } = true;
        public bool IncludeOrphanedOperators { get; set; } = true;
    }

    public class KRPTExportApiRequest
    {
        public string? CleanupJobId { get; set; }
    }

    public class SentinelPruneApiRequest
    {
        public bool DryRun { get; set; } = false;
        public bool ReviewKRPTActions { get; set; } = true;
    }

    public class AuthorizeOperatorRequest
    {
        public string OperatorId { get; set; } = string.Empty;
        public string Notes { get; set; } = string.Empty;
    }
#endregion
}
