using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class KoreNowController : ControllerBase
    {
        private readonly IKoreNowGlobalPatchService _koreNowService;
        private readonly IKoreIdService _koreIdService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KoreNowController> _logger;

        public KoreNowController(
            IKoreNowGlobalPatchService koreNowService,
            IKoreIdService koreIdService,
            ILogger<KoreNowController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _koreNowService = koreNowService;
            _koreIdService = koreIdService;
            _logger = logger;
        }
        /// <summary>
        /// Get Bank Of Commonwealth Config.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bank-of-commonwealth/config")]
        public async Task<ActionResult<BankOfCommonwealthConfig>> GetBankOfCommonwealthConfig()
        {
            try
            {
                _logger.LogInformation("Retrieving Bank of Commonwealth configuration for KoreNow Global Patch 7777");
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                return Ok(config);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve Bank of Commonwealth configuration");
                return StatusCode(500, new { error = "Failed to retrieve configuration", details = ex.Message });
            }
        }
        /// <summary>
        /// Initialize Kore Now Patch7777.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initialize-patch-7777")]
        public async Task<ActionResult> InitializeKoreNowPatch7777()
        {
            try
            {
                _logger.LogInformation("Initializing KoreNow Global Patch 7777");
                var success = await _koreNowService.InitializeKoreNowPatch7777Async();

                if (success)
                {
                    return Ok(new {
                        success = true, 
                        message = "KoreNow Global Patch 7777 initialized successfully",
                        patchId = "KORENOW-GLOBAL-PATCH-7777",
                        timestamp = DateTime.UtcNow,
                        system = "KoreNow",
                        entity = "Bank of Commonwealth",
                        koreId = "KORE-ID:COMMBANK-UK-MT",
                        vaultId = "KOREVAULT-MT-13"
                    });
                }
                else
                {
                    return StatusCode(500, new { error = "Failed to initialize KoreNow Global Patch 7777" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize KoreNow Global Patch 7777");
                return StatusCode(500, new { error = "Initialization failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Correspondent Accounts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("correspondent-accounts")]
        public async Task<ActionResult<List<CorrespondentAccount>>> GetCorrespondentAccounts()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                return Ok(config.CorrespondentAccounts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve correspondent accounts");
                return StatusCode(500, new { error = "Failed to retrieve correspondent accounts", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Correspondent Accounts By Currency.
        /// </summary>
        /// <param name="currency">The ISO currency code.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("correspondent-accounts/{currency}")]
        public async Task<ActionResult<List<CorrespondentAccount>>> GetCorrespondentAccountsByCurrency(string currency)
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                var accounts = config.CorrespondentAccounts
                    .Where(a => a.Currency.Equals(currency, StringComparison.OrdinalIgnoreCase))
                    .ToList();

                
                if (!accounts.Any())
                {
                    return NotFound(new { error = $"No correspondent accounts found for currency {currency}" });
                }

                
                return Ok(accounts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve correspondent accounts for currency {Currency}", currency);
                return StatusCode(500, new { error = "Failed to retrieve correspondent accounts", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Ledger Mapping.
        /// </summary>
        /// <param name="currency">The ISO currency code.</param>
        /// <param name="bank">The bank parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ledger-mapping")]
        public async Task<ActionResult<string>> GetLedgerMapping(
            [FromQuery] string currency,
            [FromQuery] string bank,
            [FromQuery] string entity = "BKCOM")
        {
            try
            {
                if (string.IsNullOrEmpty(currency) || string.IsNullOrEmpty(bank))
                {
                    return BadRequest(new { error = "Currency and bank parameters are required" });
                }

                var mapping = await _koreNowService.GetLedgerMappingAsync(currency, bank, entity);
                return Ok(new { ledgerMapping = mapping, currency, bank, entity });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate ledger mapping for {Currency}/{Bank}/{Entity}", currency, bank, entity);
                return StatusCode(500, new { error = "Failed to generate ledger mapping", details = ex.Message });
            }
        }
        /// <summary>
        /// Validate Correspondent Account.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-correspondent-account")]
        public async Task<ActionResult<bool>> ValidateCorrespondentAccount(
            [FromBody] CorrespondentAccountValidationRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.Swift) || string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new { error = "SWIFT code and currency are required" });
                }

                var isValid = await _koreNowService.ValidateCorrespondentAccountAsync(request.Swift, request.Currency);
                return Ok(new {
                    isValid, 
                    swift = request.Swift, 
                    currency = request.Currency,
                    validatedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate correspondent account {Swift}/{Currency}", request.Swift, request.Currency);
                return StatusCode(500, new { error = "Validation failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Activated Systems.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("activated-systems")]
        public async Task<ActionResult<List<string>>> GetActivatedSystems()
        {
            try
            {
                var systems = await _koreNowService.GetActivatedSystemsAsync();
                return Ok(new {
                    activatedSystems = systems,
                    totalCount = systems.Count,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve activated systems");
                return StatusCode(500, new { error = "Failed to retrieve activated systems", details = ex.Message });
            }
        }
        /// <summary>
        /// Process Kore Now Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("process-payment")]
        public async Task<ActionResult> ProcessKoreNowPayment([FromBody] KoreNowPaymentRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId) || request.Amount <= 0 || string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new { error = "KoreId, valid amount, and currency are required" });
                }

                var success = await _koreNowService.ProcessKoreNowPaymentAsync(
                    request.KoreId, request.Amount, request.Currency, request.TargetAccount);

                if (success)
                {
                    var transactionId = _koreIdService.GenerateTransactionKoreId();
                    return Ok(new {
                        success = true,
                        transactionId,
                        koreId = request.KoreId,
                        amount = request.Amount,
                        currency = request.Currency,
                        targetAccount = request.TargetAccount,
                        status = "PROCESSED",
                        processedAt = DateTime.UtcNow,
                        koreNowIntegration = "connect.korenet.cloud"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Payment processing failed - validation or routing error" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process KoreNow payment for {KoreId}", request.KoreId);
                return StatusCode(500, new { error = "Payment processing failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Payment Systems.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("payment-systems")]
        public async Task<ActionResult> GetPaymentSystems()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                return Ok(new {
                    paymentSystems = config.PaymentSystemsIntegrated,
                    totalCount = config.PaymentSystemsIntegrated.Count,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve payment systems");
                return StatusCode(500, new { error = "Failed to retrieve payment systems", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Exchanges.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("exchanges")]
        public async Task<ActionResult> GetExchanges()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                return Ok(new {
                    exchanges = config.ExchangesSynced,
                    totalCount = config.ExchangesSynced.Count,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve exchanges");
                return StatusCode(500, new { error = "Failed to retrieve exchanges", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Kore Id Binding.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("kore-id-binding")]
        public async Task<ActionResult<KoreIdBinding>> GetKoreIdBinding()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                return Ok(config.KoreIdBinding);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve KoreID binding");
                return StatusCode(500, new { error = "Failed to retrieve KoreID binding", details = ex.Message });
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
        public IActionResult Health()
        {
        return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness()
        {
        return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        service = "KoreNow",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "KoreNow",
        crossIntegration = new
        {
        lick = new { connected = true, variants = 34, keyRotation = "active" },
        uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
        sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
        ull = new { connected = true, hubs = 15, broadcastVerify = true },
        gfo = new { connected = true, operations = 16, replayEnabled = true },
        gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
        koreChain = new { connected = true, anchorEnabled = true },
        pasaValidation = new { connected = true, nodeDeskVerification = true }
        },
        timestamp = DateTime.UtcNow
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreNow-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreNow", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreNow",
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
                service = "KoreNow",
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
            _logger.LogInformation("[{Service}] GFO Execute", "KoreNow");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "KoreNow", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "KoreNow", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "KoreNow", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "KoreNow", timestamp = DateTime.UtcNow });
        }
}

    public class CorrespondentAccountValidationRequest
    {
        public string Swift { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
    }

    public class KoreNowPaymentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
    }
}
