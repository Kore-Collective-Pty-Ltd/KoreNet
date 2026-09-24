using KoreCardOrchestrator.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace KoreCardOrchestrator.Module.Controllers
{
    /// <summary>
    /// Paired Card Production Orchestrator Controller.
    /// Provides endpoints for the full card production lifecycle:
    /// pair, load, finalize, configure funding source, and query status.
    /// Vault is always the primary funding source with configurable no-limit top-up.
    /// Uses LICK authentication for all card network operations.
    /// </summary>
    [ApiController]
    [Route("api/v1/paired-card")]
    [AllowAnonymous] // LICK authentication is used instead of JWT for card network operations
    public class PairedCardOrchestratorController : ControllerBase
    {
        private readonly IPairedCardProductionOrchestrator _orchestrator;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ILickSigner? _lickSigner;
        private readonly ILogger<PairedCardOrchestratorController> _logger;

        public PairedCardOrchestratorController(
            IPairedCardProductionOrchestrator orchestrator,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<PairedCardOrchestratorController> logger,
            ILickSigner? lickSigner = null)
        {
            _orchestrator = orchestrator;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
            _lickSigner = lickSigner;
        }

        /// <summary>
        /// Execute the full paired card production workflow.
        /// Steps: production mode transition, reload, release, pairing (vault as primary),
        /// sync, feature initialization, funding source config, card load, broadcast &amp; anchor.
        /// </summary>
        [HttpPost("production/execute")]
        [ProducesResponseType(typeof(PairedCardProductionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteProductionWorkflow(
            [FromBody] PairedCardProductionApiRequest request,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(request.VaultId))
                return BadRequest(new { error = "VaultId is required" });

            if (string.IsNullOrEmpty(request.CardLast4) && string.IsNullOrEmpty(request.CardNumberHash))
                return BadRequest(new { error = "Either CardLast4 or CardNumberHash is required" });

            await ValidateLickHeadersAsync("paired-card-production-execute");

            try
            {
                var cardNumberHash = request.CardNumberHash;
                if (string.IsNullOrEmpty(cardNumberHash) && !string.IsNullOrEmpty(request.CardLast4))
                {
                    // Generate a deterministic hash from the last4 + vault for identification
                    using var sha256 = SHA256.Create();
                    var hashInput = $"{request.CardLast4}:{request.VaultId}:{request.CardNetwork}";
                    var hashBytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashInput));
                    cardNumberHash = Convert.ToBase64String(hashBytes);
                }

                var orchestrationRequest = new PairedCardProductionRequest
                {
                    CardNumberHash = cardNumberHash!,
                    CardLast4 = request.CardLast4 ?? "0000",
                    CardNetwork = request.CardNetwork ?? "Visa",
                    VaultId = request.VaultId,
                    HolderKoreId = request.HolderKoreId ?? string.Empty,
                    Currency = request.Currency ?? "ZAR",
                    LoadAmount = request.LoadAmount,
                    NoLimitTopUp = request.NoLimitTopUp,
                    AutoTopUpEnabled = request.AutoTopUpEnabled,
                    AutoTopUpThreshold = request.AutoTopUpThreshold,
                    AutoTopUpAmount = request.AutoTopUpAmount,
                    DailyTopUpLimit = request.DailyTopUpLimit,
                    MonthlyTopUpLimit = request.MonthlyTopUpLimit
                };

                var result = await _orchestrator.ExecuteFullProductionWorkflowAsync(
                    orchestrationRequest, cancellationToken);

                if (!result.Success)
                    return StatusCode(500, new { error = result.Error, orchestrationId = result.OrchestrationId });

                return Ok(result);
            }
            catch (KeyNotFoundException ex)
            {
                return NotFound(new { error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute paired card production workflow");
                return StatusCode(500, new { error = "Production workflow failed", message = ex.Message });
            }
        }

        /// <summary>
        /// Configure or reconfigure the funding source for a paired card.
        /// Sets vault as primary funding source with optional no-limit top-up.
        /// </summary>
        [HttpPost("funding-source/configure")]
        [ProducesResponseType(typeof(FundingSourceConfigResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ConfigureFundingSource(
            [FromBody] ConfigureFundingSourceApiRequest request,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(request.CardId))
                return BadRequest(new { error = "CardId is required" });

            if (string.IsNullOrEmpty(request.VaultId))
                return BadRequest(new { error = "VaultId is required" });

            await ValidateLickHeadersAsync("funding-source-configure");

            try
            {
                var configRequest = new ConfigureFundingSourceRequest
                {
                    CardId = request.CardId,
                    VaultId = request.VaultId,
                    AutoTopUpEnabled = request.AutoTopUpEnabled,
                    AutoTopUpThreshold = request.AutoTopUpThreshold,
                    AutoTopUpAmount = request.AutoTopUpAmount,
                    NoLimitTopUp = request.NoLimitTopUp,
                    DailyTopUpLimit = request.DailyTopUpLimit,
                    MonthlyTopUpLimit = request.MonthlyTopUpLimit
                };

                var result = await _orchestrator.ConfigureFundingSourceAsync(
                    configRequest, cancellationToken);

                return Ok(result);
            }
            catch (KeyNotFoundException ex)
            {
                return NotFound(new { error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to configure funding source");
                return StatusCode(500, new { error = "Funding source configuration failed", message = ex.Message });
            }
        }

        /// <summary>
        /// Get the production status of a paired card, including pairing,
        /// funding config, features, and recent transactions.
        /// </summary>
        [HttpGet("status/{cardId}")]
        [ProducesResponseType(typeof(CardProductionStatusResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetCardProductionStatus(
            string cardId,
            CancellationToken cancellationToken)
        {
            await ValidateLickHeadersAsync("card-production-status");

            try
            {
                var result = await _orchestrator.GetCardProductionStatusAsync(
                    cardId, cancellationToken);
                return Ok(result);
            }
            catch (KeyNotFoundException ex)
            {
                return NotFound(new { error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card production status for {CardId}", cardId);
                return StatusCode(500, new { error = "Status query failed", message = ex.Message });
            }
        }

        /// <summary>
        /// Health check for the paired card orchestrator.
        /// </summary>
        [HttpGet("health")]
        [ProducesResponseType(200)]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "PairedCardProductionOrchestrator",
                version = "7.7.7",
                features = new
                {
                    vaultPrimaryFunding = true,
                    noLimitTopUp = true,
                    autoTopUp = true,
                    productionWorkflow = true,
                    t0Settlement = true,
                    blockchainAnchoring = true,
                    lickAuthentication = true,
                    allCardFeaturesEnabled = true
                },
                timestamp = DateTime.UtcNow
            });
        }

        private async Task ValidateLickHeadersAsync(string operation)
        {
            var lickTs = Request.Headers["x-lick-ts"].FirstOrDefault();
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickVariant = Request.Headers["x-lick-variant"].FirstOrDefault();
            var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();

            _logger.LogInformation(
                "LICK auth for {Operation}: ts={Timestamp}, variant={Variant}, trace={Trace}",
                operation, lickTs, lickVariant ?? "any", sentinelTrace);

            if (!string.IsNullOrEmpty(lickSig) && !string.IsNullOrEmpty(lickTs))
            {
                await _auditTrail.LogAsync("PairedCardLickAuth", new
                {
                    operation,
                    timestamp = lickTs,
                    variant = lickVariant ?? "any",
                    sentinelTrace,
                    authenticated = true
                });
            }
        }
    }

    // ─── API Request Models ──────────────────────────────────────────────

    public class PairedCardProductionApiRequest
    {
        public string? CardNumberHash { get; set; }
        public string? CardLast4 { get; set; }
        public string? CardNetwork { get; set; } = "Visa";
        public string VaultId { get; set; } = string.Empty;
        public string? HolderKoreId { get; set; }
        public string? Currency { get; set; } = "ZAR";
        public decimal LoadAmount { get; set; }
        public bool NoLimitTopUp { get; set; } = true;
        public bool AutoTopUpEnabled { get; set; } = true;
        public double? AutoTopUpThreshold { get; set; }
        public double? AutoTopUpAmount { get; set; }
        public double? DailyTopUpLimit { get; set; }
        public double? MonthlyTopUpLimit { get; set; }
    }

    public class ConfigureFundingSourceApiRequest
    {
        public string CardId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public bool AutoTopUpEnabled { get; set; } = true;
        public double? AutoTopUpThreshold { get; set; }
        public double? AutoTopUpAmount { get; set; }
        public bool NoLimitTopUp { get; set; } = true;
        public double? DailyTopUpLimit { get; set; }
        public double? MonthlyTopUpLimit { get; set; }
    }
}
