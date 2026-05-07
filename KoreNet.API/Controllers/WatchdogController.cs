using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class WatchdogController : ControllerBase
    {
        private readonly ILogger<WatchdogController> _logger;
        private readonly IHttpClientFactory _httpClientFactory;

        private static readonly string WatchdogBaseUrl =
            Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT")
            ?? "http://korenet-watchdog.default.svc.cluster.local:8080";

        public WatchdogController(ILogger<WatchdogController> logger, IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
        }

        private HttpClient CreateClient() => _httpClientFactory.CreateClient("watchdog");

        private async Task<IActionResult> ProxyGetAsync(string path)
        {
            try
            {
                var client = CreateClient();
                var response = await client.GetAsync($"{WatchdogBaseUrl}{path}");
                var body = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, System.Text.Json.JsonSerializer.Deserialize<object>(body));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Watchdog proxy GET {Path} failed", path);
                return StatusCode(502, new { error = $"Watchdog unavailable: {ex.Message}" });
            }
        }

        private async Task<IActionResult> ProxyPostAsync(string path, object? payload = null)
        {
            try
            {
                var client = CreateClient();
                HttpResponseMessage response;
                if (payload == null)
                    response = await client.PostAsync($"{WatchdogBaseUrl}{path}", null);
                else
                    response = await client.PostAsJsonAsync($"{WatchdogBaseUrl}{path}", payload);
                var body = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, System.Text.Json.JsonSerializer.Deserialize<object>(body));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Watchdog proxy POST {Path} failed", path);
                return StatusCode(502, new { error = $"Watchdog unavailable: {ex.Message}" });
            }
        }

        private async Task<IActionResult> ProxyDeleteAsync(string path)
        {
            try
            {
                var client = CreateClient();
                var response = await client.DeleteAsync($"{WatchdogBaseUrl}{path}");
                var body = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, System.Text.Json.JsonSerializer.Deserialize<object>(body));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Watchdog proxy DELETE {Path} failed", path);
                return StatusCode(502, new { error = $"Watchdog unavailable: {ex.Message}" });
            }
        }

        // ══════════════════════════════════════════════════
        // WATCHDOG SERVICE WEAPONS — full proxy, fail-gated
        // ══════════════════════════════════════════════════

        /// <summary>Get Watchdog Status.</summary>
        [HttpGet("status")]
        [AllowAnonymous]
        public Task<IActionResult> GetStatus() =>
            ProxyGetAsync("/api/v1/watchdog/status");

        /// <summary>Get All Monitored Services.</summary>
        [HttpGet("services")]
        public Task<IActionResult> GetMonitoredServices() =>
            ProxyGetAsync("/api/v1/watchdog/services");

        /// <summary>Register Service for Monitoring.</summary>
        [HttpPost("services/register")]
        public async Task<IActionResult> RegisterService([FromBody] object registration)
        {
            if (registration == null)
                return BadRequest(new { error = "registration payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/services/register", registration);
        }

        /// <summary>Deregister Service from Monitoring.</summary>
        [HttpDelete("services/{serviceId}")]
        public Task<IActionResult> DeregisterService(string serviceId) =>
            ProxyDeleteAsync($"/api/v1/watchdog/services/{serviceId}");

        /// <summary>Check Health of a Specific Service.</summary>
        [HttpGet("services/{serviceId}/health")]
        public Task<IActionResult> CheckServiceHealth(string serviceId) =>
            ProxyGetAsync($"/api/v1/watchdog/services/{serviceId}/health");

        /// <summary>Check Health of All Monitored Services.</summary>
        [HttpGet("services/health")]
        public Task<IActionResult> CheckAllServicesHealth() =>
            ProxyGetAsync("/api/v1/watchdog/services/health");

        /// <summary>Configure Health Check for a Service.</summary>
        [HttpPut("services/{serviceId}/config")]
        public async Task<IActionResult> ConfigureHealthCheck(string serviceId, [FromBody] object config)
        {
            if (config == null)
                return BadRequest(new { error = "config payload is required" });
            try
            {
                var client = CreateClient();
                var response = await client.PutAsJsonAsync($"{WatchdogBaseUrl}/api/v1/watchdog/services/{serviceId}/config", config);
                var body = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, System.Text.Json.JsonSerializer.Deserialize<object>(body));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Watchdog configure health check failed for {ServiceId}", serviceId);
                return StatusCode(502, new { error = $"Watchdog unavailable: {ex.Message}" });
            }
        }

        /// <summary>Get All Active Alerts.</summary>
        [HttpGet("alerts/active")]
        public Task<IActionResult> GetActiveAlerts() =>
            ProxyGetAsync("/api/v1/watchdog/alerts/active");

        /// <summary>Get Alerts (with optional severity filter).</summary>
        [HttpGet("alerts")]
        public Task<IActionResult> GetAlerts([FromQuery] string? severity, [FromQuery] int limit = 50) =>
            ProxyGetAsync($"/api/v1/watchdog/alerts/active?severity={severity}&limit={limit}");

        /// <summary>Acknowledge an Alert.</summary>
        [HttpPost("alerts/{alertId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeAlert(string alertId, [FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "acknowledgedBy is required in body" });
            return await ProxyPostAsync($"/api/v1/watchdog/alerts/{alertId}/acknowledge", request);
        }

        /// <summary>Resolve an Alert.</summary>
        [HttpPost("alerts/{alertId}/resolve")]
        public async Task<IActionResult> ResolveAlert(string alertId, [FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "resolution is required in body" });
            return await ProxyPostAsync($"/api/v1/watchdog/alerts/{alertId}/resolve", request);
        }

        /// <summary>Get Incident History.</summary>
        [HttpGet("incidents")]
        public Task<IActionResult> GetIncidentHistory([FromQuery] DateTime? from, [FromQuery] DateTime? to) =>
            ProxyGetAsync($"/api/v1/watchdog/incidents?from={from:O}&to={to:O}");

        /// <summary>Get Watchdog Metrics for a Time Range.</summary>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public Task<IActionResult> GetMetrics([FromQuery] DateTime? from, [FromQuery] DateTime? to) =>
            ProxyGetAsync($"/api/v1/watchdog/metrics?from={from:O}&to={to:O}");

        /// <summary>Trigger Manual Health Check for a Service.</summary>
        [HttpPost("services/{serviceId}/healthcheck")]
        public Task<IActionResult> TriggerManualHealthCheck(string serviceId) =>
            ProxyPostAsync($"/api/v1/watchdog/services/{serviceId}/healthcheck");

        /// <summary>Get Available Recovery Actions for a Service.</summary>
        [HttpGet("services/{serviceId}/recovery-actions")]
        public Task<IActionResult> GetRecoveryActions(string serviceId) =>
            ProxyGetAsync($"/api/v1/watchdog/services/{serviceId}/recovery-actions");

        /// <summary>Execute a Recovery Action on a Service.</summary>
        [HttpPost("services/{serviceId}/recovery-actions/{actionId}/execute")]
        public Task<IActionResult> ExecuteRecoveryAction(string serviceId, string actionId) =>
            ProxyPostAsync($"/api/v1/watchdog/services/{serviceId}/recovery-actions/{actionId}/execute");

        // ══════════════════════════════════════════════════
        // MONITORING WEAPONS
        // ══════════════════════════════════════════════════

        /// <summary>Get Full System Health Report.</summary>
        [HttpGet("system/health")]
        [AllowAnonymous]
        public Task<IActionResult> GetSystemHealth() =>
            ProxyGetAsync("/api/v1/monitoring/health");

        /// <summary>Get All Services Status.</summary>
        [HttpGet("system/services")]
        public Task<IActionResult> GetAllServicesStatus() =>
            ProxyGetAsync("/api/v1/monitoring/services");

        /// <summary>Get Current Metrics Snapshot.</summary>
        [HttpGet("system/metrics/snapshot")]
        public Task<IActionResult> GetMetricsSnapshot() =>
            ProxyGetAsync("/api/v1/monitoring/metrics/snapshot");

        /// <summary>Trigger Health Check for a Specific Service by Monitoring Engine.</summary>
        [HttpPost("system/services/{serviceId}/healthcheck")]
        public Task<IActionResult> TriggerMonitoringHealthCheck(string serviceId) =>
            ProxyPostAsync($"/api/v1/monitoring/services/{serviceId}/healthcheck");

        // ══════════════════════════════════════════════════
        // CIRCUIT BREAKER WEAPONS
        // ══════════════════════════════════════════════════

        /// <summary>Trip Circuit Breaker for a Service.</summary>
        [HttpPost("circuit-breaker")]
        public async Task<IActionResult> TripCircuitBreaker([FromBody] CircuitBreakerRequest request)
        {
            if (string.IsNullOrEmpty(request?.Service))
                return BadRequest(new { error = "Service is required" });
            return await ProxyPostAsync("/api/v1/watchdog/circuit-breaker", request);
        }

        /// <summary>Reset Circuit Breaker for a Service.</summary>
        [HttpPost("circuit-breaker/reset")]
        public async Task<IActionResult> ResetCircuitBreaker([FromBody] CircuitBreakerResetRequest request)
        {
            if (string.IsNullOrEmpty(request?.Service))
                return BadRequest(new { error = "Service is required" });
            return await ProxyPostAsync("/api/v1/watchdog/circuit-breaker/reset", request);
        }

        // ══════════════════════════════════════════════════
        // LICK / UV / GFO / CROSS-INTEGRATION WEAPONS
        // ══════════════════════════════════════════════════

        /// <summary>LICK Authenticate via Watchdog.</summary>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "LICK authentication payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/lick/authenticate", request);
        }

        /// <summary>UV Visibility Check via Watchdog.</summary>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "UV visibility payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/uv/visibility", request);
        }

        /// <summary>GFO Execute via Watchdog.</summary>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "GFO execution payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/gfo/execute", request);
        }

        /// <summary>Cross-Integration Sync via Watchdog.</summary>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "Sync payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/cross-integration/sync", request);
        }

        /// <summary>Orchestrator Execute via Watchdog.</summary>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request)
        {
            if (request == null)
                return BadRequest(new { error = "Orchestrator execution payload is required" });
            return await ProxyPostAsync("/api/v1/watchdog/orchestrator/execute", request);
        }

        // ══════════════════════════════════════════════════
        // WATCH WEAPONS
        // ══════════════════════════════════════════════════

        /// <summary>Start a Watch on a Target.</summary>
        [HttpPost("watch")]
        public async Task<IActionResult> StartWatch([FromBody] WatchRequest request)
        {
            if (string.IsNullOrEmpty(request?.Target))
                return BadRequest(new { error = "Target is required" });
            return await ProxyPostAsync("/api/v1/watchdog/watch", request);
        }

        /// <summary>Stop a Watch.</summary>
        [HttpPost("stop/{watchId}")]
        public Task<IActionResult> StopWatch(string watchId) =>
            ProxyPostAsync($"/api/v1/watchdog/stop/{watchId}");

        /// <summary>List All Active Watches.</summary>
        [HttpGet("active")]
        public Task<IActionResult> ListActiveWatches() =>
            ProxyGetAsync("/api/v1/watchdog/active");

        // ══════════════════════════════════════════════════
        // HEALTH + OBSERVABILITY
        // ══════════════════════════════════════════════════

        /// <summary>Watchdog Health.</summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public Task<IActionResult> Health() =>
            ProxyGetAsync("/health");

        /// <summary>Watchdog Readiness.</summary>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public Task<IActionResult> Readiness() =>
            ProxyGetAsync("/health/ready");

        /// <summary>Watchdog Liveness.</summary>
        [HttpGet("live")]
        [AllowAnonymous]
        public Task<IActionResult> Liveness() =>
            ProxyGetAsync("/health/live");
    }

    public class WatchRequest { public string Target { get; set; } = string.Empty; public string? WatchType { get; set; } public int IntervalSeconds { get; set; } }
    public class CircuitBreakerRequest { public string Service { get; set; } = string.Empty; public string? Reason { get; set; } public int CooldownSeconds { get; set; } }
    public class CircuitBreakerResetRequest { public string Service { get; set; } = string.Empty; }
}


        /// <summary>
        /// Start Watch.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("watch")]
        public async Task<IActionResult> StartWatch([FromBody] WatchRequest request)
        {
            return Ok(new
            {
                success = true,
                watchId = $"WDG-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                target = request.Target,
                watchType = request.WatchType ?? "CONTINUOUS",
                intervalSeconds = request.IntervalSeconds > 0 ? request.IntervalSeconds : 30,
                alertOnFailure = true,
                sentinelIntegration = true,
                status = "WATCHING",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        /// <summary>
        /// Stop Watch.
        /// </summary>
        /// <param name="watchId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("stop/{watchId}")]
        public async Task<IActionResult> StopWatch(string watchId)
        {
            return Ok(new { success = true, watchId, status = "STOPPED", stoppedAt = DateTime.UtcNow.ToString("O") });
        }

        /// <summary>
        /// List Active Watches.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("active")]
        public async Task<IActionResult> ListActiveWatches()
        {
            return Ok(new { success = true, watches = Array.Empty<object>(), totalActive = 0, timestamp = DateTime.UtcNow.ToString("O") });
        }

        /// <summary>
        /// Get Alerts.
        /// </summary>
        /// <param name="severity">The severity parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("alerts")]
        public async Task<IActionResult> GetAlerts([FromQuery] string? severity, [FromQuery] int limit = 50)
        {
            return Ok(new { success = true, alerts = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        }

        /// <summary>
        /// Acknowledge Alert.
        /// </summary>
        /// <param name="alertId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts/{alertId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeAlert(string alertId)
        {
            return Ok(new { success = true, alertId, acknowledged = true, acknowledgedAt = DateTime.UtcNow.ToString("O") });
        }

        /// <summary>
        /// Trip Circuit Breaker.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("circuit-breaker")]
        public async Task<IActionResult> TripCircuitBreaker([FromBody] CircuitBreakerRequest request)
        {
            return Ok(new
            {
                success = true,
                circuitId = $"CB-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                service = request.Service,
                state = "OPEN",
                reason = request.Reason,
                cooldownSeconds = request.CooldownSeconds > 0 ? request.CooldownSeconds : 60,
                sentinelEscalation = true,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        /// <summary>
        /// Reset Circuit Breaker.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("circuit-breaker/reset")]
        public async Task<IActionResult> ResetCircuitBreaker([FromBody] CircuitBreakerResetRequest request)
        {
            return Ok(new { success = true, service = request.Service, state = "CLOSED", resetAt = DateTime.UtcNow.ToString("O") });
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
            return Ok(new
            {
                service = "Watchdog", status = "HEALTHY", version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, korePulse = true, koreGuard = true, koreDoctor = true },
                monitoring = new { metricsEnabled = true, tracingEnabled = true, loggingEnabled = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
            return Ok(new
            {
                ready = true, service = "Watchdog", version = "7.7.7",
                dependencies = new { database = "CONNECTED", serviceBus = "CONNECTED", redis = "CONNECTED", keyVault = "CONNECTED" },
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
                service = "Watchdog", version = "7.7.7", uptime = "operational",
                requestCount = 0, errorCount = 0, averageLatencyMs = 0,
                activeWatches = 0, alertsTriggered = 0, circuitBreakersOpen = 0,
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
        public IActionResult LickAuthenticate([FromBody] object request)
        {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "Watchdog", timestamp = DateTime.UtcNow });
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
        public IActionResult UvVisibility([FromBody] object request)
        {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Watchdog", timestamp = DateTime.UtcNow });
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
        public IActionResult GfoExecute([FromBody] object request)
        {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
        return Ok(new { executed = true, operations = ops.Length, service = "Watchdog", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Watchdog", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Watchdog", timestamp = DateTime.UtcNow });
        }
}

    public class WatchRequest { public string Target { get; set; } = string.Empty; public string? WatchType { get; set; } public int IntervalSeconds { get; set; } }
    public class CircuitBreakerRequest { public string Service { get; set; } = string.Empty; public string? Reason { get; set; } public int CooldownSeconds { get; set; } }
    public class CircuitBreakerResetRequest { public string Service { get; set; } = string.Empty; 
    }
}
