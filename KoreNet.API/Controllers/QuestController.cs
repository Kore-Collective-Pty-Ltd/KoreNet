using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class QuestController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<QuestController> _logger;
        private readonly Quest.Module.Services.IQuestService _questService;

        public QuestController(ILogger<QuestController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            Quest.Module.Services.IQuestService questService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _questService = questService;
        }
        /// <summary>
        /// Create Quest.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        public async Task<IActionResult> CreateQuest([FromBody] QuestCreateRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through Quest.Module IQuestService → Fabric
            // Data API quest lifecycle.
            if (string.IsNullOrWhiteSpace(request.Name))
            {
                return BadRequest(new { success = false, error = "name is required", service = "Quest" });
            }
            try
            {
                var result = await _questService.CreateQuestAsync(
                    new Quest.Module.Services.CreateQuestRequest(
                        request.Name,
                        request.Description ?? string.Empty,
                        string.IsNullOrWhiteSpace(request.QuestType) ? "STANDARD" : request.QuestType), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, quest = result, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Quest service failure on create");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Quest service unavailable", service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Quest.
        /// </summary>
        /// <param name="questId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{questId}")]
        public async Task<IActionResult> GetQuest(string questId, CancellationToken ct = default)
        {
            try
            {
                var result = await _questService.GetQuestAsync(questId, ct);
                if (!result.Success)
                {
                    return StatusCode(404, new { success = false, status = "NOT_FOUND", questId, error = result.ErrorMessage, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, quest = result, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Quest service failure on get {QuestId}", questId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Quest service unavailable", service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Advance Quest.
        /// </summary>
        /// <param name="questId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{questId}/advance")]
        public async Task<IActionResult> AdvanceQuest(string questId, [FromQuery] string? userId = null, [FromQuery] double? progress = null, [FromQuery] string? status = null, CancellationToken ct = default)
        {
            // W25: advancement maps to UpdateQuestProgressAsync (or StartQuestAsync
            // when no progress payload is supplied).
            var uid = userId ?? User?.Identity?.Name ?? "UNAUTHENTICATED";
            try
            {
                Quest.Module.Services.QuestResult result;
                if (progress.HasValue || !string.IsNullOrWhiteSpace(status))
                {
                    var prog = await _questService.UpdateQuestProgressAsync(questId, uid,
                        new Quest.Module.Services.UpdateProgressRequest(progress ?? 0, status, null), ct);
                    result = new Quest.Module.Services.QuestResult { Success = prog.Success, QuestId = prog.QuestId, Status = prog.Status, ErrorMessage = prog.ErrorMessage };
                }
                else
                {
                    result = await _questService.StartQuestAsync(questId, uid, ct);
                }
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", questId, error = result.ErrorMessage, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, quest = result, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Quest service failure on advance {QuestId}", questId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Quest service unavailable", service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Complete Quest.
        /// </summary>
        /// <param name="questId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{questId}/complete")]
        public async Task<IActionResult> CompleteQuest(string questId, [FromQuery] string? userId = null, CancellationToken ct = default)
        {
            var uid = userId ?? User?.Identity?.Name ?? "UNAUTHENTICATED";
            try
            {
                var result = await _questService.CompleteQuestAsync(questId, uid, ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", questId, error = result.ErrorMessage, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, quest = result, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Quest service failure on complete {QuestId}", questId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Quest service unavailable", service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// List Active Quests.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("active")]
        public async Task<IActionResult> ListActiveQuests([FromQuery] int limit = 50, [FromQuery] string? userId = null, CancellationToken ct = default)
        {
            var uid = userId ?? User?.Identity?.Name ?? "UNAUTHENTICATED";
            try
            {
                var result = await _questService.GetActiveQuestsAsync(uid, ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
                }
                var quests = result.Quests.Take(Math.Clamp(limit, 1, 500)).ToList();
                return Ok(new { success = true, quests, totalCount = quests.Count, userId = uid, service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Quest service failure on active list");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Quest service unavailable", service = "Quest", timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "Quest", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Quest-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Quest", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Quest",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Quest",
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

    public class QuestCreateRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? QuestType { get; set; }
        public string? Description { get; set; }
        public string[]? Steps { get; set; }
    }
}
