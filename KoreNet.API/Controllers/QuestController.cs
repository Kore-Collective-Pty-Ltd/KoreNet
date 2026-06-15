<<<<<<< HEAD
﻿using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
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
        private readonly FabricDbContext _db;
        private readonly ILogger<QuestController> _logger;

        public QuestController(ILogger<QuestController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            FabricDbContext db)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _db = db;
            _logger = logger;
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
            if (request == null || string.IsNullOrWhiteSpace(request.Name))
            {
                return BadRequest(new { success = false, error = "Quest name is required." });
            }

            var now = DateTime.UtcNow;
            var fullGuid = Guid.NewGuid();
            var questId = $"QST-{fullGuid:N}".ToUpperInvariant()[..16];
            var actor = User.Identity?.Name ?? "system";
            var details = new
            {
                name = request.Name.Trim(),
                questType = request.QuestType ?? "VERIFICATION",
                steps = request.Steps ?? Array.Empty<string>(),
                status = "ACTIVE"
            };

            _db.KoreGuidRegistry.Add(new KoreGuidRegistry
            {
                DisplayId = questId,
                FullGuid = fullGuid,
                Metadata = JsonSerializer.Serialize(new { entityType = "Quest", createdAt = now })
            });

            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = "QUEST_CREATED",
                EntityId = questId,
                EntityType = "Quest",
                Action = "CREATE",
                UserId = actor,
                DetailsJson = JsonSerializer.Serialize(details),
                Timestamp = now,
                CreatedAt = now
            });

            await _db.SaveChangesAsync(ct);
            await _visibilityService.BroadcastOperationAsync("quest-created", new Dictionary<string, object>
            {
                ["questId"] = questId,
                ["questType"] = details.questType,
                ["createdBy"] = actor
            });

            return Ok(new
            {
                success = true,
                questId,
                details.name,
                details.questType,
                details.status,
                details.steps,
                timestamp = now.ToString("O")
            });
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
            var events = await _db.AuditEvents
                .AsNoTracking()
                .Where(e => e.EntityType == "Quest" && e.EntityId == questId)
                .OrderBy(e => e.Timestamp)
                .ToListAsync(ct);

            if (events.Count == 0)
            {
                return NotFound(new { success = false, error = "Quest not found.", questId });
            }

            var created = events.FirstOrDefault(e => e.EventType == "QUEST_CREATED");
            var latest = events[^1];
            var progress = events.Count(e => e.EventType == "QUEST_ADVANCED");
            var status = latest.EventType switch
            {
                "QUEST_COMPLETED" => "COMPLETED",
                "QUEST_ADVANCED" => "IN_PROGRESS",
                _ => "ACTIVE"
            };

            return Ok(new
            {
                success = true,
                questId,
                status,
                progress,
                createdAt = created?.Timestamp.ToString("O"),
                updatedAt = latest.Timestamp.ToString("O"),
                source = "audit_events"
            });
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
        public async Task<IActionResult> AdvanceQuest(string questId, CancellationToken ct = default)
        {
            var exists = await _db.AuditEvents
                .AsNoTracking()
                .AnyAsync(e => e.EntityType == "Quest" && e.EntityId == questId && e.EventType == "QUEST_CREATED", ct);

            if (!exists)
            {
                return NotFound(new { success = false, error = "Quest not found.", questId });
            }

            var now = DateTime.UtcNow;
            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = "QUEST_ADVANCED",
                EntityId = questId,
                EntityType = "Quest",
                Action = "ADVANCE",
                UserId = User.Identity?.Name ?? "system",
                Timestamp = now,
                CreatedAt = now
            });

            await _db.SaveChangesAsync(ct);

            var currentStep = await _db.AuditEvents
                .AsNoTracking()
                .CountAsync(e => e.EntityType == "Quest" && e.EntityId == questId && e.EventType == "QUEST_ADVANCED", ct);

            return Ok(new { success = true, questId, status = "ADVANCED", currentStep, timestamp = now.ToString("O") });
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
        public async Task<IActionResult> CompleteQuest(string questId, CancellationToken ct = default)
        {
            var exists = await _db.AuditEvents
                .AsNoTracking()
                .AnyAsync(e => e.EntityType == "Quest" && e.EntityId == questId && e.EventType == "QUEST_CREATED", ct);

            if (!exists)
            {
                return NotFound(new { success = false, error = "Quest not found.", questId });
            }

            var now = DateTime.UtcNow;
            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = "QUEST_COMPLETED",
                EntityId = questId,
                EntityType = "Quest",
                Action = "COMPLETE",
                UserId = User.Identity?.Name ?? "system",
                Timestamp = now,
                CreatedAt = now
            });
            await _db.SaveChangesAsync(ct);

            return Ok(new { success = true, questId, status = "COMPLETED", completedAt = now.ToString("O") });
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
        public async Task<IActionResult> ListActiveQuests([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            var boundedLimit = Math.Clamp(limit, 1, 200);
            var questEvents = await _db.AuditEvents
                .AsNoTracking()
                .Where(e => e.EntityType == "Quest")
                .OrderByDescending(e => e.Timestamp)
                .Take(boundedLimit * 10)
                .ToListAsync(ct);

            if (questEvents.Count == 0)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    failClosed = true,
                    error = "QUEST_BACKING_STORE_HAS_NO_DATA",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var latestByQuest = questEvents
                .GroupBy(e => e.EntityId)
                .Select(g => g.OrderByDescending(x => x.Timestamp).First())
                .Where(e => !string.Equals(e.EventType, "QUEST_COMPLETED", StringComparison.OrdinalIgnoreCase))
                .Take(boundedLimit)
                .ToList();

            var quests = latestByQuest.Select(e => new
            {
                questId = e.EntityId,
                status = e.EventType switch
                {
                    "QUEST_ADVANCED" => "IN_PROGRESS",
                    "QUEST_CREATED" => "ACTIVE",
                    _ => e.EventType
                },
                updatedAt = e.Timestamp.ToString("O")
            }).ToList();

            return Ok(new
            {
                success = true,
                quests,
                totalCount = quests.Count,
                source = "audit_events",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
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
    }

    public class QuestCreateRequest { public string Name { get; set; } = string.Empty; public string? QuestType { get; set; } public string[]? Steps { get; set; } }
}
=======
﻿using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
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

        public QuestController(ILogger<QuestController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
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
        public async Task<IActionResult> CreateQuest([FromBody] QuestCreateRequest request)
        {
            return Ok(new
            {
                success = true,
                questId = $"QST-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                name = request.Name,
                questType = request.QuestType ?? "VERIFICATION",
                status = "ACTIVE",
                steps = request.Steps ?? Array.Empty<string>(),
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> GetQuest(string questId)
        {
            return Ok(new { success = true, questId, status = "IN_PROGRESS", progress = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> AdvanceQuest(string questId)
        {
            return Ok(new { success = true, questId, status = "ADVANCED", currentStep = 1, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> CompleteQuest(string questId)
        {
            return Ok(new { success = true, questId, status = "COMPLETED", completedAt = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> ListActiveQuests([FromQuery] int limit = 50)
        {
            return Ok(new { success = true, quests = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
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
    }

    public class QuestCreateRequest { public string Name { get; set; } = string.Empty; public string? QuestType { get; set; } public string[]? Steps { get; set; } }
}
>>>>>>> origin/main
