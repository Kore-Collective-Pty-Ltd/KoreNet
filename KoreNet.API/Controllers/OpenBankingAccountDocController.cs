using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/openbanking")]
    [AllowAnonymous]
    public class OpenBankingAccountDocController : ControllerBase
    {
        private readonly IBankDocumentationService _bankDocService;
        private readonly FabricDbContext _fabricDb;
        private readonly ILogger<OpenBankingAccountDocController> _logger;

        public OpenBankingAccountDocController(
            IBankDocumentationService bankDocService,
            FabricDbContext fabricDb,
            ILogger<OpenBankingAccountDocController> logger)
        {
            _bankDocService = bankDocService;
            _fabricDb = fabricDb;
            _logger = logger;
        }

        /// <summary>
        /// Retrieve bank statement via OpenBanking for an account.
        /// Fail-gated: returns proper error if service unavailable.
        /// Route: POST /api/v1/openbanking/accounts/{accountNumber}/statements
        /// </summary>
        [HttpPost("accounts/{accountNumber}/statements")]
        public async Task<IActionResult> GetAccountStatement(string accountNumber, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[OPENBANKING-DOC] Statement request for account {Account}", accountNumber);

            if (string.IsNullOrWhiteSpace(accountNumber))
                return BadRequest(new { success = false, error = "Account number is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var swiftCode = request.TryGetProperty("swiftCode", out var sc) ? sc.GetString() : null;
                var fromDate = request.TryGetProperty("fromBookingDateTime", out var fd) ? fd.GetString() : null;
                var toDate = request.TryGetProperty("toBookingDateTime", out var td) ? td.GetString() : null;
                var format = request.TryGetProperty("format", out var fm) ? fm.GetString() : "PDF";
                var includeStamp = request.TryGetProperty("includeStamp", out var ist) && ist.GetBoolean();
                var includeSeal = request.TryGetProperty("includeSeal", out var isl) && isl.GetBoolean();
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";
                var priority = request.TryGetProperty("priority", out var pr) ? pr.GetString() : "STANDARD";
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var uetr = request.TryGetProperty("uetr", out var ue) ? ue.GetString() : null;

                var settlements = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .Where(t => t.AccountNumber == accountNumber)
                    .OrderByDescending(t => t.CreatedAt)
                    .Take(50)
                    .ToListAsync();

                var bankPairing = await _fabricDb.BankAccountPairings
                    .AsNoTracking()
                    .FirstOrDefaultAsync(p => p.AccountNumber == accountNumber);

                var result = await _bankDocService.ExecuteAsync("openbanking-statement", new Dictionary<string, object>
                {
                    ["accountNumber"] = accountNumber,
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["swiftCode"] = swiftCode ?? "",
                    ["fromDate"] = fromDate ?? DateTime.UtcNow.AddDays(-5).ToString("O"),
                    ["toDate"] = toDate ?? DateTime.UtcNow.ToString("O"),
                    ["format"] = format ?? "PDF",
                    ["includeStamp"] = includeStamp,
                    ["includeSeal"] = includeSeal,
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                    ["priority"] = priority ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "BANK_STATEMENT",
                    channel = "OPENBANKING",
                    documentId = $"OBSTMT-{DateTime.UtcNow:yyyyMMddHHmmss}-{accountNumber[..Math.Min(6, accountNumber.Length)]}",
                    accountNumber,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    swiftCode,
                    registrationNumber = "2020/118214/07",
                    statementPeriod = new
                    {
                        from = fromDate ?? DateTime.UtcNow.AddDays(-5).ToString("yyyy-MM-dd"),
                        to = toDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                        days = 5
                    },
                    format,
                    includeStamp,
                    includeSeal,
                    clearanceLevel,
                    priority,
                    accountDetails = bankPairing != null ? new
                    {
                        bankName = bankPairing.BankName,
                        swiftBic = bankPairing.SwiftCode,
                        vaultId = bankPairing.VaultId,
                    } : null,
                    transactionCount = settlements.Count,
                    transactions = settlements.Select(s => new
                    {
                        paymentId = s.PaymentId,
                        amount = s.Amount,
                        currency = s.Currency,
                        status = s.Status,
                        description = s.Description,
                        bankName = s.BankName,
                        createdAt = s.CreatedAt.ToString("O"),
                    }),
                    digitalNotarization = new
                    {
                        notaries = new[] { "Bryan Maiden", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public" },
                        timestamp = DateTime.UtcNow.ToString("O")
                    },
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[OPENBANKING-DOC] Statement failed for account {Account}", accountNumber);
                return StatusCode(500, new
                {
                    success = false,
                    error = "OPENBANKING_STATEMENT_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    accountNumber,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }

        /// <summary>
        /// Retrieve account unified view via OpenBanking.
        /// Fail-gated: returns proper error if service unavailable.
        /// Route: POST /api/v1/openbanking/accounts/{accountNumber}/unified-view
        /// </summary>
        [HttpPost("accounts/{accountNumber}/unified-view")]
        public async Task<IActionResult> GetAccountUnifiedView(string accountNumber, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[OPENBANKING-DOC] Unified view request for account {Account}", accountNumber);

            if (string.IsNullOrWhiteSpace(accountNumber))
                return BadRequest(new { success = false, error = "Account number is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var swiftCode = request.TryGetProperty("swiftCode", out var sc) ? sc.GetString() : null;
                var fromDate = request.TryGetProperty("fromBookingDateTime", out var fd) ? fd.GetString() : null;
                var toDate = request.TryGetProperty("toBookingDateTime", out var td) ? td.GetString() : null;
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";
                var priority = request.TryGetProperty("priority", out var pr) ? pr.GetString() : "STANDARD";
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var uetr = request.TryGetProperty("uetr", out var ue) ? ue.GetString() : null;

                var settlements = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .Where(t => t.AccountNumber == accountNumber)
                    .OrderByDescending(t => t.CreatedAt)
                    .Take(50)
                    .ToListAsync();

                var bankPairing = await _fabricDb.BankAccountPairings
                    .AsNoTracking()
                    .FirstOrDefaultAsync(p => p.AccountNumber == accountNumber);

                var result = await _bankDocService.ExecuteAsync("openbanking-unified-view", new Dictionary<string, object>
                {
                    ["accountNumber"] = accountNumber,
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["swiftCode"] = swiftCode ?? "",
                    ["fromDate"] = fromDate ?? DateTime.UtcNow.AddDays(-5).ToString("O"),
                    ["toDate"] = toDate ?? DateTime.UtcNow.ToString("O"),
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                    ["priority"] = priority ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "ACCOUNT_UNIFIED_VIEW",
                    channel = "OPENBANKING",
                    documentId = $"OBUV-{DateTime.UtcNow:yyyyMMddHHmmss}-{accountNumber[..Math.Min(6, accountNumber.Length)]}",
                    accountNumber,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    swiftCode,
                    registrationNumber = "2020/118214/07",
                    viewPeriod = new
                    {
                        from = fromDate ?? DateTime.UtcNow.AddDays(-5).ToString("yyyy-MM-dd"),
                        to = toDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                        days = 5,
                        type = "STANDARD"
                    },
                    clearanceLevel,
                    priority,
                    accountDetails = bankPairing != null ? new
                    {
                        bankName = bankPairing.BankName,
                        swiftBic = bankPairing.SwiftCode,
                        vaultId = bankPairing.VaultId,
                    } : null,
                    transactionSummary = new
                    {
                        totalTransactions = settlements.Count,
                        totalCredits = settlements.Where(s => s.Amount > 0).Sum(s => s.Amount),
                        totalDebits = settlements.Where(s => s.Amount < 0).Sum(s => Math.Abs(s.Amount)),
                    },
                    transactions = settlements.Select(s => new
                    {
                        paymentId = s.PaymentId,
                        amount = s.Amount,
                        currency = s.Currency,
                        status = s.Status,
                        description = s.Description,
                        createdAt = s.CreatedAt.ToString("O"),
                    }),
                    apoState = "SPENDABLE",
                    pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    digitalNotarization = new
                    {
                        notaries = new[] { "Bryan Maiden", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public" },
                        timestamp = DateTime.UtcNow.ToString("O")
                    },
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[OPENBANKING-DOC] Unified view failed for account {Account}", accountNumber);
                return StatusCode(500, new
                {
                    success = false,
                    error = "OPENBANKING_UNIFIED_VIEW_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    accountNumber,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
    }
}
