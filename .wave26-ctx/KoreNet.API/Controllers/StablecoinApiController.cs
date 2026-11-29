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
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/stablecoin")]
    [Authorize]
    public partial class StablecoinApiController : ControllerBase
    {
        private readonly ILogger<StablecoinApiController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly Stablecoin.Module.Services.IStablecoinService _stablecoinService;

        // W25: wired to the real Stablecoin.Module service (registered in
        // Program.cs as Stablecoin.Module.Services.IStablecoinService ->
        // StablecoinModuleService). Every operation dispatches to the
        // module's chain API client (STABLECOIN_API_ENDPOINT); when that
        // external endpoint/credential is absent the module fails closed
        // and the controller reports the honest failure — never a
        // fabricated MINTED/BURNED/COMPLETED state.
        public StablecoinApiController(ILogger<StablecoinApiController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            Stablecoin.Module.Services.IStablecoinService stablecoinService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
        _stablecoinService = stablecoinService;

            _logger = logger;
        }

        private IActionResult StablecoinUnavailable(string operation, Exception ex)
        {
            _logger.LogWarning(ex, "Stablecoin {Operation} unavailable", operation);
            return StatusCode(503, new
            {
                success = false,
                status = "UNAVAILABLE",
                error = $"Stablecoin {operation} could not be dispatched: {ex.Message}",
                missingDependency = "STABLECOIN_API_ENDPOINT (external stablecoin chain API) or Stablecoin.Module backing store",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> Mint([FromBody] StablecoinMintRequest request)
        {
            var symbol = string.IsNullOrWhiteSpace(request.StablecoinType) ? "KUSD" : request.StablecoinType!;
            try
            {
                var result = await _stablecoinService.MintAsync(new Stablecoin.Module.Services.MintRequest(
                    Symbol: symbol,
                    Amount: request.Amount,
                    ToAddress: request.ToAddress,
                    Chain: string.IsNullOrWhiteSpace(request.Chain) ? "KoreChain" : request.Chain!,
                    AuthorizationCode: request.AuthorizationCode ?? string.Empty,
                    Reference: request.Reference));
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "REJECTED",
                        error = result.ErrorMessage ?? "Stablecoin mint rejected by backing service",
                        processor = "Stablecoin.Module",
                        transaction_type = "mint",
                        amount = request.Amount,
                        currency = symbol,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    status = "MINTED",
                    mint_id = result.TxId,
                    txId = result.TxId,
                    amount = result.Amount,
                    stablecoinType = symbol,
                    toAddress = request.ToAddress,
                    processor = "Stablecoin.Module",
                    evidenceClass = "PROVIDER_ACK",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("mint", ex);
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
            var symbol = string.IsNullOrWhiteSpace(request.StablecoinType) ? "KUSD" : request.StablecoinType!;
            try
            {
                var result = await _stablecoinService.BurnAsync(new Stablecoin.Module.Services.BurnRequest(
                    Symbol: symbol,
                    Amount: request.Amount,
                    FromWalletId: request.FromAddress,
                    Chain: string.IsNullOrWhiteSpace(request.Chain) ? "KoreChain" : request.Chain!,
                    AuthorizationCode: request.AuthorizationCode ?? string.Empty,
                    Reference: request.Reference));
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "REJECTED",
                        error = result.ErrorMessage ?? "Stablecoin burn rejected by backing service",
                        processor = "Stablecoin.Module",
                        transaction_type = "burn",
                        amount = request.Amount,
                        currency = symbol,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    status = "BURNED",
                    burn_id = result.TxId,
                    txId = result.TxId,
                    amount = result.Amount,
                    stablecoinType = symbol,
                    fromAddress = request.FromAddress,
                    processor = "Stablecoin.Module",
                    evidenceClass = "PROVIDER_ACK",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("burn", ex);
            }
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
            var symbol = string.IsNullOrWhiteSpace(request.StablecoinType) ? "KUSD" : request.StablecoinType!;
            try
            {
                var result = await _stablecoinService.TransferAsync(new Stablecoin.Module.Services.TransferRequest(
                    FromWalletId: request.FromAddress,
                    ToAddress: request.ToAddress,
                    Symbol: symbol,
                    Amount: request.Amount,
                    Chain: string.IsNullOrWhiteSpace(request.Chain) ? "KoreChain" : request.Chain!,
                    Memo: request.Memo));
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "REJECTED",
                        error = result.ErrorMessage ?? "Stablecoin transfer rejected by backing service",
                        processor = "Stablecoin.Module",
                        transaction_type = "transfer",
                        amount = request.Amount,
                        currency = symbol,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    status = result.Status,
                    transfer_id = result.TxId,
                    txId = result.TxId,
                    txHash = result.TxHash,
                    fee = result.Fee,
                    amount = request.Amount,
                    stablecoinType = symbol,
                    fromAddress = request.FromAddress,
                    toAddress = request.ToAddress,
                    processor = "Stablecoin.Module",
                    evidenceClass = "PROVIDER_ACK",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("transfer", ex);
            }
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
            try
            {
                var info = await _stablecoinService.GetStablecoinInfoAsync(stablecoinType);
                var reserve = await _stablecoinService.GetReserveInfoAsync(stablecoinType);
                return Ok(new
                {
                    success = true,
                    status = "OK",
                    stablecoinType = info.Symbol,
                    name = info.Name,
                    issuer = info.Issuer,
                    totalSupply = info.TotalSupply,
                    marketCap = info.MarketCap,
                    reserveRatio = reserve.ReserveRatio,
                    totalReserves = reserve.TotalReserves,
                    source = "Stablecoin.Module",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("supply lookup", ex);
            }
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
            try
            {
                var balance = await _stablecoinService.GetBalanceAsync(address, type);
                return Ok(new
                {
                    success = true,
                    status = "OK",
                    address,
                    symbol = balance.Symbol,
                    available = balance.Available,
                    locked = balance.Locked,
                    staked = balance.Staked,
                    total = balance.Total,
                    chain = balance.Chain,
                    source = "Stablecoin.Module",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("balance lookup", ex);
            }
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
            // Redemption's on-chain leg is a stablecoin burn against the
            // configured chain API; the fiat payout leg is an external bank
            // rail with no in-repo backing and is reported NOT_EVIDENCED
            // rather than claimed.
            var symbol = string.IsNullOrWhiteSpace(request.StablecoinType) ? "KUSD" : request.StablecoinType!;
            try
            {
                var burn = await _stablecoinService.BurnAsync(new Stablecoin.Module.Services.BurnRequest(
                    Symbol: symbol,
                    Amount: request.Amount,
                    FromWalletId: request.FromAddress ?? string.Empty,
                    Chain: string.IsNullOrWhiteSpace(request.Chain) ? "KoreChain" : request.Chain!,
                    AuthorizationCode: request.AuthorizationCode ?? string.Empty,
                    Reference: $"redeem:{request.ToAccount}"));
                if (!burn.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "REJECTED",
                        error = burn.ErrorMessage ?? "Stablecoin redeem (burn leg) rejected by backing service",
                        processor = "Stablecoin.Module",
                        transaction_type = "redeem",
                        amount = request.Amount,
                        currency = symbol,
                        fiatSettlement = "NOT_EVIDENCED",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    status = "BURNED",
                    redeem_id = burn.TxId,
                    txId = burn.TxId,
                    amount = burn.Amount,
                    stablecoinType = symbol,
                    toAccount = request.ToAccount,
                    processor = "Stablecoin.Module",
                    fiatSettlement = "NOT_EVIDENCED — external fiat payout rail not wired on this surface",
                    evidenceClass = "PROVIDER_ACK",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StablecoinUnavailable("redeem", ex);
            }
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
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
        public string? Chain { get; set; }
        public string? AuthorizationCode { get; set; }
        public string? Reference { get; set; }
    }

    public class StablecoinBurnRequest
    {
        public decimal Amount { get; set; }
        public string? StablecoinType { get; set; }
        public string FromAddress { get; set; } = string.Empty;
        public string? Chain { get; set; }
        public string? AuthorizationCode { get; set; }
        public string? Reference { get; set; }
    }

    public class StablecoinTransferRequest
    {
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? StablecoinType { get; set; }
        public string? Chain { get; set; }
        public string? Memo { get; set; }
    }

    public class StablecoinRedeemRequest
    {
        public decimal Amount { get; set; }
        public string? StablecoinType { get; set; }
        public string ToAccount { get; set; } = string.Empty;
        public string? FromAddress { get; set; }
        public string? Chain { get; set; }
        public string? AuthorizationCode { get; set; }
    




    }
}
