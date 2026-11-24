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
using KoreNet.API.Models;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/flashloan")]
    [Authorize]
    public partial class FlashLoanController : ControllerBase
    {
        private readonly IFlashLoanService _flashLoanService;
        private readonly ILogger<FlashLoanController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public FlashLoanController(IFlashLoanService flashLoanService, ILogger<FlashLoanController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _flashLoanService = flashLoanService;
            _logger = logger;
        }
        /// <summary>
        /// Initiate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] FlashLoanInitRequest request, CancellationToken ct = default)
        {
            // Wired to the korenet-flashloan backend via IFlashLoanService. When
            // the backend is unreachable the service reports service_unavailable
            // and this endpoint returns 503 rather than a fabricated loan/fee.
            return await ExecuteFlashLoanOperationAsync("initiate", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["borrowerAddress"] = request.BorrowerAddress,
                ["callbackContract"] = request.CallbackContract,
                ["blockDeadline"] = request.BlockDeadline
            }, ct);
        }
        /// <summary>
        /// Execute.
        /// </summary>
        /// <param name="loanId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{loanId}/execute")]
        public async Task<IActionResult> Execute(string loanId, CancellationToken ct = default)
        {
            return await ExecuteFlashLoanOperationAsync("execute", new Dictionary<string, object>
            {
                ["loanId"] = loanId
            }, ct);
        }
        /// <summary>
        /// Settle.
        /// </summary>
        /// <param name="loanId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{loanId}/settle")]
        public async Task<IActionResult> Settle(string loanId, CancellationToken ct = default)
        {
            return await ExecuteFlashLoanOperationAsync("settle", new Dictionary<string, object>
            {
                ["loanId"] = loanId
            }, ct);
        }
        /// <summary>
        /// Get Loan.
        /// </summary>
        /// <param name="loanId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{loanId}")]
        public async Task<IActionResult> GetLoan(string loanId, CancellationToken ct = default)
        {
            // Loan state is read from the korenet-flashloan backend, never assumed.
            var result = await _flashLoanService.GetStatusAsync(loanId, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsFlashLoanServiceUnavailable(element))
            {
                return FlashLoanServiceUnavailable(loanId);
            }

            return Ok(element);
        }
        /// <summary>
        /// Get Pools.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pools")]
        public async Task<IActionResult> GetPools(CancellationToken ct = default)
        {
            return await ExecuteFlashLoanOperationAsync("pools", new Dictionary<string, object>(), ct);
        }
        /// <summary>
        /// Validate Flash Loan.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate")]
        public async Task<IActionResult> ValidateFlashLoan([FromBody] FlashLoanValidationRequest request, CancellationToken ct = default)
        {
            return await ExecuteFlashLoanOperationAsync("validate", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["borrowerAddress"] = request.BorrowerAddress,
                ["callbackContract"] = request.CallbackContract
            }, ct);
        }
        /// <summary>
        /// Executes an operation against the korenet-flashloan backend via
        /// <see cref="IFlashLoanService"/>. Returns 503 when the backend is
        /// unreachable instead of fabricating a success/terminal status.
        /// </summary>
        private async Task<IActionResult> ExecuteFlashLoanOperationAsync(
            string operation, Dictionary<string, object> parameters, CancellationToken ct)
        {
            var result = await _flashLoanService.ExecuteAsync(operation, parameters, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsFlashLoanServiceUnavailable(element))
            {
                return FlashLoanServiceUnavailable(operation);
            }

            return Ok(element);
        }

        private static bool IsFlashLoanServiceUnavailable(JsonElement element)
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

        private IActionResult FlashLoanServiceUnavailable(string operation) =>
            StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                status = "UNAVAILABLE",
                operation,
                error = "FlashLoan backend service (korenet-flashloan) is unreachable; no loan state can be confirmed.",
                missingDependency = "korenet-flashloan service",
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "FlashLoan-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("FlashLoan", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "FlashLoan",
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
                service = "FlashLoan",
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
                service = "FlashLoan",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class FlashLoanInitRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "KUSD";
        public string BorrowerAddress { get; set; } = string.Empty;
        public string CallbackContract { get; set; } = string.Empty;
        public int BlockDeadline { get; set; } = 1;
    }

    public class FlashLoanValidationRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "KUSD";
        public string BorrowerAddress { get; set; } = string.Empty;
        public string CallbackContract { get; set; } = string.Empty;
    




    }
}
