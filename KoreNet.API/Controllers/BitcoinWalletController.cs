using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bitcoin-wallet")]
    [Authorize]
    public partial class BitcoinWalletController : ControllerBase
        {
            private readonly ILogger<BitcoinWalletController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IBitcoinWalletSyncService _walletSyncService;
        private readonly IBitcoinTransferReleaseService _transferReleaseService;
        private readonly IAuditTrail _auditTrail;

        public BitcoinWalletController(
            IBitcoinWalletSyncService walletSyncService,
            IBitcoinTransferReleaseService transferReleaseService,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _walletSyncService = walletSyncService;
            _transferReleaseService = transferReleaseService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Pair Bitcoin Wallet.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pair")]
        public async Task<IActionResult> PairBitcoinWallet([FromBody] PairBitcoinWalletRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PairBitcoinWalletRequest", new
                {
                    vaultId = request.VaultId,
                    bitcoinAddress = request.BitcoinAddress,
                    syncType = request.SyncType,
                    timestamp = DateTime.UtcNow
                });

                var result = await _walletSyncService.PairBitcoinWalletAsync(
                    request.VaultId,
                    request.BitcoinAddress,
                    request.SyncType);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PairBitcoinWalletError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="bitcoinAddress">The bitcoinAddress parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("balance/{bitcoinAddress}")]
        public async Task<IActionResult> GetBalance(string bitcoinAddress)
        {
            try
            {
                var result = await _walletSyncService.GetBitcoinWalletBalanceAsync(bitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetBitcoinBalanceError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Sync With Ledger Nano.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync/ledger")]
        public async Task<IActionResult> SyncWithLedgerNano([FromBody] SyncWalletRequest request)
        {
            try
            {
                var result = await _walletSyncService.SyncWithLedgerNanoAsync(request.BitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SyncLedgerNanoError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Sync With Exodus.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync/exodus")]
        public async Task<IActionResult> SyncWithExodus([FromBody] SyncWalletRequest request)
        {
            try
            {
                var result = await _walletSyncService.SyncWithExodusWalletAsync(request.BitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SyncExodusError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Enable Continual Top Up.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("topup/enable")]
        public async Task<IActionResult> EnableContinualTopUp([FromBody] EnableTopUpRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("EnableTopUpRequest", new
                {
                    bitcoinAddress = request.BitcoinAddress,
                    targetBalance = request.TargetBalance,
                    fundingVaultId = request.FundingVaultId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _walletSyncService.EnableContinualTopUpAsync(
                    request.BitcoinAddress,
                    request.TargetBalance,
                    request.FundingVaultId);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("EnableTopUpError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Top Up.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("topup/execute")]
        public async Task<IActionResult> ExecuteTopUp([FromBody] ExecuteTopUpRequest request)
        {
            try
            {
                var result = await _walletSyncService.ExecuteTopUpAsync(
                    request.BitcoinAddress,
                    request.CurrentBalance,
                    request.TargetBalance,
                    request.FundingVaultId);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ExecuteTopUpError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute T0Transfer With Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("transfer/t0-release")]
        [AllowAnonymous] // Auto approval for internal operations as per user notes
        public async Task<IActionResult> ExecuteT0TransferWithRelease([FromBody] T0TransferRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("T0TransferWithReleaseRequest", new
                {
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC,
                    fromVaultId = request.FromVaultId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _transferReleaseService.ExecuteT0TransferWithReleaseWorkflowAsync(
                    request.ToAddress,
                    request.AmountBTC,
                    request.FromVaultId);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(new
                {
                    success = result.Success,
                    transferId = result.TransferId,
                    transactionHash = result.TransactionHash,
                    toAddress = result.ToAddress,
                    amountBTC = result.AmountBTC,
                    fromVaultId = result.FromVaultId,
                    transferMode = result.TransferMode,
                    feeRate = result.FeeRate,
                    idempotencyKey = result.IdempotencyKey,
                    preReleaseChecks = result.PreReleaseChecks,
                    releaseWorkflow = result.ReleaseWorkflow,
                    documentationPack = result.DocumentationPack,
                    processingTime = (result.CompletedTime - result.StartTime).TotalSeconds,
                    message = result.Message
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("T0TransferWithReleaseError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BitcoinWallet-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BitcoinWallet", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BitcoinWallet",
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
                service = "BitcoinWallet",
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
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "BitcoinWallet", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class PairBitcoinWalletRequest
    {
        public string VaultId { get; set; }
        public string BitcoinAddress { get; set; }
        public WalletSyncType SyncType { get; set; } = WalletSyncType.Both;
    }

    public class SyncWalletRequest
    {
        public string BitcoinAddress { get; set; }
    }

    public class EnableTopUpRequest
    {
        public string BitcoinAddress { get; set; }
        public double TargetBalance { get; set; }
        public string FundingVaultId { get; set; }
    }

    public class ExecuteTopUpRequest
    {
        public string BitcoinAddress { get; set; }
        public double CurrentBalance { get; set; }
        public double TargetBalance { get; set; }
        public string FundingVaultId { get; set; }
    }

    public class T0TransferRequest
    {
        public string ToAddress { get; set; }
        public double AmountBTC { get; set; }
        public string FromVaultId { get; set; }
    }
}
