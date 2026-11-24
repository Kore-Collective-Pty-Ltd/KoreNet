using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KmaController : ControllerBase
    {
        private readonly IKmaService _kmaService;
        private readonly ILogger<KmaController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public KmaController(IKmaService kmaService, ILogger<KmaController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _kmaService = kmaService;
            _logger = logger;
        }
        /// <summary>
        /// Register.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<IActionResult> Register([FromBody] KmaRegisterRequest request, CancellationToken ct = default)
        {
            // Wired to the korenet-kma backend via IKmaService. When the backend
            // is unreachable the service reports service_unavailable and this
            // endpoint returns 503 rather than a fabricated wallet/vault.
            return await ExecuteKmaOperationAsync("register", new Dictionary<string, object>
            {
                ["address"] = request.Address,
                ["fullName"] = request.FullName,
                ["email"] = request.Email
            }, ct);
        }
        /// <summary>
        /// Get Kma Details.
        /// </summary>
        /// <param name="kmaId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{kmaId}")]
        public async Task<IActionResult> GetKmaDetails(string kmaId, CancellationToken ct = default)
        {
            // KMA state is read from the korenet-kma backend, never assumed.
            var result = await _kmaService.GetStatusAsync(kmaId, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsKmaServiceUnavailable(element))
            {
                return KmaServiceUnavailable(kmaId);
            }

            return Ok(element);
        }
        /// <summary>
        /// Deposit.
        /// </summary>
        /// <param name="kmaId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{kmaId}/deposit")]
        public async Task<IActionResult> Deposit(string kmaId, [FromBody] KmaDepositRequest request, CancellationToken ct = default)
        {
            return await ExecuteKmaOperationAsync("deposit", new Dictionary<string, object>
            {
                ["kmaId"] = kmaId,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["destination"] = request.Destination ?? "koresafe"
            }, ct);
        }
        /// <summary>
        /// Withdraw.
        /// </summary>
        /// <param name="kmaId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{kmaId}/withdraw")]
        public async Task<IActionResult> Withdraw(string kmaId, [FromBody] KmaWithdrawRequest request, CancellationToken ct = default)
        {
            return await ExecuteKmaOperationAsync("withdraw", new Dictionary<string, object>
            {
                ["kmaId"] = kmaId,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["toAddress"] = request.ToAddress
            }, ct);
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="kmaId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{kmaId}/balance")]
        public async Task<IActionResult> GetBalance(string kmaId, CancellationToken ct = default)
        {
            return await ExecuteKmaOperationAsync("balance", new Dictionary<string, object>
            {
                ["kmaId"] = kmaId
            }, ct);
        }
        /// <summary>
        /// Transfer.
        /// </summary>
        /// <param name="kmaId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{kmaId}/transfer")]
        public async Task<IActionResult> Transfer(string kmaId, [FromBody] KmaTransferRequest request, CancellationToken ct = default)
        {
            return await ExecuteKmaOperationAsync("transfer", new Dictionary<string, object>
            {
                ["kmaId"] = kmaId,
                ["toKmaId"] = request.ToKmaId,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency
            }, ct);
        }
        /// <summary>
        /// Executes an operation against the korenet-kma backend via
        /// <see cref="IKmaService"/>. Returns 503 when the backend is
        /// unreachable instead of fabricating a success/terminal status.
        /// </summary>
        private async Task<IActionResult> ExecuteKmaOperationAsync(
            string operation, Dictionary<string, object> parameters, CancellationToken ct)
        {
            var result = await _kmaService.ExecuteAsync(operation, parameters, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsKmaServiceUnavailable(element))
            {
                return KmaServiceUnavailable(operation);
            }

            return Ok(element);
        }

        private static bool IsKmaServiceUnavailable(JsonElement element)
        {
            if (element.ValueKind != JsonValueKind.Object)
            {
                return false;
            }

            var unavailable = element.TryGetProperty("reason", out var reason)
                && reason.ValueKind == JsonValueKind.String
                && string.Equals(reason.GetString(), "service_unavailable", StringComparison.OrdinalIgnoreCase);

            var failedUnknown = element.TryGetProperty("success", out var success)
                && success.ValueKind == JsonValueKind.False
                && element.TryGetProperty("status", out var status)
                && status.ValueKind == JsonValueKind.String
                && string.Equals(status.GetString(), "UNKNOWN", StringComparison.OrdinalIgnoreCase);

            return unavailable || failedUnknown;
        }

        private IActionResult KmaServiceUnavailable(string operation) =>
            StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                status = "UNAVAILABLE",
                operation,
                error = "KMA backend service (korenet-kma) is unreachable; no KMA state can be confirmed.",
                missingDependency = "korenet-kma service",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> Health()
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
        public async Task<IActionResult> Readiness()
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
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "KMA",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Kma-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Kma", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Kma",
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
                service = "Kma",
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

    public class KmaRegisterRequest
    {
        public string Address { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
    }

    public class KmaDepositRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Destination { get; set; }
    }

    public class KmaWithdrawRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string ToAddress { get; set; } = string.Empty;
    }

    public class KmaTransferRequest
    {
        public string ToKmaId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    
    }
}
