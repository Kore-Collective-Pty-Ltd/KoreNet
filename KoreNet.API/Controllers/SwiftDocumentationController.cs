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
    [Route("api/swift/v1/messages")]
    [Authorize]
    public class SwiftDocumentationController : ControllerBase
    {
        private readonly ISwiftMessageService _swiftService;
        private readonly IBankDocumentationService _bankDocService;
        private readonly FabricDbContext _fabricDb;
        private readonly ILogger<SwiftDocumentationController> _logger;
        private readonly global::Common.Fabric.Services.IKoreIdService _koreIdService;

        public SwiftDocumentationController(
            ISwiftMessageService swiftService,
            IBankDocumentationService bankDocService,
            FabricDbContext fabricDb,
            ILogger<SwiftDocumentationController> logger,
            global::Common.Fabric.Services.IKoreIdService koreIdService)
        {
            _swiftService = swiftService;
            _bankDocService = bankDocService;
            _fabricDb = fabricDb;
            _logger = logger;
            _koreIdService = koreIdService;
        }

        private static bool UpstreamSucceeded(object? result)
        {
            if (result is JsonElement je && je.ValueKind == JsonValueKind.Object
                && je.TryGetProperty("success", out var s))
                return s.ValueKind == JsonValueKind.True;
            var prop = result?.GetType().GetProperty("success");
            return prop is not null && prop.GetValue(result) is bool b && b;
        }
        /// <summary>
        /// Retrieve MT103 confirmation for a payment by UETR.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{uetr}/mt103-confirmation")]
        [AllowAnonymous]
        public async Task<IActionResult> GetMt103Confirmation(string uetr, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[SWIFT-DOC] MT103 confirmation request for UETR {Uetr}", uetr);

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

                var result = await _bankDocService.ExecuteAsync("mt103-confirmation", new Dictionary<string, object>
                {
                    ["uetr"] = uetr,
                    ["transactionId"] = transactionId ?? uetr,
                    ["koreId"] = koreId ?? "",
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

                if (!UpstreamSucceeded(result))
                {
                    return StatusCode(StatusCodes.Status502BadGateway, new
                    {
                        success = false,
                        error = "DOC_SERVICE_UNAVAILABLE",
                        failGate = "SERVICE_UNAVAILABLE",
                        message = "Bank documentation service did not generate the MT103 confirmation.",
                        uetr,
                        serviceResult = result,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }

                var txnRef = transactionId ?? $"PAY-{DateTime.UtcNow:yyyyMMdd}-{uetr[..Math.Min(8, uetr.Length)]}";
                var beneSwift = beneficiarySwift ?? "";
                var beneCountry = beneSwift.Length >= 6 ? beneSwift.Substring(4, 2) : "";

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "MT103_CONFIRMATION",
                    documentId = _koreIdService.GenerateSpecialKoreId("DOC", $"{DateTime.UtcNow:yyyyMMddHHmmss}-{uetr[..Math.Min(6, uetr.Length)].ToUpper()}"),
                    uetr,
                    transactionId = txnRef,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    swiftFields = new
                    {
                        field20 = txnRef,
                        field23B = "CRED",
                        field32A = new { date = DateTime.UtcNow.ToString("yyMMdd"), currency, amount },
                        field50K = "KoreNet INF-01-SOV Vault Custody",
                        field52A = sourceSwift ?? "BOFAUS3N",
                        field57A = beneficiarySwift ?? "",
                        field59 = new { account = beneficiaryAccount, name = beneficiaryName },
                        field70 = koreId ?? "",
                        field71A = "OUR",
                        field72 = "/ACK/REQUEST ACKNOWLEDGMENT"
                    },
                    block3 = new { tag108 = uetr },
                    riskClassification = beneCountry.Equals("ZA", StringComparison.OrdinalIgnoreCase) ? "domestic" : "international",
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
                    } : null,
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SWIFT-DOC] MT103 confirmation failed for UETR {Uetr}", uetr);
                return StatusCode(500, new
                {
                    success = false,
                    error = "MT103_CONFIRMATION_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    uetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Retrieve MT910 credit notification for a payment by UETR.
        /// Fail-gated: returns proper error if service unavailable.
        /// </summary>
        [HttpPost("{uetr}/mt910")]
        [AllowAnonymous]
        public async Task<IActionResult> GetMt910CreditNotification(string uetr, [FromBody] JsonElement request)
        {
            _logger.LogInformation("[SWIFT-DOC] MT910 credit notification request for UETR {Uetr}", uetr);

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

                var settlement = await _fabricDb.SettlementTransactions
                    .AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Uetr == uetr || t.SettlementReference == uetr);

                var result = await _bankDocService.ExecuteAsync("mt910-credit-notification", new Dictionary<string, object>
                {
                    ["uetr"] = uetr,
                    ["transactionId"] = transactionId ?? uetr,
                    ["amount"] = amount,
                    ["currency"] = currency ?? "USD",
                    ["bankBrand"] = bankBrand ?? "KORE_COLLECTIVE",
                });

                if (!UpstreamSucceeded(result))
                {
                    return StatusCode(StatusCodes.Status502BadGateway, new
                    {
                        success = false,
                        error = "DOC_SERVICE_UNAVAILABLE",
                        failGate = "SERVICE_UNAVAILABLE",
                        message = "Bank documentation service did not generate the MT910 notification.",
                        uetr,
                        serviceResult = result,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }

                return Ok(new
                {
                    success = true,
                    status_code = 200,
                    documentType = "MT910_CREDIT_NOTIFICATION",
                    documentId = _koreIdService.GenerateSpecialKoreId("DOC", $"{DateTime.UtcNow:yyyyMMddHHmmss}-{uetr[..Math.Min(6, uetr.Length)].ToUpper()}"),
                    uetr,
                    transactionId = transactionId ?? uetr,
                    koreId,
                    branding = bankBrand ?? "KORE_COLLECTIVE",
                    registrationNumber = "2020/118214/07",
                    creditAdvice = new
                    {
                        field20 = $"MT910-{uetr[..Math.Min(8, uetr.Length)]}",
                        field25 = beneficiaryAccount,
                        field32A = new { date = DateTime.UtcNow.ToString("yyMMdd"), currency, amount },
                        field52A = bankBrand,
                        field72 = "/ACK/REQUEST ACKNOWLEDGMENT"
                    },
                    beneficiary = new { name = beneficiaryName, account = beneficiaryAccount },
                    clearanceLevel,
                    databaseRecord = settlement != null ? "FOUND" : "NOT_IN_LOCAL_DB",
                    settlementData = settlement != null ? new
                    {
                        paymentId = settlement.PaymentId,
                        status = settlement.Status,
                        amount = settlement.Amount,
                        currency = settlement.Currency,
                    } : null,
                    serviceResult = result,
                    generatedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SWIFT-DOC] MT910 credit notification failed for UETR {Uetr}", uetr);
                return StatusCode(500, new
                {
                    success = false,
                    error = "MT910_NOTIFICATION_FAILED",
                    failGate = "SERVICE_ERROR",
                    message = ex.Message,
                    uetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    }
}
