using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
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
            ?? "http://korenet-akskoreneet-watchdog.korenet.svc.cluster.local:8080";

        public WatchdogController(ILogger<WatchdogController> logger, IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
        }

        private HttpClient CreateClient()
        {
            var client = _httpClientFactory.CreateClient("watchdog");
            var authorization = Request.Headers.Authorization.ToString();
            if (AuthenticationHeaderValue.TryParse(authorization, out var parsed))
            {
                client.DefaultRequestHeaders.Authorization = parsed;
            }
            return client;
        }

        /// <summary>
        /// Relays an upstream watchdog response without losing its status code.
        /// An empty or non-JSON body is reported as-is rather than being parsed and
        /// surfacing as a misleading 502, which previously hid upstream 401s and 404s.
        /// </summary>
        private IActionResult RelayResponse(int statusCode, string body, string path)
        {
            if (string.IsNullOrWhiteSpace(body))
            {
                _logger.LogWarning(
                    "Watchdog proxy {Path} returned {StatusCode} with an empty body", path, statusCode);
                return StatusCode(statusCode, new
                {
                    error = "Watchdog returned an empty response",
                    upstreamStatus = statusCode,
                    path
                });
            }

            try
            {
                return StatusCode(statusCode, System.Text.Json.JsonSerializer.Deserialize<object>(body));
            }
            catch (System.Text.Json.JsonException)
            {
                _logger.LogWarning(
                    "Watchdog proxy {Path} returned {StatusCode} with a non-JSON body", path, statusCode);
                return StatusCode(statusCode, new
                {
                    error = "Watchdog returned a non-JSON response",
                    upstreamStatus = statusCode,
                    path,
                    body
                });
            }
        }

        private async Task<IActionResult> ProxyGetAsync(string path)
        {
            try
            {
                var client = CreateClient();
                var response = await client.GetAsync($"{WatchdogBaseUrl}{path}");
                var body = await response.Content.ReadAsStringAsync();
                return RelayResponse((int)response.StatusCode, body, path);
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
                return RelayResponse((int)response.StatusCode, body, path);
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
                return RelayResponse((int)response.StatusCode, body, path);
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
                return RelayResponse((int)response.StatusCode, body, $"/api/v1/watchdog/services/{serviceId}/config");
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
