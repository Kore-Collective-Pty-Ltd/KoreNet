using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;
<<<<<<< HEAD
using Common.Fabric.Services;
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class KoreNowController : ControllerBase
    {
        private readonly IKoreNowGlobalPatchService _koreNowService;
<<<<<<< HEAD
        private readonly IKoreIdService _koreIdService;
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        private readonly ILogger<KoreNowController> _logger;

        public KoreNowController(
            IKoreNowGlobalPatchService koreNowService,
<<<<<<< HEAD
            IKoreIdService koreIdService,
            ILogger<KoreNowController> logger)
        {
            _koreNowService = koreNowService;
            _koreIdService = koreIdService;
=======
            ILogger<KoreNowController> logger)
        {
            _koreNowService = koreNowService;
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            _logger = logger;
        }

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

        [HttpPost("initialize-patch-7777")]
        public async Task<ActionResult> InitializeKoreNowPatch7777()
        {
            try
            {
                _logger.LogInformation("Initializing KoreNow Global Patch 7777");
                var success = await _koreNowService.InitializeKoreNowPatch7777Async();
<<<<<<< HEAD

                if (success)
                {
                    return Ok(new
                    {
                        success = true,
=======
                
                if (success)
                {
                    return Ok(new { 
                        success = true, 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                        message = "KoreNow Global Patch 7777 initialized successfully",
                        patchId = "KORENOW-GLOBAL-PATCH-7777",
                        timestamp = DateTime.UtcNow,
                        system = "KoreNow",
                        entity = "Bank of Commonwealth",
<<<<<<< HEAD
                        koreId = "150125b1/b231f4e5-826c-0a1b-03e8-001540009abc",
=======
                        koreId = "KORE-ID:COMMBANK-UK-MT",
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

        [HttpGet("correspondent-accounts/{currency}")]
        public async Task<ActionResult<List<CorrespondentAccount>>> GetCorrespondentAccountsByCurrency(string currency)
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
                var accounts = config.CorrespondentAccounts
                    .Where(a => a.Currency.Equals(currency, StringComparison.OrdinalIgnoreCase))
                    .ToList();
<<<<<<< HEAD

=======
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                if (!accounts.Any())
                {
                    return NotFound(new { error = $"No correspondent accounts found for currency {currency}" });
                }
<<<<<<< HEAD

=======
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                return Ok(accounts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve correspondent accounts for currency {Currency}", currency);
                return StatusCode(500, new { error = "Failed to retrieve correspondent accounts", details = ex.Message });
            }
        }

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
<<<<<<< HEAD
                return Ok(new
                {
                    isValid,
                    swift = request.Swift,
=======
                return Ok(new { 
                    isValid, 
                    swift = request.Swift, 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

        [HttpGet("activated-systems")]
        public async Task<ActionResult<List<string>>> GetActivatedSystems()
        {
            try
            {
                var systems = await _koreNowService.GetActivatedSystemsAsync();
<<<<<<< HEAD
                return Ok(new
                {
=======
                return Ok(new { 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD
                    var transactionId = _koreIdService.GenerateTransactionKoreId();
                    return Ok(new
                    {
=======
                    var transactionId = $"KORENOW-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}";
                    return Ok(new {
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

        [HttpGet("payment-systems")]
        public async Task<ActionResult> GetPaymentSystems()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
<<<<<<< HEAD
                return Ok(new
                {
=======
                return Ok(new {
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

        [HttpGet("exchanges")]
        public async Task<ActionResult> GetExchanges()
        {
            try
            {
                var config = await _koreNowService.GetBankOfCommonwealthConfigAsync();
<<<<<<< HEAD
                return Ok(new
                {
=======
                return Ok(new {
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
