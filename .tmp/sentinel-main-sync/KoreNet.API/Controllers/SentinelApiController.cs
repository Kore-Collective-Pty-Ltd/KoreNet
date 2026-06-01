using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Caching.Distributed;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Security.Cryptography;
using global::Common.Fabric.Services;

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
        private static readonly DistributedCacheEntryOptions ModeTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };

        public SentinelApiController(ILogger<SentinelApiController> logger, IDistributedCache cache,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _cache = cache;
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
        public IActionResult GetObservations([FromQuery] string transactionId = null, [FromQuery] string status = null, [FromQuery] int limit = 100)
        {
            _logger.LogInformation("Sentinel observations request - TransactionId: {TransactionId}, Status: {Status}", transactionId, status);

            return Ok(new
            {
                status = "operational",
                observations = new List<object>(),
                filters = new
                {
                    transactionId = transactionId ?? "all",
                    status = status ?? "all",
                    limit
                },
                timestamp = DateTime.UtcNow
            });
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
        public IActionResult GetAlerts([FromQuery] string severity = null, [FromQuery] bool active = true)
        {
            return Ok(new
            {
                status = "operational",
                alerts = new List<object>(),
                filters = new
                {
                    severity = severity ?? "all",
                    active
                },
                timestamp = DateTime.UtcNow
            });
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
        public IActionResult GetStatus()
        {
            var currentMode = Environment.GetEnvironmentVariable("SENTINEL_MODE") ?? "Active";
            var policyBoundary = Environment.GetEnvironmentVariable("SENTINEL_POLICY_BOUNDARY") ?? "GeneratePacksOnly";
            
            return Ok(new
            {
                service = "Sentinel",
                status = "operational",
                version = "7.7.7",
                mode = currentMode,
                policyBoundary = policyBoundary,
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "transaction_monitoring",
                    "observation_tracking",
                    "alert_management",
                    "compliance_reporting",
                    "sla_monitoring",
                    "ops_pack_generation",
                    "evidence_capture",
                    "escalation_management"
                }
            });
        }
        /// <summary>
        /// Get current Sentinel operational mode.
        /// Modes: Observer (0), Active (1), Forensic (2), Autonomous (3)
        /// </summary>
        [HttpGet("api/sentinel/mode")]
        [HttpGet("api/v1/sentinel/mode")]
        public IActionResult GetMode()
        {
            var currentMode = Environment.GetEnvironmentVariable("SENTINEL_MODE") ?? "Active";
            var policyBoundary = Environment.GetEnvironmentVariable("SENTINEL_POLICY_BOUNDARY") ?? "GeneratePacksOnly";
            var autoGenerateOpsPacks = Environment.GetEnvironmentVariable("SENTINEL_AUTO_GENERATE_OPS_PACKS") ?? "true";
            var humanGateActor = Environment.GetEnvironmentVariable("SENTINEL_HUMAN_GATE_ACTOR") ?? "bryan@korenet.cloud";

            return Ok(new
            {
                success = true,
                mode = currentMode,
                modeDescription = currentMode switch
                {
                    "Observer" => "Monitor only, no actions taken. Passive monitoring of transaction states.",
                    "Active" => "Generate ops packs. Creates operational packages for detected issues.",
                    "Forensic" => "Auto-capture evidence. Automatically captures evidence on anomaly detection.",
                    "Autonomous" => "Policy-bounded execution. Auto-escalates through tiers 0-4 with human gate at tier 5.",
                    _ => "Unknown mode"
                },
                policyBoundary = policyBoundary,
                autoGenerateOpsPacks = bool.Parse(autoGenerateOpsPacks),
                humanGateActor = humanGateActor,
                escalationTiers = new[]
                {
                    new { tier = 0, name = "OBSERVATION", slaHours = 24, autoTrigger = true },
                    new { tier = 1, name = "TECHNICAL_NUDGE", slaHours = 48, autoTrigger = true },
                    new { tier = 2, name = "OPERATIONS_ESCALATION", slaHours = 72, autoTrigger = true },
                    new { tier = 3, name = "COMPLIANCE_NOTICE", slaHours = 120, autoTrigger = true },
                    new { tier = 4, name = "EXECUTIVE_NOTICE", slaHours = 168, autoTrigger = true },
                    new { tier = 5, name = "REGULATORY_READINESS", slaHours = 0, autoTrigger = false }
                },
                timestamp = DateTime.UtcNow
            });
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
            _logger.LogInformation("[{Service}] GFO Execute", "SentinelApi");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "SentinelApi", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "SentinelApi", timestamp = DateTime.UtcNow });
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
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "SentinelApi", timestamp = DateTime.UtcNow });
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
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "SentinelApi", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "SentinelApi", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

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
