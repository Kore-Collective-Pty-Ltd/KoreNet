using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System.Text.Json;
using UetrContract = global::Common.Fabric.Validation.UetrContract;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Unified banking documentation endpoints for all banks.
    /// Provides MT103, MT910, POP, deposit slips, statements,
    /// wire confirmations, and compliance documents.
    /// </summary>
    [ApiController]
    [Authorize]
    public class BankingDocumentationUnifiedController : ControllerBase
    {
        private readonly ILogger<BankingDocumentationUnifiedController> _logger;

        public BankingDocumentationUnifiedController(ILogger<BankingDocumentationUnifiedController> logger)
        {
            _logger = logger;
        }


        private IActionResult DocumentEndpointUnavailable(string operation)
        {
            var correlationId = Guid.NewGuid().ToString();
            _logger.LogCritical(
                "[FAILGATE] {Operation} rejected - no document-generation backend is wired in this deployment. correlationId={CorrelationId}",
                operation, correlationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                operation,
                correlationId,
                code = "DOCUMENT_SERVICE_UNAVAILABLE",
                message = "Banking document generation is not backed by a real document service in this deployment. No document was generated."
            });
        }

        private record BankInfo(string Name, string Swift, string Country);

        private static readonly Dictionary<string, BankInfo> SupportedBanks = new()
        {
            ["FNB"] = new("First National Bank", "FIRNZAJJ", "ZA"),
            ["INVESTEC"] = new("Investec Bank", "IVESZAJJ", "ZA"),
            ["ABSA"] = new("ABSA Bank", "ABSAZAJJ", "ZA"),
            ["STANDARD"] = new("Standard Bank", "SBZAZAJJ", "ZA"),
            ["CAPITEC"] = new("Capitec Bank", "CABORAJJ", "ZA"),
            ["NEDBANK"] = new("Nedbank", "NEDSZAJJ", "ZA"),
            ["TYMEBANK"] = new("TymeBank", "TABORAJJ", "ZA"),
            ["HSBC"] = new("HSBC Holdings", "HSBCHKHH", "HK"),
            ["CITI"] = new("Citibank", "CITIUS33", "US"),
            ["BARCLAYS"] = new("Barclays", "BARCGB22", "GB"),
            ["WELLSFARGO"] = new("Wells Fargo", "WFBIUS6S", "US"),
            ["BOA"] = new("Bank of America", "BOFAUS3N", "US"),
            ["JPMORGAN"] = new("JPMorgan Chase", "CHASUS33", "US"),
            ["WISE"] = new("Wise (TransferWise)", "TRWIBEB1", "BE"),
            ["BOC"] = new("Bank of China", "BKCHCNBJ", "CN"),
        };

        private static BankInfo GetBank(string? bankId) =>
            SupportedBanks.GetValueOrDefault(bankId?.ToUpper() ?? "FNB") ?? new("First National Bank", "FIRNZAJJ", "ZA");

        // ═══════════════════════════════════════════════════════════════════
        // SWIFT DOCUMENTATION: /api/swift-documentation/*
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/swift-documentation/mt103")]
        public IActionResult SwiftMt103([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/swift-documentation/mt103");
        }
        [HttpPost("api/swift-documentation/mt910")]
        public IActionResult SwiftMt910([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/swift-documentation/mt910");
        }
        [HttpPost("api/swift-documentation/mt199")]
        public IActionResult SwiftMt199([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/swift-documentation/mt199");
        }

        // ═══════════════════════════════════════════════════════════════════
        // PAYMENT DOCUMENTATION: /api/payment-documentation/*
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/payment-documentation/generate")]
        public IActionResult GeneratePaymentDocumentation([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/payment-documentation/generate");
        }
        [HttpPost("api/payment-documentation/pop")]
        public IActionResult GenerateProofOfPayment([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/payment-documentation/pop");
        }

        // ═══════════════════════════════════════════════════════════════════
        // ACCOUNT DOCUMENTATION: /api/account-documentation/*
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/account-documentation/confirmation")]
        public IActionResult GenerateAccountConfirmation([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/account-documentation/confirmation");
        }
        [HttpPost("api/account-documentation/statement")]
        public IActionResult GenerateAccountStatement([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/account-documentation/statement");
        }

        // ═══════════════════════════════════════════════════════════════════
        // BANK DOCUMENTATION EXTRA: /api/bank-documentation/mt103
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/bank-documentation/mt103")]
        public IActionResult BankDocMt103([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/bank-documentation/mt103");
        }
        [HttpPost("api/bank-documentation/deposit-slip-branded")]
        public IActionResult BankDocDepositSlipBranded([FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/bank-documentation/deposit-slip-branded");
        }

        // ═══════════════════════════════════════════════════════════════════
        // OPEN BANKING ACCOUNT STATEMENTS: /api/v1/accounts/{accountNumber}/statements
        // (alternative route for V1CompatibilityController.Accounts)
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/v1/accounts/{accountNumber}/statement")]
        public IActionResult GetAccountStatementAlt(string accountNumber, [FromBody] JsonElement request)
        {
            return DocumentEndpointUnavailable("api/v1/accounts/{accountNumber}/statement");
        }

        // ═══════════════════════════════════════════════════════════════════
        // OPEN BANKING BALANCE: /api/open-banking/account-doc/balance
        // ═══════════════════════════════════════════════════════════════════
        [HttpGet("api/open-banking/account-doc/balance")]
        public IActionResult GetOpenBankingBalance([FromQuery] string? accountNumber, [FromQuery] string? bankId)
        {
            return DocumentEndpointUnavailable("api/open-banking/account-doc/balance");
        }
    }
}
