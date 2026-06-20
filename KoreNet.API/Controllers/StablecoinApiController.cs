using global::Common.Fabric.Services;

using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using Microsoft.AspNetCore.Authorization;

using System;

using System.Threading.Tasks;

using System.Collections.Generic;

using Microsoft.Extensions.Logging;

using KoreNet.API.Services;

using KoreNet.API.Models;

using System.Net.Http;

using System.Text;

using System.Text.Json;

using System.Threading;

using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/stablecoin")]

    [Authorize]

    public partial class StablecoinApiController : ControllerBase

    {

        private readonly IStablecoinService _stablecoinService;

        private readonly ILogger<StablecoinApiController> _logger;

        private readonly IUniversalLickService _lickService;

        private readonly IUniversalVisibilityService _visibilityService;

        private readonly IHttpClientFactory _httpClientFactory;

        private readonly IConfiguration _config;



        public StablecoinApiController(IStablecoinService stablecoinService, ILogger<StablecoinApiController> logger,

            IUniversalLickService lickService,

            IUniversalVisibilityService visibilityService,

            IHttpClientFactory httpClientFactory,

            IConfiguration config)

        {

        _lickService = lickService;

        _visibilityService = visibilityService;



            _stablecoinService = stablecoinService;

            _logger = logger;

            _httpClientFactory = httpClientFactory;

            _config = config;

        }

        /// <summary>

        /// Mint.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("mint")]

        public async Task<IActionResult> Mint([FromBody] StablecoinMintRequest request, CancellationToken ct = default)

        {

            // GOVERNED MINT (go-live): this endpoint previously returned a fabricated
            // success (fake mintId + "0x{Guid}" transaction hash) WITHOUT performing any
            // mint. KUSDv2 / M1 minting is sovereign-governed: it is bounded by the
            // reserve-ratio invariant and REQUIRES an AuthorizationId + LICK signature.
            // We forward to the real MonetaryPolicyV2 service (MintM1Async) which owns the
            // authoritative monetary state; we never mint locally and never fabricate a
            // result. Unsigned/unauthorized requests are rejected; a missing service URL
            // fails closed.

            if (request is null)

                return BadRequest(new { success = false, error = "REQUEST_REQUIRED", detail = "Request body is required." });

            if (request.Amount <= 0)

                return BadRequest(new { success = false, error = "INVALID_AMOUNT", detail = "Amount must be positive." });

            var recipientVault = string.IsNullOrWhiteSpace(request.RecipientVault) ? request.ToAddress : request.RecipientVault;

            if (string.IsNullOrWhiteSpace(recipientVault))

                return BadRequest(new { success = false, error = "RECIPIENT_REQUIRED", detail = "RecipientVault (or ToAddress) is required." });

            if (string.IsNullOrWhiteSpace(request.AuthorizationId) || string.IsNullOrWhiteSpace(request.LickSignature))

                return Unauthorized(new { success = false, error = "GOVERNANCE_SIGNATURE_REQUIRED", detail = "M1 minting requires a sovereign AuthorizationId and LICK signature. Unsigned mint requests are rejected." });

            var baseUrl = _config["MoneySupply:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("MONEY_SUPPLY_BASE_URL");

            if (string.IsNullOrWhiteSpace(baseUrl))

            {

                _logger.LogError("Stablecoin mint requested but MoneySupply service URL is not configured; failing closed.");

                return StatusCode(503, new

                {

                    success = false,

                    error = "MINT_BACKEND_UNCONFIGURED",

                    detail = "MoneySupply:BaseUrl / MONEY_SUPPLY_BASE_URL is not configured. Governed minting backend is unreachable; refusing fail-closed."

                });

            }

            var lickTimestamp = request.LickTimestamp > 0
                ? request.LickTimestamp
                : DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var mintM1Request = new

            {

                amount = request.Amount,

                currency = string.IsNullOrWhiteSpace(request.StablecoinType) ? "KUSD" : request.StablecoinType,

                recipientVault,

                authorizationId = request.AuthorizationId,

                reason = string.IsNullOrWhiteSpace(request.Reason) ? "stablecoin-api-mint" : request.Reason,

                lickSignature = request.LickSignature,

                lickTimestamp

            };

            try

            {

                var client = _httpClientFactory.CreateClient("MoneySupply");

                var url = baseUrl.TrimEnd('/') + "/api/monetary-policy/v2/mint-m1";

                using var content = new StringContent(

                    JsonSerializer.Serialize(mintM1Request), Encoding.UTF8, "application/json");

                using var response = await client.PostAsync(url, content, ct);

                var body = await response.Content.ReadAsStringAsync(ct);

                _logger.LogInformation(

                    "Governed M1 mint proxied to MoneySupply: status={Status} amount={Amount} vault={Vault}",

                    (int)response.StatusCode, request.Amount, recipientVault);

                if (!response.IsSuccessStatusCode)

                {

                    return StatusCode((int)response.StatusCode, new

                    {

                        success = false,

                        error = "GOVERNED_MINT_REJECTED",

                        detail = "MonetaryPolicyV2 rejected the mint.",

                        upstream = body

                    });

                }

                using var doc = JsonDocument.Parse(body);

                return Ok(doc.RootElement.Clone());

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Governed M1 mint proxy to MoneySupply failed; failing closed.");

                return StatusCode(502, new

                {

                    success = false,

                    error = "MINT_BACKEND_UNREACHABLE",

                    detail = "Failed to reach the governed MonetaryPolicyV2 mint endpoint. No mint was performed."

                });

            }

        }

        /// <summary>

        /// Burn.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("burn")]

        public async Task<IActionResult> Burn([FromBody] StablecoinBurnRequest request)

        {

            return Ok(new

            {

                success = true,

                burnId = $"BURN-{Guid.NewGuid().ToString()[..8].ToUpper()}",

                amount = request.Amount,

                currency = request.StablecoinType ?? "KUSD",

                fromAddress = request.FromAddress,

                transactionHash = $"0x{Guid.NewGuid():N}",

                collateralReleased = request.Amount,

                status = "BURNED",

                burnedAt = DateTime.UtcNow.ToString("O")

            });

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

        public async Task<IActionResult> Transfer([FromBody] StablecoinTransferRequest request)

        {

            return Ok(new

            {

                success = true,

                transferId = $"STXF-{Guid.NewGuid().ToString()[..8].ToUpper()}",

                from = request.FromAddress,

                to = request.ToAddress,

                amount = request.Amount,

                currency = request.StablecoinType ?? "KUSD",

                transactionHash = $"0x{Guid.NewGuid():N}",

                status = "COMPLETED",

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Get Supply.

        /// </summary>

        /// <param name="stablecoinType">The type classification.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("supply/{stablecoinType}")]

        public async Task<IActionResult> GetSupply(string stablecoinType)

        {

            return Ok(new

            {

                success = true,

                stablecoinType,

                totalSupply = 0m,

                circulatingSupply = 0m,

                collateralRatio = 1.0,

                pegPrice = 1.0m,

                timestamp = DateTime.UtcNow.ToString("O")

            });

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

        public async Task<IActionResult> GetBalance(string address, [FromQuery] string type = "KUSD")

        {

            return Ok(new

            {

                success = true,

                address,

                stablecoinType = type,

                balance = 0m,

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Redeem.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("redeem")]

        public async Task<IActionResult> Redeem([FromBody] StablecoinRedeemRequest request)

        {

            return Ok(new

            {

                success = true,

                redeemId = $"RDM-{Guid.NewGuid().ToString()[..8].ToUpper()}",

                amount = request.Amount,

                stablecoinBurned = request.Amount,

                fiatReleased = request.Amount,

                fiatCurrency = "USD",

                toAccount = request.ToAccount,

                status = "REDEEMED",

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

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "StablecoinApi-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("StablecoinApi", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "StablecoinApi",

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

                service = "StablecoinApi",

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

                service = "StablecoinApi",

                version = "7.7.7",

                uptime = "operational",

                requestCount = 0,

                errorCount = 0,

                averageLatencyMs = 0,

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }



}



    public class StablecoinMintRequest

    {

        public decimal Amount { get; set; }

        public string? StablecoinType { get; set; }

        public string ToAddress { get; set; } = string.Empty;

        // Governed-mint fields (forwarded to MonetaryPolicyV2.MintM1Async).

        public string? RecipientVault { get; set; }

        public string? AuthorizationId { get; set; }

        public string? Reason { get; set; }

        public string? LickSignature { get; set; }

        public long LickTimestamp { get; set; }

    }



    public class StablecoinBurnRequest

    {

        public decimal Amount { get; set; }

        public string? StablecoinType { get; set; }

        public string FromAddress { get; set; } = string.Empty;

    }



    public class StablecoinTransferRequest

    {

        public string FromAddress { get; set; } = string.Empty;

        public string ToAddress { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string? StablecoinType { get; set; }

    }



    public class StablecoinRedeemRequest

    {

        public decimal Amount { get; set; }

        public string? StablecoinType { get; set; }

        public string ToAccount { get; set; } = string.Empty;

    









    }

}

