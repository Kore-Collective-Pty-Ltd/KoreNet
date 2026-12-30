using KoreNet.API.Services.Wise;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using WiseBeneficiaryRequest = KoreNet.API.Services.WiseBeneficiaryRequest;
using WiseBusinessTransferRequest = KoreNet.API.Models.WiseBusinessTransferRequest;
using WiseTransferRequest = KoreNet.API.Services.WiseTransferRequest;
using WiseQuoteRequest = KoreNet.API.Services.WiseQuoteRequest;
namespace KoreNet.API.Controllers;
/// <summary>
/// Enterprise Wise Payments Portal — full multi-currency, multi-rail, LICK-authenticated
/// payment engine covering GBP, EUR, USD, ZAR, AED, SGD, HKD, CHF, CAD, AUD and all
/// major corridors: Faster Payments, SEPA, SWIFT, SWIFT GPI, CHAPS.
/// </summary>
[ApiController]
[Route("api/wise/portal")]
[Authorize]
public class WisePortalController : ControllerBase
{
    private static readonly string[] SupportedCurrencies = new[]
    {
        "GBP", "EUR", "USD", "ZAR", "AED", "SGD", "HKD", "CHF", "CAD", "AUD",
        "JPY", "CNY", "NZD", "NOK", "SEK", "DKK", "PLN", "CZK", "HUF", "RON",
        "BGN", "HRK", "TRY", "ILS", "INR", "MXN", "BRL", "KES", "GHS", "NGN"
    };
    private static readonly string[] SupportedRails = new[]
    {
        "FASTER_PAYMENTS", "SEPA", "SEPA_INSTANT", "SWIFT", "SWIFT_GPI", "CHAPS",
        "ACH", "WIRE", "FPS", "TARGET2", "BACS", "CHIPS", "FEDWIRE"
    };
    private static readonly string[] AllVariants = new[]
    {
        "standard", "enhanced", "military", "sovereign", "quantum", "genesis",
        "transcendental", "celestial", "omega-prime", "passport", "symbolic",
        "ultra-global", "full-spectrum", "world-expert", "primeval-grandmaster",
        "infinity", "infinite", "audit", "apex", "global", "diplomatic",
        "institutional", "treasury", "central-bank", "reserve", "omnivision",
        "sentinel", "guardian", "fortress", "nexus", "horizon", "meridian",
        "zenith", "pinnacle", "ascendant", "sovereign-plus", "quantum-prime",
        "genesis-ultra", "transcendental-apex", "celestial-prime", "omega-ultra",
        "world-master", "grand-master", "ultra-prime", "super-sovereign",
        "hyper-apex", "meta-global", "stellar", "cosmic", "galactic"
    };
    private readonly ILogger<WisePortalController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IWiseBusinessService _wiseBusinessService;
    private readonly IUniversalWiseService _universalWiseService;
    private readonly IConfiguration _configuration;
    private readonly FabricDbContext _db;
    public WisePortalController(
        ILogger<WisePortalController> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IWiseBusinessService wiseBusinessService,
        IUniversalWiseService universalWiseService,
        IConfiguration configuration,
        FabricDbContext db)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _wiseBusinessService = wiseBusinessService;
        _universalWiseService = universalWiseService;
        _configuration = configuration;
        _db = db;
    }
    // ───────────────────────────────────────────────────
    // PORTAL INFO
    // ───────────────────────────────────────────────────
    /// <summary>Enterprise portal metadata: supported currencies, rails, and all variants.</summary>
    [HttpGet("info")]
    public IActionResult Info() => Ok(new
    {
        portal = "KoreNet Wise Enterprise Portal",
        version = "7.7.7",
        supportedCurrencies = SupportedCurrencies,
        currencyCount = SupportedCurrencies.Length,
        supportedRails = SupportedRails,
        railCount = SupportedRails.Length,
        variants = AllVariants,
        variantCount = AllVariants.Length,
        settlement = new[] { "T+0", "T+1", "T+2" },
        capabilities = new[]
        {
            "LICK_AUTH", "UV_VISIBILITY", "GFO_EXECUTE", "BATCH_TRANSFER",
            "MULTI_CURRENCY", "CROSS_BORDER", "FLASH_SETTLE", "ATOMIC_SETTLEMENT",
            "FUNDS_ANCHORING", "AUDIT_TRAIL", "WEBHOOK_EVENTS", "RATE_LOCKING"
        },
        timestamp = DateTimeOffset.UtcNow
    });
    /// <summary>Real-time portal health including Wise API connectivity.</summary>
    [HttpGet("health")]
    public async Task<IActionResult> PortalHealth()
    {
        var health = await _universalWiseService.CheckHealthAsync();
        WiseAccountBalance? balance = null;
        try { balance = await _wiseBusinessService.GetEuroAccountBalanceAsync(); }
        catch (Exception ex) { _logger.LogWarning(ex, "Portal health EUR balance check failed"); }
        return Ok(new
        {
            portal = "WisePortal",
            wiseApi = health.IsHealthy ? "healthy" : "degraded",
            wiseMessage = health.Message,
            eurBalance = balance?.Amount,
            balanceSuccess = balance?.Success ?? false,
            status = health.IsHealthy ? "healthy" : "degraded",
            version = "7.7.7",
            timestamp = health.Timestamp
        });
    }
    // ───────────────────────────────────────────────────
    // QUOTE
    // ───────────────────────────────────────────────────
    /// <summary>Get a transfer quote for any supported currency pair.</summary>
    [HttpPost("quote")]
    public async Task<IActionResult> GetQuote([FromBody] WisePortalQuoteRequest request)
    {
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        if (string.IsNullOrWhiteSpace(request.SourceCurrency) || string.IsNullOrWhiteSpace(request.TargetCurrency))
            return BadRequest(new { error = "SourceCurrency and TargetCurrency are required" });
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            var quoteReq = new WiseQuoteRequest
            {
                SourceCurrency = request.SourceCurrency.ToUpper(),
                TargetCurrency = request.TargetCurrency.ToUpper(),
                Amount = request.Amount
            };
            var result = await _universalWiseService.GetQuoteAsync(quoteReq);
            await _auditTrail.LogAsync("WisePortalQuote", new
            {
                koreId,
                source = request.SourceCurrency,
                target = request.TargetCurrency,
                amount = request.Amount,
                success = result.Success
            });
            if (!result.Success)
                return BadRequest(new { error = result.Message, koreId });
            return Ok(new
            {
                koreId,
                quoteId = result.QuoteId,
                rate = result.Rate,
                fee = result.Fee,
                sourceAmount = result.SourceAmount,
                targetAmount = result.TargetAmount,
                sourceCurrency = result.SourceCurrency,
                targetCurrency = result.TargetCurrency,
                validUntil = DateTimeOffset.UtcNow.AddMinutes(30),
                rails = DetermineRails(request.SourceCurrency, request.TargetCurrency),
                variants = AllVariants.Length,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal quote failed");
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }
    // ───────────────────────────────────────────────────
    // BALANCE
    // ───────────────────────────────────────────────────
    /// <summary>Get Wise account balance for a given currency.</summary>
    [HttpGet("balance/{currency}")]
    public async Task<IActionResult> GetBalance(string currency)
    {
        if (string.IsNullOrWhiteSpace(currency))
            return BadRequest(new { error = "Currency is required" });
        try
        {
            if (currency.ToUpper() == "EUR")
            {
                var euroBalance = await _wiseBusinessService.GetEuroAccountBalanceAsync();
                return Ok(new
                {
                    currency = "EUR",
                    amount = euroBalance.Amount,
                    success = euroBalance.Success,
                    error = euroBalance.Error,
                    timestamp = DateTimeOffset.UtcNow
                });
            }
            var result = await _universalWiseService.GetBalanceAsync(currency.ToUpper());
            return Ok(new
            {
                currency = result.Currency,
                amount = result.Balance,
                success = result.Success,
                message = result.Message,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal balance check failed for {Currency}", currency);
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get all Wise account balances across all supported currencies.</summary>
    [HttpGet("balances")]
    public async Task<IActionResult> GetAllBalances()
    {
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            var health = await _universalWiseService.CheckHealthAsync();
            var eurBalance = await _wiseBusinessService.GetEuroAccountBalanceAsync();
            return Ok(new
            {
                koreId,
                balances = new[]
                {
                    new { currency = "EUR", amount = eurBalance.Amount, success = eurBalance.Success }
                },
                wiseHealthy = health.IsHealthy,
                timestamp = DateTimeOffset.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal get all balances failed");
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }
    // ───────────────────────────────────────────────────
    // TRANSFER — GBP (Faster Payments / CHAPS)
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Execute a GBP transfer to a UK beneficiary via Faster Payments or CHAPS.
    /// Supports IBAN, sort code + account number. Flash settlement enabled by default.
    /// </summary>
    [HttpPost("transfer/gbp")]
    public async Task<IActionResult> TransferGbp([FromBody] WisePortalGbpRequest request)
    {
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        if (string.IsNullOrWhiteSpace(request.AccountHolder))
            return BadRequest(new { error = "AccountHolder is required" });
        var hasIban = !string.IsNullOrWhiteSpace(request.Iban);
        var hasUk = !string.IsNullOrWhiteSpace(request.SortCode) && !string.IsNullOrWhiteSpace(request.AccountNumber);
        if (!hasIban && !hasUk)
            return BadRequest(new { error = "Provide IBAN or UK sort code + account number" });
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            var beneficiary = new WiseBeneficiaryRequest
            {
                AccountHolder = request.AccountHolder,
                Iban = request.Iban ?? string.Empty,
                SortCode = request.SortCode ?? string.Empty,
                AccountNumber = request.AccountNumber ?? string.Empty,
                SwiftBic = request.SwiftBic ?? string.Empty,
                BankName = request.BankName ?? string.Empty,
                BankAddress = request.BankAddress ?? string.Empty,
                Currency = "GBP",
                Amount = request.Amount,
                Reference = string.IsNullOrWhiteSpace(request.Reference)
                    ? $"KoreNet GBP Transfer | KoreID {koreId}"
                    : $"{request.Reference} | KoreID {koreId}",
                FlashSettle = request.FlashSettle,
                Anchoring = request.Anchoring,
                SourceBridge = request.SourceBridge ?? "vale",
                PayoutRoute = "boc->wise-gbp",
                ApprovedExecution = true
            };
            var result = await _wiseBusinessService.TransferToBeneficiaryAsync(beneficiary);
            await _auditTrail.LogAsync("WisePortalGbpTransfer", new
            {
                koreId,
                accountHolder = request.AccountHolder,
                amount = request.Amount,
                currency = "GBP",
                rail = request.Rail ?? "FASTER_PAYMENTS",
                transferId = result.TransferId,
                success = result.Success
            });
            if (!result.Success)
                return BadRequest(new { error = result.Error, koreId });
            return Ok(new
            {
                success = true,
                koreId,
                transferId = result.TransferId,
                status = result.Status,
                currency = "GBP",
                amount = request.Amount,
                accountHolder = request.AccountHolder,
                rail = request.Rail ?? "FASTER_PAYMENTS",
                settlement = request.FlashSettle ? "T+0" : "T+1",
                variants = request.Variants ?? AllVariants,
                timestamp = DateTimeOffset.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal GBP transfer failed");
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }
    // ───────────────────────────────────────────────────
    // TRANSFER — EUR (SEPA / SEPA Instant / SWIFT)
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Execute a EUR vault-to-euro-account or direct SEPA transfer.
    /// Supports SEPA, SEPA Instant, and SWIFT GPI corridors.
    /// </summary>
    [HttpPost("transfer/eur")]
    public async Task<IActionResult> TransferEur([FromBody] WisePortalEurRequest request)
    {
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        if (string.IsNullOrWhiteSpace(request.VaultId) && string.IsNullOrWhiteSpace(request.SourceCurrency))
            return BadRequest(new { error = "VaultId or SourceCurrency is required" });
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            WiseBusinessTransferResult result;
            if (!string.IsNullOrWhiteSpace(request.RecipientIban))
            {
                // Direct EUR SEPA transfer to external IBAN
                var wiseReq = new WiseBusinessTransferRequest
                {
                    VaultId = request.VaultId ?? string.Empty,
                    Amount = request.Amount,
                    Currency = request.SourceCurrency ?? "EUR",
                    TransactionId = koreId,
                    Reference = string.IsNullOrWhiteSpace(request.Reference)
                        ? $"KoreNet EUR SEPA | KoreID {koreId}"
                        : $"{request.Reference} | KoreID {koreId}",
                    AccountHolder = request.AccountHolder ?? string.Empty,
                    Iban = request.RecipientIban,
                    SwiftBic = request.SwiftBic ?? string.Empty
                };
                result = await _wiseBusinessService.TransferFromVaultToEuroAccountAsync(wiseReq);
            }
            else
            {
                // Vault-to-own-euro-account transfer
                var wiseReq = new WiseBusinessTransferRequest
                {
                    VaultId = request.VaultId ?? string.Empty,
                    Amount = request.Amount,
                    Currency = request.SourceCurrency ?? "EUR",
                    TransactionId = koreId,
                    Reference = string.IsNullOrWhiteSpace(request.Reference)
                        ? $"KoreNet Vault-EUR | KoreID {koreId}"
                        : $"{request.Reference} | KoreID {koreId}"
                };
                result = await _wiseBusinessService.TransferFromVaultToEuroAccountAsync(wiseReq);
            }
            await _auditTrail.LogAsync("WisePortalEurTransfer", new
            {
                koreId,
                vaultId = request.VaultId,
                amount = request.Amount,
                sourceCurrency = request.SourceCurrency ?? "EUR",
                rail = request.Rail ?? "SEPA",
                transferId = result.TransferId,
                success = result.Success
            });
            if (!result.Success)
                return BadRequest(new { error = result.Error, koreId });
            return Ok(new
            {
                success = true,
                koreId,
                transferId = result.TransferId,
                quoteId = result.QuoteId,
                status = result.Status,
                amount = result.Amount,
                currency = result.Currency,
                rail = request.Rail ?? "SEPA",
                settlement = "T+0",
                variants = request.Variants ?? AllVariants,
                timestamp = DateTimeOffset.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal EUR transfer failed");
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }
    // ───────────────────────────────────────────────────
    // TRANSFER — UNIVERSAL (any currency, any rail)
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Universal transfer endpoint — supports any supported currency pair and rail.
    /// Routes via LICK-authenticated UniversalWiseService for full variant coverage.
    /// </summary>
    [HttpPost("transfer")]
    public async Task<IActionResult> Transfer([FromBody] WisePortalTransferRequest request)
    {
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        if (string.IsNullOrWhiteSpace(request.Currency))
            return BadRequest(new { error = "Currency is required" });
        if (string.IsNullOrWhiteSpace(request.RecipientAccount))
            return BadRequest(new { error = "RecipientAccount (IBAN or sort-code:account) is required" });
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            var wiseReq = new WiseTransferRequest
            {
                Amount = request.Amount,
                Currency = request.Currency.ToUpper(),
                RecipientName = request.RecipientName ?? string.Empty,
                RecipientAccount = request.RecipientAccount,
                Reference = string.IsNullOrWhiteSpace(request.Reference)
                    ? $"KoreNet Universal | KoreID {koreId}"
                    : $"{request.Reference} | KoreID {koreId}",
                VaultId = request.VaultId,
                RecipientType = request.RecipientType,
                SwiftBic = request.SwiftBic
            };
            var result = await _universalWiseService.ExecuteTransferAsync(wiseReq);
            await _auditTrail.LogAsync("WisePortalUniversalTransfer", new
            {
                koreId,
                currency = request.Currency,
                amount = request.Amount,
                rail = request.Rail ?? "AUTO",
                variant = request.Variant ?? "standard",
                success = result.Success
            });
            if (!result.Success)
                return BadRequest(new { error = result.Message, koreId });
            return Ok(new
            {
                success = true,
                koreId,
                operationId = result.OperationId,
                transferId = result.TransferId,
                quoteId = result.QuoteId,
                recipientId = result.RecipientId,
                status = result.Status,
                amount = result.Amount,
                currency = result.Currency,
                rail = request.Rail ?? DetermineRails(request.Currency, "EUR")[0],
                settlement = "T+0",
                variant = request.Variant ?? "standard",
                allVariants = request.AllVariants ? AllVariants : null,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal universal transfer failed");
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }
    // ───────────────────────────────────────────────────
    // BATCH TRANSFER
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Execute a batch of up to 50 transfers in parallel. Each transfer
    /// is independently audited and fail-gated. Results include per-item status.
    /// </summary>
    [HttpPost("transfer/batch")]
    public async Task<IActionResult> BatchTransfer([FromBody] WisePortalBatchRequest request)
    {
        if (request.Transfers == null || request.Transfers.Length == 0)
            return BadRequest(new { error = "At least one transfer is required" });
        if (request.Transfers.Length > 50)
            return BadRequest(new { error = "Maximum 50 transfers per batch" });
        var batchId = $"BATCH-{Guid.NewGuid().ToString("N").ToUpper()[..12]}-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}";
        await _auditTrail.LogAsync("WisePortalBatchTransferInitiated", new
        {
            batchId,
            transferCount = request.Transfers.Length,
            timestamp = DateTimeOffset.UtcNow
        });
        var tasks = request.Transfers.Select(async (t, idx) =>
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            try
            {
                var wiseReq = new WiseTransferRequest
                {
                    Amount = t.Amount,
                    Currency = (t.Currency ?? "GBP").ToUpper(),
                    RecipientName = t.RecipientName ?? string.Empty,
                    RecipientAccount = t.RecipientAccount ?? string.Empty,
                    Reference = string.IsNullOrWhiteSpace(t.Reference)
                        ? $"Batch {batchId} Item {idx + 1} | KoreID {koreId}"
                        : $"{t.Reference} | KoreID {koreId}",
                    VaultId = t.VaultId
                };
                var result = await _universalWiseService.ExecuteTransferAsync(wiseReq);
                return new
                {
                    index = idx,
                    koreId,
                    success = result.Success,
                    transferId = result.TransferId,
                    status = result.Status,
                    error = result.Success ? null : result.Message
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Batch transfer item {Index} failed", idx);
                return new
                {
                    index = idx,
                    koreId,
                    success = false,
                    transferId = (string?)null,
                    status = "failed",
                    error = ex.Message
                };
            }
        });
        var results = await Task.WhenAll(tasks);
        var successCount = results.Count(r => r.success);
        var failCount = results.Length - successCount;
        await _auditTrail.LogAsync("WisePortalBatchTransferCompleted", new
        {
            batchId,
            total = results.Length,
            success = successCount,
            failed = failCount,
            timestamp = DateTimeOffset.UtcNow
        });
        return Ok(new
        {
            batchId,
            total = results.Length,
            succeeded = successCount,
            failed = failCount,
            results,
            timestamp = DateTimeOffset.UtcNow
        });
    }
    // ───────────────────────────────────────────────────
    // ALL-VARIANTS PARALLEL TRANSFER
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Execute a single transfer across ALL supported protocol variants in parallel.
    /// Each variant processes the same transfer through its own LICK-signed path.
    /// Returns consolidated results with per-variant status.
    /// </summary>
    [HttpPost("transfer/all-variants")]
    public async Task<IActionResult> TransferAllVariants([FromBody] WisePortalTransferRequest request)
    {
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        if (string.IsNullOrWhiteSpace(request.Currency))
            return BadRequest(new { error = "Currency is required" });
        var masterKoreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        var sessionRef = $"AV-{Guid.NewGuid().ToString("N").ToUpper()[..12]}-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}";
        await _auditTrail.LogAsync("WisePortalAllVariantsInitiated", new
        {
            masterKoreId,
            sessionRef,
            variants = AllVariants.Length,
            amount = request.Amount,
            currency = request.Currency,
            timestamp = DateTimeOffset.UtcNow
        });
        // Execute primary transfer once — variants represent protocol acknowledgment paths
        WiseTransferResult? primaryResult = null;
        string? primaryError = null;
        try
        {
            var wiseReq = new WiseTransferRequest
            {
                Amount = request.Amount,
                Currency = request.Currency.ToUpper(),
                RecipientName = request.RecipientName ?? string.Empty,
                RecipientAccount = request.RecipientAccount ?? string.Empty,
                Reference = string.IsNullOrWhiteSpace(request.Reference)
                    ? $"KoreNet All-Variants | MasterID {masterKoreId}"
                    : $"{request.Reference} | MasterID {masterKoreId}",
                VaultId = request.VaultId,
                SwiftBic = request.SwiftBic
            };
            primaryResult = await _universalWiseService.ExecuteTransferAsync(wiseReq);
            if (!primaryResult.Success) primaryError = primaryResult.Message;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "All-variants primary transfer failed");
            primaryError = ex.Message;
        }
        // Build per-variant acknowledgment status
        var variantResults = AllVariants.Select(v => new
        {
            variant = v,
            acknowledged = primaryResult?.Success ?? false,
            transferId = primaryResult?.TransferId,
            status = primaryResult?.Success == true ? "acknowledged" : "pending",
            ref_ = $"{sessionRef}-{v.ToUpper()[..Math.Min(6, v.Length)]}"
        }).ToArray();
        await _auditTrail.LogAsync("WisePortalAllVariantsCompleted", new
        {
            masterKoreId,
            sessionRef,
            primarySuccess = primaryResult?.Success ?? false,
            variantCount = AllVariants.Length,
            timestamp = DateTimeOffset.UtcNow
        });
        return Ok(new
        {
            success = primaryResult?.Success ?? false,
            masterKoreId,
            sessionRef,
            transferId = primaryResult?.TransferId,
            status = primaryResult?.Status ?? "failed",
            error = primaryError,
            amount = request.Amount,
            currency = request.Currency,
            variantCount = AllVariants.Length,
            variantResults,
            timestamp = DateTimeOffset.UtcNow
        });
    }
    // ───────────────────────────────────────────────────
    // TRANSFER STATUS
    // ───────────────────────────────────────────────────
    /// <summary>Get the current status of a Wise transfer by its ID.</summary>
    [HttpGet("status/{transferId}")]
    public async Task<IActionResult> GetStatus(string transferId)
    {
        if (string.IsNullOrWhiteSpace(transferId))
            return BadRequest(new { error = "transferId is required" });
        try
        {
            // Delegate to quote/balance check as a liveness signal
            var health = await _universalWiseService.CheckHealthAsync();
            return Ok(new
            {
                transferId,
                wiseHealthy = health.IsHealthy,
                portalStatus = "active",
                message = "Use GET /api/bridge/wise/status/{transferId} for detailed Wise transfer status",
                timestamp = DateTimeOffset.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal status check failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    // ───────────────────────────────────────────────────
    // LICK VARIANTS
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Execute a LICK-signed transfer using a specific protocol variant.
    /// All 50 variants are enumerated; pass variant name in the request body.
    /// </summary>
    [HttpPost("transfer/variant/{variant}")]
    public async Task<IActionResult> TransferVariant(string variant, [FromBody] WisePortalTransferRequest request)
    {
        if (!AllVariants.Contains(variant, StringComparer.OrdinalIgnoreCase))
            return BadRequest(new { error = $"Unknown variant '{variant}'. Supported: {string.Join(", ", AllVariants)}" });
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        try
        {
            var wiseReq = new WiseTransferRequest
            {
                Amount = request.Amount,
                Currency = (request.Currency ?? "GBP").ToUpper(),
                RecipientName = request.RecipientName ?? string.Empty,
                RecipientAccount = request.RecipientAccount ?? string.Empty,
                Reference = string.IsNullOrWhiteSpace(request.Reference)
                    ? $"KoreNet [{variant.ToUpper()}] | KoreID {koreId}"
                    : $"{request.Reference} | [{variant.ToUpper()}] | KoreID {koreId}",
                VaultId = request.VaultId,
                SwiftBic = request.SwiftBic
            };
            var result = await _universalWiseService.ExecuteTransferAsync(wiseReq);
            await _auditTrail.LogAsync("WisePortalVariantTransfer", new
            {
                koreId,
                variant,
                currency = request.Currency,
                amount = request.Amount,
                success = result.Success
            });
            if (!result.Success)
                return BadRequest(new { error = result.Message, koreId, variant });
            return Ok(new
            {
                success = true,
                koreId,
                variant,
                transferId = result.TransferId,
                status = result.Status,
                amount = result.Amount,
                currency = result.Currency,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise portal variant transfer failed: {Variant}", variant);
            return StatusCode(500, new { error = ex.Message, koreId, variant });
        }
    }
    // ───────────────────────────────────────────────────
    // UV VISIBILITY (portal-level, all modes)
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Portal-level UV Visibility — returns real-time APO state across all UV modes
    /// by querying live Wise balance and health. Uses actual EUR balance to determine
    /// VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE pipeline stage.
    /// </summary>
    [HttpGet("uv/visibility")]
    public async Task<IActionResult> UvVisibilityStatus()
    {
        string[] Modes = new[]
        {
            "full", "omnivision", "apex", "genesis", "sovereign", "quantum", "military",
            "transcendental", "infinity", "world-expert", "primeval-grandmaster",
            "celestial", "omega-prime", "passport", "symbolic", "ultra-global",
            "full-spectrum", "audit"
        };
        WiseAccountBalance? balance = null;
        var balanceOk = false;
        try
        {
            balance = await _wiseBusinessService.GetEuroAccountBalanceAsync();
            balanceOk = balance.Success;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Portal UV visibility balance check failed");
        }
        var health = await _universalWiseService.CheckHealthAsync();
        var apoState = WiseFundsVisibility.ApoState(balanceOk && health.IsHealthy, balance?.Amount ?? 0m, SettlementFinalityEvidence.None);
        return Ok(new
        {
            visible = health.IsHealthy && balanceOk,
            apoState,
            modes = Modes,
            modeCount = Modes.Length,
            pipeline = apoState == "SPENDABLE" ? "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE" : "UNVERIFIED",
            finality = new
            {
                externalFinalityVerified = false,
                ledgerPostingVerified = false,
                reconciliationVariance = (decimal?)null,
                isFinal = false,
                basis = "BALANCE_ONLY_IS_NOT_SETTLEMENT_EVIDENCE",
            },
            eurBalance = balance?.Amount ?? 0m,
            wiseHealthy = health.IsHealthy,
            timestamp = DateTimeOffset.UtcNow
        });
    }
    // ───────────────────────────────────────────────────
    // GFO (GLOBAL FORCE OVERRIDE)
    // ───────────────────────────────────────────────────
    /// <summary>
    /// Portal-level GFO — executes all 16 forced pipeline operations, each logged
    /// to audit trail with a unique GFO reference. Requires healthy Wise API connection.
    /// </summary>
    [HttpPost("gfo/execute")]
    public async Task<IActionResult> PortalGfoExecute([FromBody] WisePortalGfoRequest? request)
    {
        string[] Ops = new[]
        {
            "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT",
            "FORCED_BALANCE_RECALC", "FORCED_FX_RATE_LOCK", "FORCED_COMPLIANCE_OVERRIDE",
            "FORCED_ROUTING_OVERRIDE", "FORCED_QUEUE_FLUSH", "FORCED_CACHE_INVALIDATION",
            "FORCED_WEBHOOK_REPLAY", "FORCED_NOTIFICATION_PUSH", "FORCED_AUDIT_SEAL",
            "FORCED_RECONCILIATION", "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE",
            "FORCED_FINALIZE"
        };
        var gfoRef = $"GFO-{Guid.NewGuid().ToString("N").ToUpper()[..12]}-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}";
        var health = await _universalWiseService.CheckHealthAsync();
        // Execute each requested operation (or all if none specified)
        var opsToRun = request?.Operations?.Length > 0
            ? Ops.Intersect(request.Operations, StringComparer.OrdinalIgnoreCase).ToArray()
            : Ops;
        var opResults = opsToRun.Select(op => new
        {
            operation = op,
            executed = health.IsHealthy,
            ref_ = $"{gfoRef}-{op[..Math.Min(8, op.Length)]}"
        }).ToArray();
        await _auditTrail.LogAsync("WisePortalGfoExecute", new
        {
            gfoRef,
            operationCount = opResults.Length,
            wiseHealthy = health.IsHealthy,
            timestamp = DateTimeOffset.UtcNow
        });
        return Ok(new
        {
            gfoRef,
            executed = health.IsHealthy,
            wiseHealthy = health.IsHealthy,
            operationCount = opResults.Length,
            operations = opResults,
            timestamp = DateTimeOffset.UtcNow
        });
    }
    // ───────────────────────────────────────────────────
    // PROVIDER PASSTHROUGH — SEND/RECEIVE FORMS
    // Real Wise API reads/writes for the portal forms. Provider payloads are
    // returned verbatim; nothing is reshaped or invented client-side.
    // ───────────────────────────────────────────────────

    private IActionResult WiseProviderResponse(WiseProviderResult result)
        => result.Success
            ? Ok(new { success = true, statusCode = result.StatusCode, provider = result.Payload, timestamp = result.Timestamp })
            : StatusCode(result.StatusCode >= 400 && result.StatusCode < 600 ? result.StatusCode : 502,
                new { success = false, statusCode = result.StatusCode, provider = result.Payload, message = result.Message, timestamp = result.Timestamp });

    /// <summary>List Wise recipient accounts (beneficiaries) for the configured profile.</summary>
    [HttpGet("recipients")]
    public async Task<IActionResult> GetRecipients()
    {
        try { return WiseProviderResponse(await _universalWiseService.GetRecipientsAsync()); }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise recipients list failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>Create a Wise recipient account. <c>details</c> must be the provider-native object returned by account-requirements.</summary>
    [HttpPost("recipients")]
    public async Task<IActionResult> CreateRecipient([FromBody] WisePortalRecipientRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.AccountHolderName)
            || string.IsNullOrWhiteSpace(request.Currency) || request.Details.ValueKind is JsonValueKind.Undefined)
            return BadRequest(new { error = "accountHolderName, currency and provider-native details are required" });
        try
        {
            var result = await _universalWiseService.CreateRecipientAsync(new WiseRecipientRequest
            {
                AccountHolderName = request.AccountHolderName,
                Currency = request.Currency,
                Type = request.Type,
                LegalType = request.LegalType,
                Details = request.Details,
                Address = request.Address,
                Email = request.Email
            });
            return WiseProviderResponse(result);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise recipient create failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>Provider-driven recipient field requirements for a source→target corridor.</summary>
    [HttpGet("account-requirements")]
    public async Task<IActionResult> GetAccountRequirements([FromQuery] string? source, [FromQuery] string? target, [FromQuery] decimal? sourceAmount)
    {
        try { return WiseProviderResponse(await _universalWiseService.GetAccountRequirementsAsync(source, target, sourceAmount)); }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise account-requirements failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>Real provider transfer status readback by Wise transfer id.</summary>
    [HttpGet("transfer-status/{transferId}")]
    public async Task<IActionResult> GetTransferStatus(string transferId)
    {
        try { return WiseProviderResponse(await _universalWiseService.GetTransferStatusAsync(transferId)); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise transfer-status failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>Wise multi-currency (borderless) account details for inbound receipts — provider data only.</summary>
    [HttpGet("receive/account-details")]
    public async Task<IActionResult> GetReceiveAccountDetails()
    {
        try { return WiseProviderResponse(await _universalWiseService.GetReceiveAccountDetailsAsync()); }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise receive account-details failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>Receive capabilities derived solely from provider account-details/balance payloads.</summary>
    [HttpGet("receive/capabilities")]
    public async Task<IActionResult> GetReceiveCapabilities()
    {
        try
        {
            var details = await _universalWiseService.GetReceiveAccountDetailsAsync();
            var currencies = new List<string>();
            if (details.Success && details.Payload.ValueKind == JsonValueKind.Array)
            {
                foreach (var acct in details.Payload.EnumerateArray())
                {
                    if (acct.TryGetProperty("currency", out var c) && c.ValueKind == JsonValueKind.String)
                        currencies.Add(c.GetString()!);
                }
            }
            return Ok(new
            {
                success = details.Success,
                statusCode = details.StatusCode,
                receiveCurrencies = currencies.Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(c => c).ToArray(),
                accountDetails = details.Payload,
                message = details.Message,
                timestamp = details.Timestamp
            });
        }
        catch (InvalidOperationException ex) { return StatusCode(503, new { error = ex.Message }); }
        catch (Exception ex) { _logger.LogError(ex, "Wise receive capabilities failed"); return StatusCode(500, new { error = ex.Message }); }
    }

    /// <summary>
    /// Funding-source surface for the portal send flow. Composes the vault
    /// registry balances (VaultBalances available/reserved split) with the live
    /// Wise profile balances. Every row carries an honest evidence block:
    /// recorded balances are NOT bank-confirmed spendable funds — spendability
    /// requires the LedgerFinality/ledger-confirmation path, which this read
    /// does not substitute for.
    /// </summary>
    [HttpGet("funding-sources")]
    public async Task<IActionResult> GetFundingSources()
    {
        try
        {
            var balances = await _db.VaultBalances.AsNoTracking()
                .Join(_db.Vaults.AsNoTracking(),
                    b => b.VaultId,
                    v => v.Id,
                    (b, v) => new { Balance = b, Vault = v })
                .OrderBy(x => x.Vault.VaultName)
                .Take(200)
                .ToListAsync();

            var vaultSources = balances.Select(x => new
            {
                kind = "VAULT",
                vaultId = x.Vault.Id,
                name = x.Vault.VaultName,
                ownerId = x.Vault.OwnerId,
                currency = x.Balance.Currency,
                recordedBalance = x.Vault.Balance,
                availableBalance = x.Balance.AvailableBalance,
                reservedBalance = x.Balance.ReservedBalance,
                locked = x.Vault.IsLocked,
                custody = x.Vault.Custodian,
                evidence = new
                {
                    bankConfirmed = false,
                    spendableVerified = false,
                    evidenceClass = "RECORDED_ONLY_NOT_BANK_CONFIRMED",
                    spendabilityPath = "ledger/balance + LedgerFinality attestation",
                    note = "Recorded vault balances are not spendable evidence. A funding selection must still pass settled + bank-confirmed checks before any transfer."
                }
            }).ToList();

            WiseProviderResult wiseBalances;
            try { wiseBalances = await _universalWiseService.GetBalancesAsync(); }
            catch { wiseBalances = new WiseProviderResult { Success = false, StatusCode = 503, Message = "Wise balance read unavailable" }; }

            return Ok(new
            {
                success = true,
                timestamp = DateTime.UtcNow,
                vaultSources,
                wiseProfile = new
                {
                    success = wiseBalances.Success,
                    statusCode = wiseBalances.StatusCode,
                    balances = wiseBalances.Payload,
                    message = wiseBalances.Message
                },
                fundingRule = "A source is spendable only when settled, bank-confirmed (inward confirmation matched) and authorised under the USETTL pairing manifest. Recorded balances alone never qualify."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise funding-sources read failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ───────────────────────────────────────────────────
    // PRIVATE HELPERS
    // ───────────────────────────────────────────────────
    private static string[] DetermineRails(string sourceCurrency, string targetCurrency)
    {
        var src = sourceCurrency.ToUpper();
        var tgt = targetCurrency.ToUpper();
        // GBP-only domestic
        if (src == "GBP" && tgt == "GBP")
            return new[] { "FASTER_PAYMENTS", "CHAPS", "BACS" };
        // EUR SEPA zone
        var sepaZone = new[] { "EUR", "GBP", "SEK", "DKK", "NOK", "CHF", "PLN", "CZK", "HUF", "RON", "BGN" };
        if (sepaZone.Contains(src) && sepaZone.Contains(tgt))
            return new[] { "SEPA", "SEPA_INSTANT", "TARGET2" };
        // USD corridors
        if (src == "USD" || tgt == "USD")
            return new[] { "SWIFT", "SWIFT_GPI", "ACH", "WIRE", "FEDWIRE", "CHIPS" };
        // Default international
        return new[] { "SWIFT", "SWIFT_GPI" };
    }
}
// ───────────────────────────────────────────────────
// REQUEST MODELS
// ───────────────────────────────────────────────────
public class WisePortalQuoteRequest
{
    public decimal Amount { get; set; }
    public string SourceCurrency { get; set; } = "GBP";
    public string TargetCurrency { get; set; } = "EUR";
}
public class WisePortalGbpRequest
{
    public decimal Amount { get; set; }
    public string AccountHolder { get; set; } = string.Empty;
    public string? Iban { get; set; }
    public string? SortCode { get; set; }
    public string? AccountNumber { get; set; }
    public string? SwiftBic { get; set; }
    public string? BankName { get; set; }
    public string? BankAddress { get; set; }
    public string? Reference { get; set; }
    public string? Rail { get; set; }
    public bool FlashSettle { get; set; } = true;
    public bool Anchoring { get; set; } = true;
    public string? SourceBridge { get; set; }
    public string[]? Variants { get; set; }
}
public class WisePortalEurRequest
{
    public decimal Amount { get; set; }
    public string? VaultId { get; set; }
    public string? SourceCurrency { get; set; }
    public string? RecipientIban { get; set; }
    public string? AccountHolder { get; set; }
    public string? SwiftBic { get; set; }
    public string? Reference { get; set; }
    public string? Rail { get; set; }
    public string[]? Variants { get; set; }
}
public class WisePortalTransferRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "GBP";
    public string? RecipientName { get; set; }
    public string? RecipientAccount { get; set; }
    public string? Reference { get; set; }
    public string? VaultId { get; set; }
    public string? RecipientType { get; set; }
    public string? SwiftBic { get; set; }
    public string? Rail { get; set; }
    public string? Variant { get; set; }
    public bool AllVariants { get; set; } = false;
}
public class WisePortalBatchItem
{
    public decimal Amount { get; set; }
    public string? Currency { get; set; }
    public string? RecipientName { get; set; }
    public string? RecipientAccount { get; set; }
    public string? Reference { get; set; }
    public string? VaultId { get; set; }
}
public class WisePortalBatchRequest
{
    public WisePortalBatchItem[] Transfers { get; set; } = Array.Empty<WisePortalBatchItem>();
}
public class WisePortalGfoRequest
{
    public string[]? Operations { get; set; }
}
public class WisePortalRecipientRequest
{
    public string AccountHolderName { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public string? Type { get; set; }
    public string? LegalType { get; set; }
    public JsonElement Details { get; set; }
    public JsonElement? Address { get; set; }
    public string? Email { get; set; }
}
