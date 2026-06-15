<<<<<<< HEAD
﻿using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Http;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public class SaharaSandsController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SaharaSandsController> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _db;

        public SaharaSandsController(ILogger<SaharaSandsController> logger, IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            FabricDbContext db)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _koreIdService = koreIdService;
            _db = db;
        }
        /// <summary>
        /// Get Sahara Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetSaharaStatus(CancellationToken ct = default)
        {
            _logger.LogInformation("Sahara Sands status requested");
            var module = await _db.ModuleRegistrations
                .AsNoTracking()
                .Where(m => m.ModuleName == "SaharaSands" || m.ModuleId == "SaharaSands")
                .OrderByDescending(m => m.UpdatedAt)
                .FirstOrDefaultAsync(ct);

            if (module == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    failClosed = true,
                    error = "SAHARA_MODULE_NOT_REGISTERED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                success = true,
                service = "SaharaSands",
                status = module.Status,
                moduleVersion = module.Version,
                moduleId = module.ModuleId,
                endpoint = module.Endpoint,
                visibilityHealth = dashboard.SystemHealth.OverallHealth,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Initialize Sahara Sands.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initialize")]
        public async Task<IActionResult> InitializeSaharaSands(CancellationToken ct = default)
        {
            _logger.LogInformation("Initializing Sahara Sands trading platform");
            var now = DateTime.UtcNow;
            var sessionGuid = Guid.NewGuid();
            var sessionId = $"SAHARA-{sessionGuid:N}".ToUpperInvariant()[..20];

            _db.KoreGuidRegistry.Add(new KoreGuidRegistry
            {
                DisplayId = sessionId,
                FullGuid = sessionGuid,
                Metadata = JsonSerializer.Serialize(new { entityType = "SaharaSession", createdAt = now })
            });
            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = "SAHARA_SESSION_INITIALIZED",
                EntityId = sessionId,
                EntityType = "SaharaSands",
                Action = "INITIALIZE",
                UserId = User.Identity?.Name ?? "system",
                Timestamp = now,
                CreatedAt = now
            });

            await _db.SaveChangesAsync(ct);
            await _visibilityService.BroadcastOperationAsync("sahara-session-init", new Dictionary<string, object>
            {
                ["sessionId"] = sessionId
            });

            return Ok(new
            {
                success = true,
                sessionId,
                status = "INITIALIZED",
                tradingEnabled = true,
                timestamp = now.ToString("O")
            });
        }
        /// <summary>
        /// Get Trade X Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tradex/status")]
        public async Task<IActionResult> GetTradeXStatus(CancellationToken ct = default)
        {
            _logger.LogInformation("TradeX status requested");
            var tradeX = await _db.ModuleRegistrations
                .AsNoTracking()
                .Where(m => m.ModuleName == "TradeX" || m.ModuleId == "TradeX")
                .OrderByDescending(m => m.UpdatedAt)
                .FirstOrDefaultAsync(ct);

            if (tradeX == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    failClosed = true,
                    error = "TRADEX_MODULE_NOT_REGISTERED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            return Ok(new
            {
                success = true,
                tradex = new
                {
                    status = tradeX.Status,
                    moduleId = tradeX.ModuleId,
                    version = tradeX.Version,
                    endpoint = tradeX.Endpoint,
                    lastUpdated = tradeX.UpdatedAt.ToString("O")
                }
            });
        }
        /// <summary>
        /// Execute Trade.
        /// </summary>
        /// <param name="tradeData">The tradeData parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tradex/execute-trade")]
        public async Task<IActionResult> ExecuteTrade([FromBody] JsonElement tradeData, CancellationToken ct = default)
        {
            _logger.LogInformation("TradeX trade execution requested");
            var now = DateTime.UtcNow;
            var tradeId = $"TRADE-{Guid.NewGuid():N}".ToUpperInvariant()[..18];
            var payload = tradeData.ValueKind == JsonValueKind.Undefined ? "{}" : tradeData.GetRawText();
            var amount = TryGetTradeAmount(tradeData);

            var lick = await _lickService.GenerateLickSignatureAsync(payload, "SaharaSands-tradex", ct);
            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = "SAHARA_TRADE_EXECUTION_REQUESTED",
                EntityId = tradeId,
                EntityType = "SaharaTrade",
                Action = "EXECUTE",
                UserId = User.Identity?.Name ?? "system",
                DetailsJson = JsonSerializer.Serialize(new
                {
                    amount,
                    payload,
                    lickSignature = lick.Signature,
                    lickSignerId = lick.SignerId
                }),
                Timestamp = now,
                CreatedAt = now
            });
            await _db.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                tradeId,
                status = "EXECUTION_ACCEPTED",
                lickSignerId = lick.SignerId,
                executedAt = now.ToString("O")
            });
        }
        /// <summary>
        /// Get Sahara Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard")]
        public async Task<IActionResult> GetSaharaDashboard(CancellationToken ct = default)
        {
            _logger.LogInformation("Sahara Sands dashboard requested");
            var recentTrades = await _db.AuditEvents
                .AsNoTracking()
                .Where(e => e.EntityType == "SaharaTrade" && e.EventType == "SAHARA_TRADE_EXECUTION_REQUESTED")
                .OrderByDescending(e => e.Timestamp)
                .Take(500)
                .ToListAsync(ct);

            var initializedSessions = await _db.AuditEvents
                .AsNoTracking()
                .CountAsync(e => e.EntityType == "SaharaSands" && e.EventType == "SAHARA_SESSION_INITIALIZED", ct);

            if (initializedSessions == 0 && recentTrades.Count == 0)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    failClosed = true,
                    error = "SAHARA_DASHBOARD_NO_AUTHORITATIVE_DATA",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var totalVolume = recentTrades
                .Select(t => ParseTradeAmount(t.DetailsJson))
                .Sum();

            return Ok(new
            {
                success = true,
                dashboard = new
                {
                    activeSessions = initializedSessions,
                    activeTrades = recentTrades.Count,
                    totalVolume,
                    currency = "USD",
                    source = "audit_events",
                    lastSync = DateTime.UtcNow.ToString("O")
                }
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
                service = "SaharaSands",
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
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SaharaSands-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SaharaSands", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SaharaSands",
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
                service = "SaharaSands",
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
    [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    private static decimal TryGetTradeAmount(JsonElement tradeData)
    {
        if (tradeData.ValueKind == JsonValueKind.Object &&
            tradeData.TryGetProperty("amount", out var amountElement) &&
            amountElement.ValueKind is JsonValueKind.Number or JsonValueKind.String)
        {
            if (amountElement.TryGetDecimal(out var amount))
            {
                return amount;
            }

            if (decimal.TryParse(amountElement.GetString(), NumberStyles.Number, CultureInfo.InvariantCulture, out amount))
            {
                return amount;
            }
        }

        return 0m;
    }

    private static decimal ParseTradeAmount(string? detailsJson)
    {
        if (string.IsNullOrWhiteSpace(detailsJson))
        {
            return 0m;
        }

        try
        {
            using var doc = JsonDocument.Parse(detailsJson);
            if (doc.RootElement.TryGetProperty("amount", out var amountElement))
            {
                if (amountElement.TryGetDecimal(out var amount))
                {
                    return amount;
                }

                if (amountElement.ValueKind == JsonValueKind.String &&
                    decimal.TryParse(amountElement.GetString(), NumberStyles.Number, CultureInfo.InvariantCulture, out amount))
                {
                    return amount;
                }
            }
        }
        catch
        {
            // Ignore malformed legacy records and continue aggregate.
        }

        return 0m;
    }

}
}
=======
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public class SaharaSandsController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SaharaSandsController> _logger;
        private readonly IKoreIdService _koreIdService;

        public SaharaSandsController(ILogger<SaharaSandsController> logger, IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _koreIdService = koreIdService;
        }
        /// <summary>
        /// Get Sahara Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetSaharaStatus()
        {
            _logger.LogInformation("Sahara Sands status requested");
            return Ok(new
            {
                success = true,
                service = "SaharaSands",
                status = "OPERATIONAL",
                region = "MENA",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Initialize Sahara Sands.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initialize")]
        public async Task<IActionResult> InitializeSaharaSands()
        {
            _logger.LogInformation("Initializing Sahara Sands trading platform");
            var sessionId = $"SAHARA-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            return Ok(new
            {
                success = true,
                sessionId,
                status = "INITIALIZED",
                tradingEnabled = true,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Trade X Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tradex/status")]
        public async Task<IActionResult> GetTradeXStatus()
        {
            _logger.LogInformation("TradeX status requested");
            return Ok(new
            {
                success = true,
                tradex = new
                {
                    status = "ACTIVE",
                    liquidity = "HIGH",
                    pairs = new[] { "BTC/USD", "ETH/USD", "SKR/USD", "GOLD/USD" },
                    lastUpdated = DateTime.UtcNow.ToString("O")
                }
            });
        }
        /// <summary>
        /// Execute Trade.
        /// </summary>
        /// <param name="tradeData">The tradeData parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tradex/execute-trade")]
        public async Task<IActionResult> ExecuteTrade([FromBody] JsonElement tradeData)
        {
            _logger.LogInformation("TradeX trade execution requested");
            var tradeId = $"TRADE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            return Ok(new
            {
                success = true,
                tradeId,
                status = "EXECUTED",
                executedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Sahara Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard")]
        public async Task<IActionResult> GetSaharaDashboard()
        {
            _logger.LogInformation("Sahara Sands dashboard requested");
            return Ok(new
            {
                success = true,
                dashboard = new
                {
                    region = "MENA",
                    activeTrades = 0,
                    totalVolume = 0m,
                    currency = "USD",
                    lastSync = DateTime.UtcNow.ToString("O")
                }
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
                service = "SaharaSands",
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
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SaharaSands-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SaharaSands", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SaharaSands",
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
                service = "SaharaSands",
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

}
>>>>>>> origin/main
