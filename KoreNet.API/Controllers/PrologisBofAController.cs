using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/prologis-bofa")]
    public class PrologisBofAController : ControllerBase
        {
            private readonly ILogger<PrologisBofAController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IPrologisBankOfAmericaService _prologisService;
        private readonly IAuditTrail _auditTrail;

        public PrologisBofAController(
            IPrologisBankOfAmericaService prologisService,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _prologisService = prologisService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Create Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-vault")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateVault([FromBody] BofAVaultCreationRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAVaultCreationInitiated", new
                {
                    accountType = request.AccountType,
                    initialBalance = request.InitialBalance,
                    currency = request.Currency,
                    weeklyLimit = request.WeeklyLimit,
                    creditLineAmount = request.CreditLineAmount
                });

                var result = await _prologisService.CreateVaultAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAVaultCreationCompleted", new
                    {
                        vaultId = result.VaultId,
                        operationKoreId = result.OperationKoreId,
                        accountNumber = result.AccountNumber
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Pull Liquidity.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pull-liquidity")]
        public async Task<IActionResult> PullLiquidity([FromBody] BofALiquidityPullRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofALiquidityPullInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    targetVaultId = request.TargetVaultId
                });

                var result = await _prologisService.PullLiquidityAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofALiquidityPullCompleted", new
                    {
                        transferId = result.TransferId,
                        amount = result.Amount,
                        uetr = result.Uetr
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Generate Pacs008.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-pacs008")]
        public async Task<IActionResult> GeneratePacs008([FromBody] BofAPacs008Request request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAPacs008GenerationInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryName = request.BeneficiaryName
                });

                var result = await _prologisService.GeneratePacs008MessageAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAPacs008GenerationCompleted", new
                    {
                        messageId = result.MessageId,
                        uetr = result.Uetr
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Broadcast Wallet.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast-wallet")]
        public async Task<IActionResult> BroadcastWallet([FromBody] BofABroadcastRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAWalletBroadcastInitiated", new
                {
                    vaultId = request.VaultId,
                    walletAddress = request.WalletAddress,
                    amount = request.Amount
                });

                var result = await _prologisService.BroadcastWalletSubmissionAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAWalletBroadcastCompleted", new
                    {
                        broadcastId = result.BroadcastId,
                        vaultId = result.VaultId
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Submit Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("submit-payment")]
        public async Task<IActionResult> SubmitPayment([FromBody] BofAPaymentRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAPaymentSubmissionInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceVaultId = request.SourceVaultId
                });

                var result = await _prologisService.SubmitPaymentAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAPaymentSubmissionCompleted", new
                    {
                        paymentId = result.PaymentId,
                        uetr = result.Uetr,
                        messageId = result.MessageId
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                throw;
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
    public IActionResult Metrics() => Ok(new { service = "PrologisBofA", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PrologisBofA-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PrologisBofA", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PrologisBofA",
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
                service = "PrologisBofA",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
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
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
}
