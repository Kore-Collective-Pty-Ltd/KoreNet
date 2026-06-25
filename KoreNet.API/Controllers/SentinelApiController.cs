<<<<<<< HEAD
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Caching.Distributed;
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using System.Security.Cryptography;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using KoreNet.API.Services.Fleet;
using KoreNet.Sentinel.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel API Controller - Provides observation and monitoring endpoints
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public partial class SentinelApiController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SentinelApiController> _logger;
        private readonly IDistributedCache _cache;
        private readonly ISentinelModeService? _sentinelMode;
        private readonly ISentinelIntegrationService? _sentinelIntegration;
        private readonly IFleetSovereignStackOrchestrationService? _fleetOrchestrator;
        private readonly ILiveDependencyHealthService? _liveHealth;
        private static readonly JsonSerializerOptions SentinelJsonOptions = new(JsonSerializerDefaults.Web)
        {
            Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter() }
        };

        private static readonly DistributedCacheEntryOptions ModeTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };

        private static ContentResult SentinelJson(int statusCode, object payload) =>
            new()
            {
                StatusCode = statusCode,
                ContentType = "application/json",
                Content = JsonSerializer.Serialize(payload, SentinelJsonOptions)
            };

        public SentinelApiController(
            ILogger<SentinelApiController> logger,
            IDistributedCache cache,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            ISentinelModeService? sentinelMode = null,
            ISentinelIntegrationService? sentinelIntegration = null,
            IFleetSovereignStackOrchestrationService? fleetOrchestrator = null,
            ILiveDependencyHealthService? liveHealth = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _cache = cache;
            _sentinelMode = sentinelMode;
            _sentinelIntegration = sentinelIntegration;
            _fleetOrchestrator = fleetOrchestrator;
            _liveHealth = liveHealth;
        }
        /// <summary>
        /// Get Observations.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/observations")]
        [HttpGet("api/v1/sentinel/observations")]
        public async Task<IActionResult> GetObservations(
            [FromQuery] string transactionId = null,
            [FromQuery] string status = null,
            [FromQuery] int limit = 100,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Sentinel observations request - TransactionId: {TransactionId}, Status: {Status}", transactionId, status);

            if (_sentinelIntegration == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_INTEGRATION_NOT_CONFIGURED",
                    filters = new { transactionId = transactionId ?? "all", status = status ?? "all", limit },
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var query = $"/api/v1/observations?limit={limit}";
                if (!string.IsNullOrWhiteSpace(transactionId))
                    query += $"&transactionId={Uri.EscapeDataString(transactionId)}";
                if (!string.IsNullOrWhiteSpace(status))
                    query += $"&status={Uri.EscapeDataString(status)}";

                var payload = await _sentinelIntegration.GetAsync<object>(query);
                return Ok(payload);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Sentinel observations upstream probe failed");
                return StatusCode(StatusCodes.Status502BadGateway, new
                {
                    success = false,
                    error = "SENTINEL_OBSERVATIONS_UPSTREAM_UNAVAILABLE",
                    detail = ex.Message,
                    filters = new { transactionId = transactionId ?? "all", status = status ?? "all", limit },
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Create Observation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/sentinel/observations")]
        [HttpPost("api/v1/sentinel/observations")]
        public IActionResult CreateObservation([FromBody] SentinelObservationRequest request)
        {
            _logger.LogInformation("Sentinel observation created - TransactionId: {TransactionId}, Type: {Type}", 
                request?.TransactionId, request?.ObservationType);

            var observationId = $"OBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            return Ok(new
            {
                status = "created",
                observation_id = observationId,
                transaction_id = request?.TransactionId,
                observation_type = request?.ObservationType,
                severity = request?.Severity ?? "INFO",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Get Alerts.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="true">The true parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/alerts")]
        [HttpGet("api/v1/sentinel/alerts")]
        public async Task<IActionResult> GetAlerts(
            [FromQuery] string severity = null,
            [FromQuery] bool active = true,
            CancellationToken ct = default)
        {
            if (_sentinelIntegration == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_INTEGRATION_NOT_CONFIGURED",
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var query = $"/api/v1/alerts?active={active.ToString().ToLowerInvariant()}";
                if (!string.IsNullOrWhiteSpace(severity))
                    query += $"&severity={Uri.EscapeDataString(severity)}";
                var payload = await _sentinelIntegration.GetAsync<object>(query);
                return Ok(payload);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Sentinel alerts upstream probe failed");
                return StatusCode(StatusCodes.Status502BadGateway, new
                {
                    success = false,
                    error = "SENTINEL_ALERTS_UPSTREAM_UNAVAILABLE",
                    detail = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/status")]
        [HttpGet("api/v1/sentinel/status")]
        public async Task<IActionResult> GetStatus(CancellationToken ct = default)
        {
            if (_sentinelMode == null)
            {
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_MODE_SERVICE_NOT_REGISTERED",
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var report = await _sentinelMode.GetStatusReportAsync(ct);
                var config = await _sentinelMode.GetModeConfigAsync(ct);
                return SentinelJson(StatusCodes.Status200OK, new
                {
                    service = "Sentinel",
                    status = report.IsHealthy ? "operational" : "degraded",
                    version = "7.7.7",
                    mode = config.Mode.ToString(),
                    policyBoundary = config.PolicyBoundary.ToString(),
                    autoEscalate = config.AutoEscalate,
                    autoCaptureEvidence = config.AutoCaptureEvidence,
                    autoGenerateOpsPacks = config.AutoGenerateOpsPacks,
                    report = MapSentinelStatusReport(report),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel status probe failed");
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    service = "Sentinel",
                    status = "degraded",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private static object MapSentinelStatusReport(KoreNet.Sentinel.Models.SentinelStatusReport report) =>
            new
            {
                currentMode = report.CurrentMode.ToString(),
                currentPolicyBoundary = report.CurrentPolicyBoundary.ToString(),
                report.ReportGeneratedAtUtc,
                report.ActiveAnomalies,
                report.PendingOpsPacks,
                report.PendingEvidenceBundles,
                report.EscalatedCases,
                report.AwaitingHumanAck,
                anomaliesByType = (report.AnomaliesByType ?? new Dictionary<KoreNet.Sentinel.Enums.AnomalyType, int>())
                    .ToDictionary(static kv => kv.Key.ToString(), static kv => kv.Value),
                anomaliesBySeverity = (report.AnomaliesBySeverity ?? new Dictionary<KoreNet.Sentinel.Enums.AnomalySeverity, int>())
                    .ToDictionary(static kv => kv.Key.ToString(), static kv => kv.Value),
                casesByEscalationTier = report.CasesByEscalationTier ?? new Dictionary<int, int>(),
                report.LastAnomalyDetectedAtUtc,
                report.LastOpsPackGeneratedAtUtc,
                report.LastEscalationAtUtc,
                report.IsHealthy,
                healthIssues = report.HealthIssues ?? new List<string>()
            };
        /// <summary>
        /// Get current Sentinel operational mode.
        /// Modes: Observer (0), Active (1), Forensic (2), Autonomous (3)
        /// </summary>
        [HttpGet("api/sentinel/mode")]
        [HttpGet("api/v1/sentinel/mode")]
        public async Task<IActionResult> GetMode(CancellationToken ct = default)
        {
            try
            {
                if (_sentinelMode != null)
                {
                    var config = await _sentinelMode.GetModeConfigAsync(ct);
                    return SentinelJson(StatusCodes.Status200OK, new
                    {
                        success = true,
                        mode = config.Mode.ToString(),
                        policyBoundary = config.PolicyBoundary.ToString(),
                        autoGenerateOpsPacks = config.AutoGenerateOpsPacks,
                        autoCaptureEvidence = config.AutoCaptureEvidence,
                        autoEscalate = config.AutoEscalate,
                        maxAutoEscalationTier = config.MaxAutoEscalationTier,
                        humanGateActor = config.HumanGateActor,
                        timestamp = DateTime.UtcNow
                    });
                }

                var currentMode = await _cache.GetStringAsync("sentinel:mode", ct)
                    ?? Environment.GetEnvironmentVariable("SENTINEL_MODE")
                    ?? "Active";
                var policyBoundary = await _cache.GetStringAsync("sentinel:policy_boundary", ct)
                    ?? Environment.GetEnvironmentVariable("SENTINEL_POLICY_BOUNDARY")
                    ?? "GeneratePacksOnly";

                return SentinelJson(StatusCodes.Status200OK, new
                {
                    success = true,
                    mode = currentMode,
                    policyBoundary,
                    source = "cache_or_env_fallback",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel mode probe failed");
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Set Sentinel operational mode.
        /// Modes: Observer, Active, Forensic, Autonomous
        /// </summary>
        [HttpPost("api/sentinel/mode")]
        [HttpPost("api/v1/sentinel/mode")]
        public async Task<IActionResult> SetMode([FromBody] SentinelModeRequest request)
        {
            _logger.LogInformation(
                "SENTINEL_MODE: Mode change requested to {Mode} by {RequestedBy}: {Reason}",
                request?.Mode, request?.RequestedBy ?? "system", request?.Reason ?? "No reason provided");

            var validModes = new[] { "Observer", "Active", "Forensic", "Autonomous" };
            if (string.IsNullOrEmpty(request?.Mode) || !validModes.Contains(request.Mode, StringComparer.OrdinalIgnoreCase))
            {
                return BadRequest(new
                {
                    success = false,
                    error = "Invalid mode",
                    validModes = validModes,
                    message = "Mode must be one of: Observer, Active, Forensic, Autonomous"
                });
            }

            // Persist mode in distributed cache (survives pod restarts and is cluster-wide)
            var previousMode = await _cache.GetStringAsync("sentinel:mode") ?? Environment.GetEnvironmentVariable("SENTINEL_MODE") ?? "Active";

            var policyBoundary = request.Mode switch
            {
                "Observer" => "ObserveOnly",
                "Active" => "GeneratePacksOnly",
                "Forensic" => "GeneratePacksOnly",
                "Autonomous" => "FullWithHumanGate",
                _ => "ObserveOnly"
            };

            await _cache.SetStringAsync("sentinel:mode", request.Mode, ModeTtl);
            await _cache.SetStringAsync("sentinel:policy_boundary", policyBoundary, ModeTtl);

            _logger.LogInformation(
                "SENTINEL_MODE: Mode changed from {PreviousMode} to {NewMode}, PolicyBoundary: {PolicyBoundary}",
                previousMode, request.Mode, policyBoundary);

            return Ok(new
            {
                success = true,
                previousMode = previousMode,
                newMode = request.Mode,
                policyBoundary = policyBoundary,
                autoGenerateOpsPacks = request.Mode == "Active" || request.Mode == "Autonomous",
                autoCaptureEvidence = request.Mode == "Forensic" || request.Mode == "Autonomous",
                autoEscalate = request.Mode == "Autonomous",
                changedAt = DateTime.UtcNow,
                changedBy = request?.RequestedBy ?? "system",
                reason = request?.Reason ?? "No reason provided"
            });
        }
        /// <summary>
        /// Report a condition to Sentinel for monitoring and alerting.
        /// Used for detecting non-posting conditions and other anomalies.
        /// </summary>
        [HttpPost("api/Sentinel/report-condition")]
        [HttpPost("api/v1/Sentinel/report-condition")]
        public IActionResult ReportCondition([FromBody] SentinelConditionRequest request)
        {
            _logger.LogInformation(
                "SENTINEL_REPORT: Condition {Condition} reported for transaction {TransactionId}",
                request?.Condition, request?.TransactionId);

            var alertId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            // Determine if alert should be emitted based on condition
            var alertEmitted = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => true,
                "SETTLEMENT_DELAYED" => true,
                "COMPLIANCE_HOLD" => true,
                "BALANCE_MISMATCH" => true,
                _ => false
            };

            // Determine escalation tier based on condition severity
            var escalationTier = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => 0, // OBSERVATION
                "SETTLEMENT_DELAYED" => 1, // TECHNICAL_NUDGE
                "COMPLIANCE_HOLD" => 2, // OPERATIONS_ESCALATION
                "BALANCE_MISMATCH" => 3, // COMPLIANCE_NOTICE
                _ => 0
            };

            return Ok(new
            {
                success = true,
                alertId = alertId,
                alertEmitted = alertEmitted,
                transactionId = request?.TransactionId,
                condition = request?.Condition,
                correlationId = request?.CorrelationId,
                escalationTier = escalationTier,
                escalationTierName = escalationTier switch
                {
                    0 => "OBSERVATION",
                    1 => "TECHNICAL_NUDGE",
                    2 => "OPERATIONS_ESCALATION",
                    3 => "COMPLIANCE_NOTICE",
                    4 => "EXECUTIVE_NOTICE",
                    5 => "REGULATORY_READINESS",
                    _ => "OBSERVATION"
                },
                reportedAt = DateTime.UtcNow,
                status = alertEmitted ? "ALERT_EMITTED" : "LOGGED",
                nextAction = alertEmitted ? "MONITOR_FOR_RESOLUTION" : "NO_ACTION_REQUIRED"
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SentinelApi-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SentinelApi", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SentinelApi",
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
                service = "SentinelApi",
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.OrchestrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { executed = result.Success, operations = result.TargetsProcessed, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.CrossIntegrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { synced = result.Success, targets = result.Targets, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.OrchestrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { executed = result.Success, workflow = result.Operation, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics(CancellationToken ct = default) =>
            await LiveHealthResponses.ResolveMetricsAsync(_liveHealth, "SentinelApi", ct);

}

    public class SentinelObservationRequest
    {
        public string TransactionId { get; set; }
        public string ObservationType { get; set; }
        public string Severity { get; set; }
        public string Description { get; set; }
        public object Metadata { get; set; }
    }

    public class SentinelConditionRequest
    {
        public string? TransactionId { get; set; }
        public string? CorrelationId { get; set; }
        public string? BankProfile { get; set; }
        public string? Condition { get; set; }
        public string? ArrivalTimestamp { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceAccount { get; set; }
        public string? DestinationVault { get; set; }
        public object? Metadata { get; set; }
    }

    public class SentinelModeRequest
    {
        public string? Mode { get; set; }
        public string? RequestedBy { get; set; }
        public string? Reason { get; set; }
    }
}
=======
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Caching.Distributed;
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using System.Security.Cryptography;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using KoreNet.API.Services.Fleet;
using KoreNet.Sentinel.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel API Controller - Provides observation and monitoring endpoints
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public partial class SentinelApiController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SentinelApiController> _logger;
        private readonly IDistributedCache _cache;
        private readonly ISentinelModeService? _sentinelMode;
        private readonly ISentinelIntegrationService? _sentinelIntegration;
        private readonly IFleetSovereignStackOrchestrationService? _fleetOrchestrator;
        private readonly ILiveDependencyHealthService? _liveHealth;
        private static readonly JsonSerializerOptions SentinelJsonOptions = new(JsonSerializerDefaults.Web)
        {
            Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter() }
        };

        private static readonly DistributedCacheEntryOptions ModeTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };

        private static ContentResult SentinelJson(int statusCode, object payload) =>
            new()
            {
                StatusCode = statusCode,
                ContentType = "application/json",
                Content = JsonSerializer.Serialize(payload, SentinelJsonOptions)
            };

        public SentinelApiController(
            ILogger<SentinelApiController> logger,
            IDistributedCache cache,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            ISentinelModeService? sentinelMode = null,
            ISentinelIntegrationService? sentinelIntegration = null,
            IFleetSovereignStackOrchestrationService? fleetOrchestrator = null,
            ILiveDependencyHealthService? liveHealth = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _cache = cache;
            _sentinelMode = sentinelMode;
            _sentinelIntegration = sentinelIntegration;
            _fleetOrchestrator = fleetOrchestrator;
            _liveHealth = liveHealth;
        }
        /// <summary>
        /// Get Observations.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/observations")]
        [HttpGet("api/v1/sentinel/observations")]
        public async Task<IActionResult> GetObservations(
            [FromQuery] string transactionId = null,
            [FromQuery] string status = null,
            [FromQuery] int limit = 100,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Sentinel observations request - TransactionId: {TransactionId}, Status: {Status}", transactionId, status);

            if (_sentinelIntegration == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_INTEGRATION_NOT_CONFIGURED",
                    filters = new { transactionId = transactionId ?? "all", status = status ?? "all", limit },
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var query = $"/api/v1/observations?limit={limit}";
                if (!string.IsNullOrWhiteSpace(transactionId))
                    query += $"&transactionId={Uri.EscapeDataString(transactionId)}";
                if (!string.IsNullOrWhiteSpace(status))
                    query += $"&status={Uri.EscapeDataString(status)}";

                var payload = await _sentinelIntegration.GetAsync<object>(query);
                return Ok(payload);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Sentinel observations upstream probe failed");
                return StatusCode(StatusCodes.Status502BadGateway, new
                {
                    success = false,
                    error = "SENTINEL_OBSERVATIONS_UPSTREAM_UNAVAILABLE",
                    detail = ex.Message,
                    filters = new { transactionId = transactionId ?? "all", status = status ?? "all", limit },
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Create Observation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/sentinel/observations")]
                public IActionResult CreateObservation([FromBody] SentinelObservationRequest request)
        {
            _logger.LogInformation("Sentinel observation created - TransactionId: {TransactionId}, Type: {Type}", 
                request?.TransactionId, request?.ObservationType);

            var observationId = $"OBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            return Ok(new
            {
                status = "created",
                observation_id = observationId,
                transaction_id = request?.TransactionId,
                observation_type = request?.ObservationType,
                severity = request?.Severity ?? "INFO",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Get Alerts.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="true">The true parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/alerts")]
        [HttpGet("api/v1/sentinel/alerts")]
        public async Task<IActionResult> GetAlerts(
            [FromQuery] string severity = null,
            [FromQuery] bool active = true,
            CancellationToken ct = default)
        {
            if (_sentinelIntegration == null)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_INTEGRATION_NOT_CONFIGURED",
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var query = $"/api/v1/alerts?active={active.ToString().ToLowerInvariant()}";
                if (!string.IsNullOrWhiteSpace(severity))
                    query += $"&severity={Uri.EscapeDataString(severity)}";
                var payload = await _sentinelIntegration.GetAsync<object>(query);
                return Ok(payload);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Sentinel alerts upstream probe failed");
                return StatusCode(StatusCodes.Status502BadGateway, new
                {
                    success = false,
                    error = "SENTINEL_ALERTS_UPSTREAM_UNAVAILABLE",
                    detail = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/status")]
        [HttpGet("api/v1/sentinel/status")]
        public async Task<IActionResult> GetStatus(CancellationToken ct = default)
        {
            if (_sentinelMode == null)
            {
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = "SENTINEL_MODE_SERVICE_NOT_REGISTERED",
                    timestamp = DateTime.UtcNow
                });
            }

            try
            {
                var report = await _sentinelMode.GetStatusReportAsync(ct);
                var config = await _sentinelMode.GetModeConfigAsync(ct);
                return SentinelJson(StatusCodes.Status200OK, new
                {
                    service = "Sentinel",
                    status = report.IsHealthy ? "operational" : "degraded",
                    version = "7.7.7",
                    mode = config.Mode.ToString(),
                    policyBoundary = config.PolicyBoundary.ToString(),
                    autoEscalate = config.AutoEscalate,
                    autoCaptureEvidence = config.AutoCaptureEvidence,
                    autoGenerateOpsPacks = config.AutoGenerateOpsPacks,
                    report = MapSentinelStatusReport(report),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel status probe failed");
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    service = "Sentinel",
                    status = "degraded",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private static object MapSentinelStatusReport(KoreNet.Sentinel.Models.SentinelStatusReport report) =>
            new
            {
                currentMode = report.CurrentMode.ToString(),
                currentPolicyBoundary = report.CurrentPolicyBoundary.ToString(),
                report.ReportGeneratedAtUtc,
                report.ActiveAnomalies,
                report.PendingOpsPacks,
                report.PendingEvidenceBundles,
                report.EscalatedCases,
                report.AwaitingHumanAck,
                anomaliesByType = (report.AnomaliesByType ?? new Dictionary<KoreNet.Sentinel.Enums.AnomalyType, int>())
                    .ToDictionary(static kv => kv.Key.ToString(), static kv => kv.Value),
                anomaliesBySeverity = (report.AnomaliesBySeverity ?? new Dictionary<KoreNet.Sentinel.Enums.AnomalySeverity, int>())
                    .ToDictionary(static kv => kv.Key.ToString(), static kv => kv.Value),
                casesByEscalationTier = report.CasesByEscalationTier ?? new Dictionary<int, int>(),
                report.LastAnomalyDetectedAtUtc,
                report.LastOpsPackGeneratedAtUtc,
                report.LastEscalationAtUtc,
                report.IsHealthy,
                healthIssues = report.HealthIssues ?? new List<string>()
            };
        /// <summary>
        /// Get current Sentinel operational mode.
        /// Modes: Observer (0), Active (1), Forensic (2), Autonomous (3)
        /// </summary>
        [HttpGet("api/sentinel/mode")]
        [HttpGet("api/v1/sentinel/mode")]
        public async Task<IActionResult> GetMode(CancellationToken ct = default)
        {
            try
            {
                if (_sentinelMode != null)
                {
                    var config = await _sentinelMode.GetModeConfigAsync(ct);
                    return SentinelJson(StatusCodes.Status200OK, new
                    {
                        success = true,
                        mode = config.Mode.ToString(),
                        policyBoundary = config.PolicyBoundary.ToString(),
                        autoGenerateOpsPacks = config.AutoGenerateOpsPacks,
                        autoCaptureEvidence = config.AutoCaptureEvidence,
                        autoEscalate = config.AutoEscalate,
                        maxAutoEscalationTier = config.MaxAutoEscalationTier,
                        humanGateActor = config.HumanGateActor,
                        timestamp = DateTime.UtcNow
                    });
                }

                var currentMode = await _cache.GetStringAsync("sentinel:mode", ct)
                    ?? Environment.GetEnvironmentVariable("SENTINEL_MODE")
                    ?? "Active";
                var policyBoundary = await _cache.GetStringAsync("sentinel:policy_boundary", ct)
                    ?? Environment.GetEnvironmentVariable("SENTINEL_POLICY_BOUNDARY")
                    ?? "GeneratePacksOnly";

                return SentinelJson(StatusCodes.Status200OK, new
                {
                    success = true,
                    mode = currentMode,
                    policyBoundary,
                    source = "cache_or_env_fallback",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel mode probe failed");
                return SentinelJson(StatusCodes.Status503ServiceUnavailable, new
                {
                    success = false,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Set Sentinel operational mode.
        /// Modes: Observer, Active, Forensic, Autonomous
        /// </summary>
        [HttpPost("api/sentinel/mode")]
                public async Task<IActionResult> SetMode([FromBody] SentinelModeRequest request)
        {
            _logger.LogInformation(
                "SENTINEL_MODE: Mode change requested to {Mode} by {RequestedBy}: {Reason}",
                request?.Mode, request?.RequestedBy ?? "system", request?.Reason ?? "No reason provided");

            var validModes = new[] { "Observer", "Active", "Forensic", "Autonomous" };
            if (string.IsNullOrEmpty(request?.Mode) || !validModes.Contains(request.Mode, StringComparer.OrdinalIgnoreCase))
            {
                return BadRequest(new
                {
                    success = false,
                    error = "Invalid mode",
                    validModes = validModes,
                    message = "Mode must be one of: Observer, Active, Forensic, Autonomous"
                });
            }

            // Persist mode in distributed cache (survives pod restarts and is cluster-wide)
            var previousMode = await _cache.GetStringAsync("sentinel:mode") ?? Environment.GetEnvironmentVariable("SENTINEL_MODE") ?? "Active";

            var policyBoundary = request.Mode switch
            {
                "Observer" => "ObserveOnly",
                "Active" => "GeneratePacksOnly",
                "Forensic" => "GeneratePacksOnly",
                "Autonomous" => "FullWithHumanGate",
                _ => "ObserveOnly"
            };

            await _cache.SetStringAsync("sentinel:mode", request.Mode, ModeTtl);
            await _cache.SetStringAsync("sentinel:policy_boundary", policyBoundary, ModeTtl);

            _logger.LogInformation(
                "SENTINEL_MODE: Mode changed from {PreviousMode} to {NewMode}, PolicyBoundary: {PolicyBoundary}",
                previousMode, request.Mode, policyBoundary);

            return Ok(new
            {
                success = true,
                previousMode = previousMode,
                newMode = request.Mode,
                policyBoundary = policyBoundary,
                autoGenerateOpsPacks = request.Mode == "Active" || request.Mode == "Autonomous",
                autoCaptureEvidence = request.Mode == "Forensic" || request.Mode == "Autonomous",
                autoEscalate = request.Mode == "Autonomous",
                changedAt = DateTime.UtcNow,
                changedBy = request?.RequestedBy ?? "system",
                reason = request?.Reason ?? "No reason provided"
            });
        }
        /// <summary>
        /// Report a condition to Sentinel for monitoring and alerting.
        /// Used for detecting non-posting conditions and other anomalies.
        /// </summary>
        [HttpPost("api/Sentinel/report-condition")]
                public IActionResult ReportCondition([FromBody] SentinelConditionRequest request)
        {
            _logger.LogInformation(
                "SENTINEL_REPORT: Condition {Condition} reported for transaction {TransactionId}",
                request?.Condition, request?.TransactionId);

            var alertId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            // Determine if alert should be emitted based on condition
            var alertEmitted = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => true,
                "SETTLEMENT_DELAYED" => true,
                "COMPLIANCE_HOLD" => true,
                "BALANCE_MISMATCH" => true,
                _ => false
            };

            // Determine escalation tier based on condition severity
            var escalationTier = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => 0, // OBSERVATION
                "SETTLEMENT_DELAYED" => 1, // TECHNICAL_NUDGE
                "COMPLIANCE_HOLD" => 2, // OPERATIONS_ESCALATION
                "BALANCE_MISMATCH" => 3, // COMPLIANCE_NOTICE
                _ => 0
            };

            return Ok(new
            {
                success = true,
                alertId = alertId,
                alertEmitted = alertEmitted,
                transactionId = request?.TransactionId,
                condition = request?.Condition,
                correlationId = request?.CorrelationId,
                escalationTier = escalationTier,
                escalationTierName = escalationTier switch
                {
                    0 => "OBSERVATION",
                    1 => "TECHNICAL_NUDGE",
                    2 => "OPERATIONS_ESCALATION",
                    3 => "COMPLIANCE_NOTICE",
                    4 => "EXECUTIVE_NOTICE",
                    5 => "REGULATORY_READINESS",
                    _ => "OBSERVATION"
                },
                reportedAt = DateTime.UtcNow,
                status = alertEmitted ? "ALERT_EMITTED" : "LOGGED",
                nextAction = alertEmitted ? "MONITOR_FOR_RESOLUTION" : "NO_ACTION_REQUIRED"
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SentinelApi-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SentinelApi", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SentinelApi",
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
                service = "SentinelApi",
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.OrchestrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { executed = result.Success, operations = result.TargetsProcessed, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.CrossIntegrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { synced = result.Success, targets = result.Targets, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
            if (_fleetOrchestrator == null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "FLEET_ORCHESTRATOR_NOT_REGISTERED" });

            var result = await _fleetOrchestrator.OrchestrateAsync(new FleetSovereignStackRequest
            {
                EntityId = "SentinelApi",
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            return Ok(new { executed = result.Success, workflow = result.Operation, service = "SentinelApi", result, timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/sentinel/metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics(CancellationToken ct = default) =>
            await LiveHealthResponses.ResolveMetricsAsync(_liveHealth, "SentinelApi", ct);

}

    public class SentinelObservationRequest
    {
        public string TransactionId { get; set; }
        public string ObservationType { get; set; }
        public string Severity { get; set; }
        public string Description { get; set; }
        public object Metadata { get; set; }
    }

    public class SentinelConditionRequest
    {
        public string? TransactionId { get; set; }
        public string? CorrelationId { get; set; }
        public string? BankProfile { get; set; }
        public string? Condition { get; set; }
        public string? ArrivalTimestamp { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceAccount { get; set; }
        public string? DestinationVault { get; set; }
        public object? Metadata { get; set; }
    }

    public class SentinelModeRequest
    {
        public string? Mode { get; set; }
        public string? RequestedBy { get; set; }
        public string? Reason { get; set; }
    }
}
>>>>>>> origin/main
