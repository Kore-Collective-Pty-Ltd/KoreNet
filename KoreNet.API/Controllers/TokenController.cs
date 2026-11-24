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
    public partial class TokenController : ControllerBase
    {
        private readonly ITokenService _tokenService;
        private readonly ILogger<TokenController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public TokenController(ITokenService tokenService, ILogger<TokenController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _tokenService = tokenService;
            _logger = logger;
        }
        /// <summary>
        /// Create Token.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        public async Task<IActionResult> CreateToken([FromBody] CreateTokenRequest request, CancellationToken ct = default)
        {
            // Wired to the korenet-tokens backend via ITokenService. When the
            // backend is unreachable the service reports service_unavailable and
            // this endpoint returns 503 rather than a fabricated token/contract.
            return await ExecuteTokenOperationAsync("create", new Dictionary<string, object>
            {
                ["name"] = request.Name,
                ["symbol"] = request.Symbol,
                ["decimals"] = request.Decimals,
                ["initialSupply"] = request.InitialSupply,
                ["network"] = request.Network ?? "korechain"
            }, ct);
        }
        /// <summary>
        /// Mint Tokens.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{tokenId}/mint")]
        public async Task<IActionResult> MintTokens(string tokenId, [FromBody] TokenMintRequest request, CancellationToken ct = default)
        {
            return await ExecuteTokenOperationAsync("mint", new Dictionary<string, object>
            {
                ["tokenId"] = tokenId,
                ["amount"] = request.Amount,
                ["toAddress"] = request.ToAddress
            }, ct);
        }
        /// <summary>
        /// Burn Tokens.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{tokenId}/burn")]
        public async Task<IActionResult> BurnTokens(string tokenId, [FromBody] TokenBurnRequest request, CancellationToken ct = default)
        {
            return await ExecuteTokenOperationAsync("burn", new Dictionary<string, object>
            {
                ["tokenId"] = tokenId,
                ["amount"] = request.Amount,
                ["fromAddress"] = request.FromAddress
            }, ct);
        }
        /// <summary>
        /// Transfer Tokens.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{tokenId}/transfer")]
        public async Task<IActionResult> TransferTokens(string tokenId, [FromBody] TokenTransferRequest request, CancellationToken ct = default)
        {
            return await ExecuteTokenOperationAsync("transfer", new Dictionary<string, object>
            {
                ["tokenId"] = tokenId,
                ["fromAddress"] = request.FromAddress,
                ["toAddress"] = request.ToAddress,
                ["amount"] = request.Amount
            }, ct);
        }
        /// <summary>
        /// Get Token.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{tokenId}")]
        public async Task<IActionResult> GetToken(string tokenId, CancellationToken ct = default)
        {
            // Token state is read from the korenet-tokens backend, never assumed.
            var result = await _tokenService.GetStatusAsync(tokenId, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsTokenServiceUnavailable(element))
            {
                return TokenServiceUnavailable(tokenId);
            }

            return Ok(element);
        }
        /// <summary>
        /// Get Token Balance.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <param name="address">The address parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{tokenId}/balance/{address}")]
        public async Task<IActionResult> GetTokenBalance(string tokenId, string address, CancellationToken ct = default)
        {
            return await ExecuteTokenOperationAsync("balance", new Dictionary<string, object>
            {
                ["tokenId"] = tokenId,
                ["address"] = address
            }, ct);
        }
        /// <summary>
        /// Executes an operation against the korenet-tokens backend via
        /// <see cref="ITokenService"/>. Returns 503 when the backend is
        /// unreachable instead of fabricating a success/terminal status.
        /// </summary>
        private async Task<IActionResult> ExecuteTokenOperationAsync(
            string operation, Dictionary<string, object> parameters, CancellationToken ct)
        {
            var result = await _tokenService.ExecuteAsync(operation, parameters, ct);
            var element = JsonSerializer.SerializeToElement(result);
            if (IsTokenServiceUnavailable(element))
            {
                return TokenServiceUnavailable(operation);
            }

            return Ok(element);
        }

        private static bool IsTokenServiceUnavailable(JsonElement element)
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

        private IActionResult TokenServiceUnavailable(string operation) =>
            StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                status = "UNAVAILABLE",
                operation,
                error = "Token backend service (korenet-tokens) is unreachable; no token state can be confirmed.",
                missingDependency = "korenet-tokens service",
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
                service = "Token",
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Token-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Token", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Token",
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
                service = "Token",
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

    public class CreateTokenRequest
    {
        public string Name { get; set; } = string.Empty;
        public string Symbol { get; set; } = string.Empty;
        public int Decimals { get; set; } = 18;
        public decimal InitialSupply { get; set; }
        public string? Network { get; set; }
    }

    public class TokenMintRequest
    {
        public decimal Amount { get; set; }
        public string ToAddress { get; set; } = string.Empty;
    }

    public class TokenBurnRequest
    {
        public decimal Amount { get; set; }
        public string FromAddress { get; set; } = string.Empty;
    }

    public class TokenTransferRequest
    {
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    
    }
}
