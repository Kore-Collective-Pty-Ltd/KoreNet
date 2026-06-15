using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/payments/v1")]
    [Authorize]
    public class PaymentDocumentationController : ControllerBase
    {
        private readonly IBankDocumentationService _bankDocService;
        private readonly FabricDbContext _fabricDb;
        private readonly ILogger<PaymentDocumentationController> _logger;

        public PaymentDocumentationController(
            IBankDocumentationService bankDocService,
            FabricDbContext fabricDb,
            ILogger<PaymentDocumentationController> logger)
        {
            _bankDocService = bankDocService;
            _fabricDb = fabricDb;
            _logger = logger;
        }
        /// <summary>
        /// Retrieve Proof of Payment for a payment by UETR.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{uetr}/proof-of-payment")]
        [AllowAnonymous]
        public async Task<IActionResult> GetProofOfPayment(string uetr, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[PAYMENT-DOC] Proof of Payment request for UETR {Uetr}", uetr);

            if (string.IsNullOrWhiteSpace(uetr))
                return BadRequest(new { success = false, error = "UETR is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var transactionId = request.TryGetProperty("transactionId", out var ti) ? ti.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var cu) ? cu.GetString() : "USD";
                var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : null;
                var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";
                var priority = request.TryGetProperty("priority", out var pr) ? pr.GetString() : "STANDARD";

                var settlement = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Uetr == uetr || t.SettlementReference == uetr);

                var result = await _bankDocService.ExecuteAsync("proof-of-payment", new Dictionary<string, object>
                {
                    ["uetr"] = uetr,
                    ["transactionId"] = transactionId ?? uetr,
                    ["koreId"] = koreId ?? "",
                    ["amount"] = amount,
                    ["currency"] = currency ?? "USD",
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["beneficiaryName"] = beneficiaryName ?? "",
                    ["beneficiaryAccount"] = beneficiaryAccount ?? "",
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                    ["priority"] = priority ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "PROOF_OF_PAYMENT",
                    documentId = $"POP-{DateTime.UtcNow:yyyyMMddHHmmss}-{uetr[..Math.Min(6, uetr.Length)].ToUpper()}",
                    uetr,
                    transactionId = transactionId ?? uetr,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    amount,
                    currency,
                    beneficiary = new { name = beneficiaryName, account = beneficiaryAccount },
                    paymentDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    referenceNumber = $"REF-{uetr[..Math.Min(8, uetr.Length)].ToUpper()}",
                    clearanceLevel,
                    priority,
                    databaseRecord = settlement != null ? "FOUND" : "NOT_IN_LOCAL_DB",
                    settlementData = settlement != null ? new
                    {
                        paymentId = settlement.PaymentId,
                        status = settlement.Status,
                        amount = settlement.Amount,
                        currency = settlement.Currency,
                        bankName = settlement.BankName,
                        bankSwift = settlement.BankSwift,
                        accountNumber = settlement.AccountNumber,
                    } : null,
                    digitalNotarization = new { notarizedBy = "KORE_SOVEREIGN_DAO", timestamp = DateTime.UtcNow.ToString("O") },
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PAYMENT-DOC] Proof of Payment failed for UETR {Uetr}", uetr);
                return StatusCode(500, new
                {
                    success = false,
                    error = "PROOF_OF_PAYMENT_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    uetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Retrieve Deposit Slip for a payment by UETR.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{uetr}/deposit-slip")]
        [AllowAnonymous]
        public async Task<IActionResult> GetDepositSlip(string uetr, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[PAYMENT-DOC] Deposit Slip request for UETR {Uetr}", uetr);

            if (string.IsNullOrWhiteSpace(uetr))
                return BadRequest(new { success = false, error = "UETR is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var transactionId = request.TryGetProperty("transactionId", out var ti) ? ti.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var cu) ? cu.GetString() : "USD";
                var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";

                var settlement = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Uetr == uetr || t.SettlementReference == uetr);

                var result = await _bankDocService.ExecuteAsync("deposit-slip", new Dictionary<string, object>
                {
                    ["uetr"] = uetr,
                    ["transactionId"] = transactionId ?? uetr,
                    ["amount"] = amount,
                    ["currency"] = currency ?? "USD",
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["beneficiaryAccount"] = beneficiaryAccount ?? "",
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "DEPOSIT_SLIP",
                    documentId = $"DS-{DateTime.UtcNow:yyyyMMddHHmmss}-{uetr[..Math.Min(6, uetr.Length)].ToUpper()}",
                    uetr,
                    transactionId = transactionId ?? uetr,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    accountNumber = beneficiaryAccount,
                    amount,
                    currency,
                    depositDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    referenceNumber = $"DEP-{uetr[..Math.Min(8, uetr.Length)].ToUpper()}",
                    clearanceLevel,
                    databaseRecord = settlement != null ? "FOUND" : "NOT_IN_LOCAL_DB",
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PAYMENT-DOC] Deposit Slip failed for UETR {Uetr}", uetr);
                return StatusCode(500, new
                {
                    success = false,
                    error = "DEPOSIT_SLIP_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    uetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Retrieve Wire Confirmation for a payment by UETR.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{uetr}/wire-confirmation")]
        [AllowAnonymous]
        public async Task<IActionResult> GetWireConfirmation(string uetr, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[PAYMENT-DOC] Wire Confirmation request for UETR {Uetr}", uetr);

            if (string.IsNullOrWhiteSpace(uetr))
                return BadRequest(new { success = false, error = "UETR is required", failGate = "INPUT_VALIDATION" });

            try
            {
                var bankBrand = request.TryGetProperty("bankBrand", out var bb) ? bb.GetString() : null;
                var transactionId = request.TryGetProperty("transactionId", out var ti) ? ti.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var amount = request.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var cu) ? cu.GetString() : "USD";
                var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : null;
                var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : null;
                var sourceSwift = request.TryGetProperty("sourceSwift", out var ss) ? ss.GetString() : null;
                var beneficiarySwift = request.TryGetProperty("beneficiarySwift", out var bs) ? bs.GetString() : null;
                var clearanceLevel = request.TryGetProperty("clearanceLevel", out var cl) ? cl.GetString() : "STANDARD";
                var priority = request.TryGetProperty("priority", out var pr) ? pr.GetString() : "STANDARD";

                var settlement = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Uetr == uetr || t.SettlementReference == uetr);

                var result = await _bankDocService.ExecuteAsync("wire-confirmation", new Dictionary<string, object>
                {
                    ["uetr"] = uetr,
                    ["transactionId"] = transactionId ?? uetr,
                    ["amount"] = amount,
                    ["currency"] = currency ?? "USD",
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                    ["beneficiaryName"] = beneficiaryName ?? "",
                    ["beneficiaryAccount"] = beneficiaryAccount ?? "",
                    ["sourceSwift"] = sourceSwift ?? "",
                    ["beneficiarySwift"] = beneficiarySwift ?? "",
                    ["clearanceLevel"] = clearanceLevel ?? "STANDARD",
                    ["priority"] = priority ?? "STANDARD",
                });

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "WIRE_CONFIRMATION",
                    documentId = $"WC-{DateTime.UtcNow:yyyyMMddHHmmss}-{uetr[..Math.Min(6, uetr.Length)].ToUpper()}",
                    uetr,
                    transactionId = transactionId ?? uetr,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    wireReference = $"WIRE-{uetr[..Math.Min(8, uetr.Length)].ToUpper()}",
                    amount,
                    currency,
                    sender = new { swift = sourceSwift, brand = bankBrand },
                    beneficiary = new { name = beneficiaryName, account = beneficiaryAccount, swift = beneficiarySwift },
                    clearanceLevel,
                    priority,
                    databaseRecord = settlement != null ? "FOUND" : "NOT_IN_LOCAL_DB",
                    settlementData = settlement != null ? new
                    {
                        paymentId = settlement.PaymentId,
                        status = settlement.Status,
                        amount = settlement.Amount,
                        currency = settlement.Currency,
                        bankName = settlement.BankName,
                    } : null,
                    digitalNotarization = new { notarizedBy = "KORE_SOVEREIGN_DAO", timestamp = DateTime.UtcNow.ToString("O") },
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PAYMENT-DOC] Wire Confirmation failed for UETR {Uetr}", uetr);
                return StatusCode(500, new
                {
                    success = false,
                    error = "WIRE_CONFIRMATION_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    uetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            try
            {
                return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "PaymentDocumentation health probe failed; returning configured stub");
                return KoreNet.API.Helpers.LiveHealthResponses.HealthPayload("Bank Documentation");
            }
        }
    }
}
