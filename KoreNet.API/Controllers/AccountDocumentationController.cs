using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/accounts/v1")]
    [Authorize]
    public class AccountDocumentationController : ControllerBase
    {
        private readonly IBankDocumentationService _bankDocService;
        private readonly IBankStatementService _bankStatementService;
        private readonly FabricDbContext _fabricDb;
        private readonly ILogger<AccountDocumentationController> _logger;

        public AccountDocumentationController(
            IBankDocumentationService bankDocService,
            IBankStatementService bankStatementService,
            FabricDbContext fabricDb,
            ILogger<AccountDocumentationController> logger)
        {
            _bankDocService = bankDocService;
            _bankStatementService = bankStatementService;
            _fabricDb = fabricDb;
            _logger = logger;
        }
        /// <summary>
        /// Retrieve statement extract for a payment reference.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{reference}/statement-extract")]
        [AllowAnonymous]
        public async Task<IActionResult> GetStatementExtract(string reference, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[ACCOUNT-DOC] Statement extract request for reference {Reference}", reference);

            if (string.IsNullOrWhiteSpace(reference))
                return BadRequest(new { success = false, error = "Payment reference is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var transactionId = request.TryGetProperty("transactionId", out var ti) ? ti.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var cu) ? cu.GetString() : "USD";
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";

                var settlement = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Uetr == reference || t.SettlementReference == reference);

                var result = await _bankDocService.ExecuteAsync("statement-extract", new Dictionary<string, object>
                {
                    ["reference"] = reference,
                    ["transactionId"] = transactionId ?? reference,
                    ["koreId"] = koreId ?? "",
                    ["amount"] = amount,
                    ["currency"] = currency ?? "USD",
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "STATEMENT_EXTRACT",
                    documentId = $"SE-{DateTime.UtcNow:yyyyMMddHHmmss}-{reference[..Math.Min(6, reference.Length)].ToUpper()}",
                    reference,
                    transactionId = transactionId ?? reference,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    extractPeriod = new
                    {
                        from = DateTime.UtcNow.AddDays(-5).ToString("yyyy-MM-dd"),
                        to = DateTime.UtcNow.ToString("yyyy-MM-dd")
                    },
                    amount,
                    currency,
                    clearanceLevel,
                    databaseRecord = settlement != null ? "FOUND" : "NOT_IN_LOCAL_DB",
                    settlementData = settlement != null ? new
                    {
                        paymentId = settlement.PaymentId,
                        status = settlement.Status,
                        amount = settlement.Amount,
                        currency = settlement.Currency,
                        accountNumber = settlement.AccountNumber,
                        bankName = settlement.BankName,
                    } : null,
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[ACCOUNT-DOC] Statement extract failed for reference {Reference}", reference);
                return StatusCode(500, new
                {
                    success = false,
                    error = "STATEMENT_EXTRACT_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    reference,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    }
}
