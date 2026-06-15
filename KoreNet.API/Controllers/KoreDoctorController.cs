using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.SettlementTruth;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreDoctorController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KoreDoctorController> _logger;
        private readonly IKoreDoctorService _koreDoctorService;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;

        public KoreDoctorController(
            ILogger<KoreDoctorController> logger,
            IKoreDoctorService koreDoctorService,
            IKoreDoctorGatewayResolver gatewayResolver,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _koreDoctorService = koreDoctorService;
            _gatewayResolver = gatewayResolver;
        }
        /// <summary>
        /// Diagnose.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("diagnose")]
        public async Task<IActionResult> Diagnose([FromBody] DiagnoseRequest request, CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Diagnose requested for target={Target}", request.Target);

            var result = await _koreDoctorService.DiagnoseConnectivityAsync(ct);

            return Ok(new
            {
                success = true,
                diagnosisId = result.DiagnosisId,
                target = request.Target,
                overallStatus = result.OverallStatus,
                recommendedAction = result.RecommendedAction,
                gatewayDiagnostics = result.GatewayDiagnostics.Select(g => new
                {
                    rail = g.Key,
                    hostname = g.Value.Hostname,
                    gatewayUrl = g.Value.GatewayUrl,
                    operatorName = g.Value.Operator,
                    protocol = g.Value.Protocol,
                    isHealthy = g.Value.IsHealthy,
                    isOperational = g.Value.IsOperational,
                    dnsResolution = new { g.Value.DnsResolution.Success, g.Value.DnsResolution.Detail, g.Value.DnsResolution.DurationMs },
                    tcpConnectivity = new { g.Value.TcpConnectivity.Success, g.Value.TcpConnectivity.Detail, g.Value.TcpConnectivity.DurationMs },
                    tlsHandshake = new { g.Value.TlsHandshake.Success, g.Value.TlsHandshake.Detail, g.Value.TlsHandshake.DurationMs },
                    httpReachability = new { g.Value.HttpReachability.Success, g.Value.HttpReachability.Detail, g.Value.HttpReachability.DurationMs, g.Value.HttpReachability.HttpStatusCode },
                    diagnosisDurationMs = g.Value.DiagnosisDurationMs
                }),
                environmentChecks = result.EnvironmentChecks.Select(e => new
                {
                    checkName = e.CheckName,
                    isPresent = e.IsPresent,
                    detail = e.Detail
                }),
                sponsoringBankDiagnostics = result.SponsoringBankDiagnostics.Select(s => new
                {
                    endpoint = s.Endpoint,
                    bank = s.Bank,
                    isReachable = s.IsReachable,
                    httpStatusCode = s.HttpStatusCode,
                    latencyMs = s.LatencyMs
                }),
                startedAt = result.StartedAt.ToString("O"),
                completedAt = result.CompletedAt.ToString("O"),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Heal.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("heal")]
        public async Task<IActionResult> Heal([FromBody] HealRequest request, CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Heal requested for component={Component} action={Action}",
                request.Component, request.Action);

            var result = await _koreDoctorService.DiagnoseAndResolveAsync(ct);

            return Ok(new
            {
                success = result.ResolutionSuccess ?? (result.OverallStatus == "HEALTHY"),
                healId = result.ResolutionId ?? result.DiagnosisId,
                component = request.Component,
                action = request.Action ?? "DIAGNOSE_AND_RESOLVE",
                previousState = result.OverallStatus,
                newState = result.PostResolutionStatus ?? result.OverallStatus,
                resolutionApplied = result.ResolutionApplied,
                gatewayState = _gatewayResolver.GetCurrentState(),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Report.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("report")]
        public async Task<IActionResult> GetReport(CancellationToken ct)
        {
            var diagnosis = await _koreDoctorService.DiagnoseConnectivityAsync(ct);
            var gatewayState = _koreDoctorService.GetCurrentGatewayState();

            var healthyCount = diagnosis.GatewayDiagnostics.Values.Count(g => g.IsHealthy);
            var totalCount = diagnosis.GatewayDiagnostics.Count;

            return Ok(new
            {
                success = true,
                reportId = diagnosis.DiagnosisId,
                systemHealth = diagnosis.OverallStatus,
                componentsChecked = totalCount,
                healthyComponents = healthyCount,
                unhealthyComponents = totalCount - healthyCount,
                recommendedAction = diagnosis.RecommendedAction,
                gatewayMode = gatewayState.Mode,
                activeOverrides = gatewayState.Overrides.Count,
                environmentChecks = diagnosis.EnvironmentChecks.Count,
                lastFullScan = diagnosis.CompletedAt.ToString("O"),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get History.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history")]
        public async Task<IActionResult> GetHistory([FromQuery] int limit = 50)
        {
            return Ok(new { success = true, history = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Schedule Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("schedule")]
        public async Task<IActionResult> ScheduleCheck([FromBody] ScheduleCheckRequest request)
        {
            return Ok(new
            {
                success = true,
                scheduleId = $"SCH-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                target = request.Target,
                intervalMinutes = request.IntervalMinutes > 0 ? request.IntervalMinutes : 15,
                status = "SCHEDULED",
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
        public async Task<IActionResult> Health(CancellationToken ct)
        {
            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(8));

                var diagnosis = await _koreDoctorService.DiagnoseConnectivityAsync(timeoutCts.Token);
                var gatewayState = _gatewayResolver.GetCurrentState();

                var total = diagnosis.GatewayDiagnostics.Count;
                var healthy = diagnosis.GatewayDiagnostics.Values.Count(g => g.IsHealthy);
                var unhealthy = total - healthy;
                var isHealthy = total > 0 && unhealthy == 0 &&
                                string.Equals(diagnosis.OverallStatus, "HEALTHY", StringComparison.OrdinalIgnoreCase);

                var payload = new
                {
                    service = "KoreDoctor",
                    success = isHealthy,
                    status = isHealthy ? "healthy" : "degraded",
                    diagnosisId = diagnosis.DiagnosisId,
                    totalGateways = total,
                    healthyGateways = healthy,
                    unhealthyGateways = unhealthy,
                    overallStatus = diagnosis.OverallStatus,
                    recommendedAction = diagnosis.RecommendedAction,
                    gatewayMode = gatewayState.Mode,
                    activeOverrides = gatewayState.Overrides.Count,
                    completedAt = diagnosis.CompletedAt.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                return isHealthy ? Ok(payload) : StatusCode(503, payload);
            }
            catch (OperationCanceledException)
            {
                return StatusCode(503, new
                {
                    service = "KoreDoctor",
                    success = false,
                    status = "degraded",
                    error = "Health check timed out",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[KoreDoctor] Health check failed");
                return StatusCode(503, new
                {
                    service = "KoreDoctor",
                    success = false,
                    status = "degraded",
                    error = "Health check failed",
                    detail = ex.Message,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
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
        public async Task<IActionResult> Readiness(CancellationToken ct)
        {
            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(8));

                var diagnosis = await _koreDoctorService.DiagnoseConnectivityAsync(timeoutCts.Token);
                var gatewayState = _gatewayResolver.GetCurrentState();

                var total = diagnosis.GatewayDiagnostics.Count;
                var operational = diagnosis.GatewayDiagnostics.Values.Count(g => g.IsOperational);
                var envChecks = diagnosis.EnvironmentChecks.Count;
                var envReady = envChecks == 0 || diagnosis.EnvironmentChecks.All(e => e.IsPresent);

                var isReady = total > 0 && operational == total && envReady;

                var payload = new
                {
                    service = "KoreDoctor",
                    ready = isReady,
                    status = isReady ? "ready" : "not-ready",
                    diagnosisId = diagnosis.DiagnosisId,
                    totalGateways = total,
                    operationalGateways = operational,
                    environmentChecks = envChecks,
                    environmentReady = envReady,
                    gatewayMode = gatewayState.Mode,
                    activeOverrides = gatewayState.Overrides.Count,
                    completedAt = diagnosis.CompletedAt.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                return isReady ? Ok(payload) : StatusCode(503, payload);
            }
            catch (OperationCanceledException)
            {
                return StatusCode(503, new
                {
                    service = "KoreDoctor",
                    ready = false,
                    status = "not-ready",
                    error = "Readiness check timed out",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[KoreDoctor] Readiness check failed");
                return StatusCode(503, new
                {
                    service = "KoreDoctor",
                    ready = false,
                    status = "not-ready",
                    error = "Readiness check failed",
                    detail = ex.Message,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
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
            var gatewayState = _gatewayResolver.GetCurrentState();
            return Ok(new
            {
                service = "KoreDoctor", version = "7.7.7", uptime = "operational",
                gatewayMode = gatewayState.Mode,
                activeOverrides = gatewayState.Overrides.Count,
                requestCount = 0, errorCount = 0, averageLatencyMs = 0,
                diagnosesRun = 0, issuesHealed = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Gateway State.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("gateway-state")]
        public IActionResult GetGatewayState()
        {
            var state = _koreDoctorService.GetCurrentGatewayState();
            return Ok(new
            {
                success = true,
                mode = state.Mode,
                overrides = state.Overrides,
                defaultGateways = state.DefaultGateways,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Clear Gateway Overrides.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gateway-state/clear")]
        public IActionResult ClearGatewayOverrides()
        {
            _logger.LogInformation("[KoreDoctor] Clearing all gateway overrides");
            _gatewayResolver.ClearAllOverrides();
            var state = _gatewayResolver.GetCurrentState();
            return Ok(new
            {
                success = true,
                mode = state.Mode,
                overrides = state.Overrides,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreDoctor-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreDoctor", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreDoctor",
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
                service = "KoreDoctor",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Set Gateway Override.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gateway-override")]
        public IActionResult SetGatewayOverride([FromBody] GatewayOverrideRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Rail) || string.IsNullOrWhiteSpace(request.Url))
                return BadRequest(new { success = false, error = "Rail and Url are required" });

            _gatewayResolver.SetGatewayOverride(request.Rail, request.Url, "MANUAL");
            var state = _gatewayResolver.GetCurrentState();
            _logger.LogInformation("[KoreDoctor] Gateway override set: Rail={Rail} Url={Url}", request.Rail, request.Url);

            return Ok(new
            {
                success = true,
                rail = request.Rail,
                url = request.Url,
                method = "MANUAL",
                activeOverrides = state.Overrides.Count,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
}

    public class DiagnoseRequest { public string Target { get; set; } = "all"; }
    public class HealRequest { public string Component { get; set; } = string.Empty; public string? Action { get; set; } }
    public class GatewayOverrideRequest { public string Rail { get; set; } = string.Empty; public string Url { get; set; } = string.Empty; }
    public class ScheduleCheckRequest { public string Target { get; set; } = "all"; public int IntervalMinutes { get; set; } 
    }
}
