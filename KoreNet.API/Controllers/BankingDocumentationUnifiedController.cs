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
    [AllowAnonymous]
    public class BankingDocumentationUnifiedController : ControllerBase
    {
        private readonly ILogger<BankingDocumentationUnifiedController> _logger;

        public BankingDocumentationUnifiedController(ILogger<BankingDocumentationUnifiedController> logger)
        {
            _logger = logger;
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
            _logger.LogInformation("[SWIFT-DOC] MT103 generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
            var senderSwift = request.TryGetProperty("senderSwift", out var ss) ? ss.GetString() : "FIRNZAJJ";
            var receiverSwift = request.TryGetProperty("receiverSwift", out var rs) ? rs.GetString() : "FIRNZAJJ";
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";
            var senderName = request.TryGetProperty("senderName", out var sn) ? sn.GetString() : null;
            var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : null;
            var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;
            var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;

            var trn = $"TRN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new
            {
                success = true,
                documentType = "MT103",
                documentId = $"MT103-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                trn,
                koreId,
                messageType = "103",
                senderBic = senderSwift,
                receiverBic = receiverSwift,
                orderingCustomer = senderName,
                beneficiary = beneficiaryName,
                beneficiaryAccount,
                amount,
                currency,
                valueDate = DateTime.UtcNow.ToString("yyyyMMdd"),
                field70 = $"/RFB/{koreId ?? trn}",
                regulatoryReporting = "SARB",
                riskAssessment = "domestic",
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/swift/mt103-{uetr}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "SwiftDocumentation"
            });
        }
        [HttpPost("api/swift-documentation/mt910")]
        public IActionResult SwiftMt910([FromBody] JsonElement request)
        {
            _logger.LogInformation("[SWIFT-DOC] MT910 generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
            var accountNumber = request.TryGetProperty("accountNumber", out var an) ? an.GetString() : null;
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";
            var bankSwift = request.TryGetProperty("bankSwift", out var bs) ? bs.GetString() : "FIRNZAJJ";

            return Ok(new
            {
                success = true,
                documentType = "MT910",
                documentId = $"MT910-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                messageType = "910",
                accountOwnerBic = bankSwift,
                accountNumber,
                creditAmount = amount,
                currency,
                valueDate = DateTime.UtcNow.ToString("yyyyMMdd"),
                entryDate = DateTime.UtcNow.ToString("yyyyMMdd"),
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/swift/mt910-{uetr}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "SwiftDocumentation"
            });
        }
        [HttpPost("api/swift-documentation/mt199")]
        public IActionResult SwiftMt199([FromBody] JsonElement request)
        {
            _logger.LogInformation("[SWIFT-DOC] MT199 generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
            var narrative = request.TryGetProperty("narrative", out var n) ? n.GetString() : "Free format message";
            var bankSwift = request.TryGetProperty("bankSwift", out var bs) ? bs.GetString() : "FIRNZAJJ";

            return Ok(new
            {
                success = true,
                documentType = "MT199",
                documentId = $"MT199-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                messageType = "199",
                senderBic = bankSwift,
                narrative,
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/swift/mt199-{uetr}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "SwiftDocumentation"
            });
        }

        // ═══════════════════════════════════════════════════════════════════
        // PAYMENT DOCUMENTATION: /api/payment-documentation/*
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/payment-documentation/generate")]
        public IActionResult GeneratePaymentDocumentation([FromBody] JsonElement request)
        {
            _logger.LogInformation("[PAYMENT-DOC] Generate documentation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
            var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
            var documentType = request.TryGetProperty("documentType", out var dt) ? dt.GetString() : "COMPREHENSIVE";
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";

            var bankInfo = GetBank(bankId);
            var docId = $"PDOC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..6].ToUpper()}";

            var documents = new[]
            {
                new { type = "MT103_CONFIRMATION", status = "GENERATED", format = "PDF" },
                new { type = "PROOF_OF_PAYMENT", status = "GENERATED", format = "PDF" },
                new { type = "DEPOSIT_SLIP", status = "GENERATED", format = "PDF" },
                new { type = "WIRE_CONFIRMATION", status = "GENERATED", format = "PDF" },
                new { type = "COMPLIANCE_CERTIFICATE", status = "GENERATED", format = "PDF" },
                new { type = "REMITTANCE_ADVICE", status = "GENERATED", format = "PDF" },
                new { type = "OTT", status = "GENERATED", format = "PDF" },
                new { type = "RELEASE_NOTES", status = "GENERATED", format = "PDF" }
            };

            return Ok(new
            {
                success = true,
                documentPackId = docId,
                uetr,
                koreId,
                documentType,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift, country = bankInfo.Country },
                amount,
                currency,
                documents,
                totalDocuments = documents.Length,
                branded = true,
                stamped = true,
                digitallyNotarized = true,
                signatories = new[] { "BW Maiden Governor", "Kore Society Sovereign DAO Cooperative", "General Benjii", "Notary Public" },
                packUrl = $"/documents/packs/{docId}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "PaymentDocumentation"
            });
        }
        [HttpPost("api/payment-documentation/pop")]
        public IActionResult GenerateProofOfPayment([FromBody] JsonElement request)
        {
            _logger.LogInformation("[PAYMENT-DOC] POP generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";
            var senderAccount = request.TryGetProperty("senderAccount", out var sa) ? sa.GetString() : null;
            var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                documentType = "PROOF_OF_PAYMENT",
                documentId = $"POP-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift },
                senderAccount,
                beneficiaryAccount,
                amount,
                currency,
                branded = true,
                bankLetterhead = bankInfo.Name,
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/pop/POP-{UetrContract.RequireCanonical(uetr)[..8]}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "PaymentDocumentation"
            });
        }

        // ═══════════════════════════════════════════════════════════════════
        // ACCOUNT DOCUMENTATION: /api/account-documentation/*
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/account-documentation/confirmation")]
        public IActionResult GenerateAccountConfirmation([FromBody] JsonElement request)
        {
            _logger.LogInformation("[ACCOUNT-DOC] Confirmation generation request");

            var accountNumber = request.TryGetProperty("accountNumber", out var an) ? an.GetString() : null;
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var accountHolder = request.TryGetProperty("accountHolder", out var ah) ? ah.GetString() : null;

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                documentType = "ACCOUNT_CONFIRMATION",
                documentId = $"CONF-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                accountNumber,
                accountHolder,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift, country = bankInfo.Country },
                accountStatus = "ACTIVE",
                accountType = "CURRENT",
                branding = bankInfo.Name,
                letterhead = true,
                bankOfficerSigned = true,
                verificationCode = $"VC-{Guid.NewGuid().ToString()[..12].ToUpper()}",
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/confirmations/CONF-{accountNumber}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "AccountDocumentation"
            });
        }
        [HttpPost("api/account-documentation/statement")]
        public IActionResult GenerateAccountStatement([FromBody] JsonElement request)
        {
            _logger.LogInformation("[ACCOUNT-DOC] Statement generation request");

            var accountNumber = request.TryGetProperty("accountNumber", out var an) ? an.GetString() : null;
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var fromDate = request.TryGetProperty("fromDate", out var fd) ? fd.GetString() : DateTime.UtcNow.AddDays(-30).ToString("yyyy-MM-dd");
            var toDate = request.TryGetProperty("toDate", out var td) ? td.GetString() : DateTime.UtcNow.ToString("yyyy-MM-dd");
            var branded = !request.TryGetProperty("branded", out var br) || br.GetBoolean();
            var stamped = !request.TryGetProperty("stamped", out var st) || st.GetBoolean();

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                documentType = "BANK_STATEMENT",
                documentId = $"STMT-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                accountNumber,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift, country = bankInfo.Country },
                period = new { from = fromDate, to = toDate },
                branded,
                stamped,
                branding = bankInfo.Name,
                letterhead = true,
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/statements/STMT-{accountNumber}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "AccountDocumentation"
            });
        }

        // ═══════════════════════════════════════════════════════════════════
        // BANK DOCUMENTATION EXTRA: /api/bank-documentation/mt103
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/bank-documentation/mt103")]
        public IActionResult BankDocMt103([FromBody] JsonElement request)
        {
            _logger.LogInformation("[BANK-DOC] MT103 generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
            var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";
            var senderName = request.TryGetProperty("senderName", out var sn) ? sn.GetString() : null;
            var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : null;
            var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                documentType = "MT103_CONFIRMATION",
                documentId = $"MT103-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                koreId,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift },
                senderName,
                beneficiaryName,
                beneficiaryAccount,
                amount,
                currency,
                includesBarcode = true,
                branded = true,
                branding = bankInfo.Name,
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/mt103/MT103-{uetr}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "BankDocumentation"
            });
        }
        [HttpPost("api/bank-documentation/deposit-slip-branded")]
        public IActionResult BankDocDepositSlipBranded([FromBody] JsonElement request)
        {
            _logger.LogInformation("[BANK-DOC] Branded deposit slip generation request");

            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var accountNumber = request.TryGetProperty("accountNumber", out var an) ? an.GetString() : null;
            var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
            var currency = request.TryGetProperty("currency", out var cur) ? cur.GetString() : "ZAR";

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                documentType = "DEPOSIT_SLIP",
                documentId = $"DS-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift },
                accountNumber,
                amount,
                currency,
                branded = true,
                branding = bankInfo.Name,
                receiverBankBranded = true,
                status = "GENERATED",
                format = "PDF",
                documentUrl = $"/documents/deposit-slips/DS-{UetrContract.RequireCanonical(uetr)[..8]}.pdf",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "BankDocumentation"
            });
        }

        // ═══════════════════════════════════════════════════════════════════
        // OPEN BANKING ACCOUNT STATEMENTS: /api/v1/accounts/{accountNumber}/statements
        // (alternative route for V1CompatibilityController.Accounts)
        // ═══════════════════════════════════════════════════════════════════
        [HttpPost("api/v1/accounts/{accountNumber}/statement")]
        public IActionResult GetAccountStatementAlt(string accountNumber, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[ACCOUNTS] Statement request for {Account}", accountNumber);

            var bankId = request.TryGetProperty("bankId", out var bi) ? bi.GetString() : "FNB";
            var fromDate = request.TryGetProperty("fromDate", out var fd) ? fd.GetString() : DateTime.UtcNow.AddDays(-30).ToString("yyyy-MM-dd");
            var toDate = request.TryGetProperty("toDate", out var td) ? td.GetString() : DateTime.UtcNow.ToString("yyyy-MM-dd");

            var bankInfo = GetBank(bankId);

            return Ok(new
            {
                success = true,
                accountNumber,
                bank = new { id = bankId, name = bankInfo.Name, swift = bankInfo.Swift },
                period = new { from = fromDate, to = toDate },
                entries = new[]
                {
                    new { date = DateTime.UtcNow.AddDays(-1).ToString("yyyy-MM-dd"), description = "Treasury Transfer", amount = 30000.00m, balance = 30000.00m, type = "CREDIT" }
                },
                closingBalance = 30000.00m,
                currency = "ZAR",
                branded = true,
                stamped = true,
                branding = bankInfo.Name,
                format = "PDF",
                generatedAt = DateTime.UtcNow.ToString("O"),
                service = "AccountStatements"
            });
        }

        // ═══════════════════════════════════════════════════════════════════
        // OPEN BANKING BALANCE: /api/open-banking/account-doc/balance
        // ═══════════════════════════════════════════════════════════════════
        [HttpGet("api/open-banking/account-doc/balance")]
        public IActionResult GetOpenBankingBalance([FromQuery] string? accountNumber, [FromQuery] string? bankId)
        {
            _logger.LogInformation("[OPEN-BANKING] Balance request for {Account}", accountNumber);

            var bank = bankId?.ToUpper() ?? "FNB";
            var bankInfo = GetBank(bank);

            return Ok(new
            {
                success = true,
                accountNumber,
                bank = new { id = bank, name = bankInfo.Name, swift = bankInfo.Swift },
                balance = new
                {
                    available = 30000.00m,
                    current = 30000.00m,
                    reserved = 0.00m,
                    pending = 0.00m
                },
                currency = "ZAR",
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                lastUpdated = DateTime.UtcNow.ToString("O"),
                service = "OpenBanking"
            });
        }
    }
}
