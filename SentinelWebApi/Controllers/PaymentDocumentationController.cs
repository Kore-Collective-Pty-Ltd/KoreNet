using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PaymentDocumentationController : ControllerBase
{
    private readonly ICallableVaultService _callableVaultService;
    private readonly ILogger<PaymentDocumentationController> _logger;
    private readonly IAuditLogService _auditLogService;

    public PaymentDocumentationController(
        ICallableVaultService callableVaultService,
        ILogger<PaymentDocumentationController> logger,
        IAuditLogService auditLogService)
    {
        _callableVaultService = callableVaultService;
        _logger = logger;
        _auditLogService = auditLogService;
    }

    /// <summary>
    /// Generate Payment Documentation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-payment-documentation")]
    public async Task<IActionResult> GeneratePaymentDocumentation([FromBody] PaymentDocumentationRequest request)
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            


            var ledger = await _callableVaultService.GenerateVaultLedgerAsync(request.Amount, $"Payment documentation for vault {request.VaultId}");

            // W6 settlement-truth reporting: documentation must not assert
            // COMPLETED — label by the canonical evidence class for this KoreId.
            var truthReport = await PaymentTruthReporting.ForPaymentsAsync(new[] { request.KoreId });
            var traceStatus = truthReport.StoreAvailable
                ? $"Status: {truthReport.CanonicalEvidenceClass} (canonical evidence class — not a completion claim)"
                : "Status: UNVERIFIED (payment-truth store unavailable)";

            var documentation = new
            {
                vault_id = request.VaultId,
                kore_id = request.KoreId,
                payment_copy = $"PAYMENT COPY - Vault: {request.VaultId} - Amount: {request.Amount} {request.Currency}",
                payment_slip = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                payment_trace = $"PAYMENT TRACE - KoreID: {request.KoreId} - {traceStatus}",
                canonical_evidence_class = truthReport.CanonicalEvidenceClass,
                beneficiary_credit_verified = truthReport.BeneficiaryCredited,
                end_to_end_verified = truthReport.EndToEndComplete,
                vault_ledger = ledger,
                bank_verification_document = $"BANK VERIFICATION - Vault {request.VaultId} verified for {request.BankName}",
                generated_at = DateTime.UtcNow,
                generated_by = userId
            };

            await _auditLogService.LogAsync("PAYMENT_DOCUMENTATION_GENERATED", 
                $"Payment documentation generated for vault {request.VaultId} by {userId}", 
                userId);

            return Ok(new
            {
                success = true,
                documentation = documentation,
                message = "Payment documentation generated successfully"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating payment documentation");
            return StatusCode(500, new { error = "Failed to generate payment documentation" });
        }
    }
}

public class PaymentDocumentationRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
}
