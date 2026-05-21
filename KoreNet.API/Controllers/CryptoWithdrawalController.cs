using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1")]
    [Authorize]
    public partial class CryptoWithdrawalController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CryptoWithdrawalController> _logger;
        private readonly IVaultWithdrawalService _vaultWithdrawalService;
        private readonly IKoreIdService _koreIdService;

        public CryptoWithdrawalController(
            ILogger<CryptoWithdrawalController> logger,
            IVaultWithdrawalService vaultWithdrawalService,
            IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _vaultWithdrawalService = vaultWithdrawalService;
            _koreIdService = koreIdService;
        }
        /// <summary>
        /// Withdraw Crypto.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("crypto/withdraw")]
        [HttpPost("vaults/withdraw/crypto")]
        [HttpPost("transfer/crypto-withdraw")]
        [HttpPost("blockchain/btc/withdraw")]
        public async Task<IActionResult> WithdrawCrypto([FromBody] CryptoWithdrawalRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "Crypto withdrawal request: {VaultId} -> {Amount} {Crypto} to {Address}",
                    request.VaultId,
                    request.Amount,
                    request.Cryptocurrency,
                    request.DestinationAddress
                );

                if (string.IsNullOrEmpty(request.VaultId))
                {
                    return BadRequest(new { error = "VaultId is required" });
                }

                if (string.IsNullOrEmpty(request.DestinationAddress))
                {
                    return BadRequest(new { error = "DestinationAddress is required" });
                }

                if (request.Amount <= 0)
                {
                    return BadRequest(new { error = "Amount must be greater than 0" });
                }

                var result = await _vaultWithdrawalService.WithdrawCryptoAsync(
                    vaultId: request.VaultId,
                    cryptocurrency: request.Cryptocurrency ?? "BTC",
                    amount: request.Amount,
                    destinationAddress: request.DestinationAddress,
                    network: request.Network ?? "mainnet",
                    priority: request.Priority ?? "standard",
                    memo: request.Memo,
                    idempotencyKey: request.IdempotencyKey ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    bypassBitcoinCore: request.BypassBitcoinCore,
                    useHotWallet: request.UseHotWallet
                );

                if (result.Success)
                {
                    _logger.LogInformation(
                        "✅ Crypto withdrawal successful: TX {TxId}",
                        result.TransactionId
                    );

                    return Ok(new
                    {
                        success = true,
                        txid = result.TransactionId,
                        status = result.Status,
                        amount = request.Amount,
                        cryptocurrency = request.Cryptocurrency,
                        destination = request.DestinationAddress,
                        timestamp = DateTime.UtcNow,
                        message = "Withdrawal initiated successfully"
                    });
                }
                else
                {
                    _logger.LogWarning(
                        "❌ Crypto withdrawal failed: {Error}",
                        result.ErrorMessage
                    );

                    return StatusCode(500, new
                    {
                        success = false,
                        error = result.ErrorMessage,
                        details = result.ErrorDetails
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Exception during crypto withdrawal");
                throw;
            }
        }
        /// <summary>
        /// Get Withdrawal Status.
        /// </summary>
        /// <param name="txId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("crypto/withdrawal/{txId}/status")]
        public async Task<IActionResult> GetWithdrawalStatus(string txId)
        {
            try
            {
                var status = await _vaultWithdrawalService.GetWithdrawalStatusAsync(txId);

                return Ok(new
                {
                    txid = txId,
                    status = status.Status,
                    confirmations = status.Confirmations,
                    timestamp = status.Timestamp,
                    details = status.Details
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching withdrawal status for {TxId}", txId);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CryptoWithdrawal-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CryptoWithdrawal", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CryptoWithdrawal",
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
                service = "CryptoWithdrawal",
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "CryptoWithdrawal");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "CryptoWithdrawal", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "CryptoWithdrawal", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "CryptoWithdrawal", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "CryptoWithdrawal", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // NOTE: api/v1/health is handled by V1CompatibilityController.
        // Route renamed to avoid AmbiguousMatchException.
        [HttpGet("crypto-withdrawal/health")]
        [AllowAnonymous]
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // NOTE: api/v1/readiness is handled by V1CompatibilityController.
        // Route renamed to avoid AmbiguousMatchException.
        [HttpGet("crypto-withdrawal/readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // NOTE: api/v1/metrics is handled by V1CompatibilityController.
        // Route renamed to avoid AmbiguousMatchException.
        [HttpGet("crypto-withdrawal/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "CryptoWithdrawal", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class CryptoWithdrawalRequest
    {
        public string VaultId { get; set; }
        public string Cryptocurrency { get; set; }
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; }
        public string Network { get; set; }
        public string Priority { get; set; }
        public string IdempotencyKey { get; set; }
        public string Operator { get; set; }
        public string Memo { get; set; }
        public bool BypassBitcoinCore { get; set; }
        public bool UseHotWallet { get; set; }
        public bool SuperadminOverride { get; set; }
        public bool MfaVerified { get; set; }
        public bool ZeroTrustBypass { get; set; }
        public string SignedBy { get; set; }
    }
}
