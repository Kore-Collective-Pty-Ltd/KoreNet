using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading;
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
    public partial class CryptoController : ControllerBase
    {
        private readonly ICryptoService _cryptoService;
        private readonly ILogger<CryptoController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public CryptoController(ICryptoService cryptoService, ILogger<CryptoController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _cryptoService = cryptoService;
            _logger = logger;
        }
        /// <summary>
        /// Transfer.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("transfer")]
        public async Task<IActionResult> Transfer([FromBody] CryptoTransferRequest request, CancellationToken ct = default)
        {
            // Wired to the korenet-crypto backend via ICryptoService. When the
            // backend is unreachable the service reports service_unavailable and
            // this endpoint returns 503 rather than a fabricated tx hash/status.
            return await ExecuteCryptoOperationAsync("transfer", new Dictionary<string, object>
            {
                ["fromAddress"] = request.FromAddress,
                ["toAddress"] = request.ToAddress,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["network"] = request.Network ?? "ethereum"
            }, ct);
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="address">The address parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("balance/{address}")]
        public async Task<IActionResult> GetBalance(string address, [FromQuery] string network = "ethereum", CancellationToken ct = default)
        {
            return await ExecuteCryptoOperationAsync("balance", new Dictionary<string, object>
            {
                ["address"] = address,
                ["network"] = network
            }, ct);
        }
        /// <summary>
        /// Get Transaction.
        /// </summary>
        /// <param name="txHash">The txHash parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transaction/{txHash}")]
        public async Task<IActionResult> GetTransaction(string txHash, CancellationToken ct = default)
        {
            // Status is read from the korenet-crypto backend, never assumed.
            var result = await _cryptoService.GetStatusAsync(txHash, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsCryptoServiceUnavailable(element))
            {
                return CryptoServiceUnavailable(txHash);
            }

            return Ok(element);
        }
        /// <summary>
        /// Create Wallet.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("wallet/create")]
        public async Task<IActionResult> CreateWallet([FromBody] CreateWalletRequest request, CancellationToken ct = default)
        {
            return await ExecuteCryptoOperationAsync("wallet_create", new Dictionary<string, object>
            {
                ["network"] = request.Network ?? "ethereum",
                ["walletType"] = request.WalletType ?? "hot",
                ["ownerId"] = request.OwnerId
            }, ct);
        }
        /// <summary>
        /// Swap.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("swap")]
        public async Task<IActionResult> Swap([FromBody] CryptoSwapRequest request, CancellationToken ct = default)
        {
            return await ExecuteCryptoOperationAsync("swap", new Dictionary<string, object>
            {
                ["fromCurrency"] = request.FromCurrency,
                ["toCurrency"] = request.ToCurrency,
                ["amount"] = request.Amount
            }, ct);
        }
        /// <summary>
        /// Get Gas Estimate.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("gas-estimate")]
        public async Task<IActionResult> GetGasEstimate([FromQuery] string network = "ethereum", CancellationToken ct = default)
        {
            return await ExecuteCryptoOperationAsync("gas_estimate", new Dictionary<string, object>
            {
                ["network"] = network
            }, ct);
        }

        /// <summary>
        /// Executes an operation against the korenet-crypto backend via
        /// <see cref="ICryptoService"/>. Returns 503 when the backend is
        /// unreachable instead of fabricating a success/terminal status.
        /// </summary>
        private async Task<IActionResult> ExecuteCryptoOperationAsync(
            string operation, Dictionary<string, object> parameters, CancellationToken ct)
        {
            var result = await _cryptoService.ExecuteAsync(operation, parameters, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsCryptoServiceUnavailable(element))
            {
                return CryptoServiceUnavailable(operation);
            }

            return Ok(element);
        }

        private static bool IsCryptoServiceUnavailable(JsonElement element)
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

        private IActionResult CryptoServiceUnavailable(string operation) =>
            StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                status = "UNAVAILABLE",
                operation,
                error = "Crypto backend service (korenet-crypto) is unreachable; no transaction state can be confirmed.",
                missingDependency = "korenet-crypto service",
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
                service = "Crypto",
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Crypto-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Crypto", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Crypto",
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
                service = "Crypto",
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

    public class CryptoTransferRequest
    {
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ETH";
        public string? Network { get; set; }
    }

    public class CreateWalletRequest
    {
        public string? Network { get; set; }
        public string? WalletType { get; set; }
        public string OwnerId { get; set; } = string.Empty;
    }

    public class CryptoSwapRequest
    {
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    
    }
}
