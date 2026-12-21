using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreOrchestrator.Module.Services;

namespace KoreOrchestrator.Module.Controllers;

/// <summary>
/// </summary>
[ApiController]
[Route("api/orchestrator/paystack")]
[Authorize]
public class PaystackController : ControllerBase
{
    private readonly ILogger<PaystackController> _logger;
    private readonly IPaystackIntegrationService _paystackService;

    public PaystackController(
        ILogger<PaystackController> logger,
        IPaystackIntegrationService paystackService)
    {
        _logger = logger;
        _paystackService = paystackService;
    }

    /// <summary>
    /// </summary>
    [HttpPost("payment/initialize")]
    public async Task<IActionResult> InitializePayment([FromBody] InitializePaymentRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Initializing Paystack payment: {Reference}", request.Reference);

            var result = await _paystackService.InitializePaymentAsync(
                request.Email,
                request.Amount,
                request.Currency,
                request.Reference,
                ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message, reference = request.Reference });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initializing Paystack payment: {Reference}", request.Reference);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("payment/verify/{reference}")]
    public async Task<IActionResult> VerifyPayment(string reference, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Verifying Paystack payment: {Reference}", reference);

            var result = await _paystackService.VerifyPaymentAsync(reference, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message, reference });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying Paystack payment: {Reference}", reference);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("transfer/execute")]
    public async Task<IActionResult> ExecuteTransfer([FromBody] ExecuteTransferRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Executing Paystack transfer: Recipient {Recipient}, Amount {Amount} {Currency}",
                request.Recipient, request.Amount, request.Currency);

            var result = await _paystackService.ExecuteTransferAsync(
                request.Recipient,
                request.Amount,
                request.Currency,
                request.Reason,
                ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Paystack transfer");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("transfer/bulk")]
    public async Task<IActionResult> ProcessBulkTransfers([FromBody] BulkTransferRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Processing Paystack bulk transfer: {Count} transfers", request.Transfers.Count);

            var result = await _paystackService.ProcessBulkTransfersAsync(request.Transfers, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message, batchId = result.BatchId });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Paystack bulk transfer");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("virtual-account/create")]
    public async Task<IActionResult> CreateVirtualAccount([FromBody] CreateVirtualAccountRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Creating Paystack virtual account: {CustomerId}", request.CustomerId);

            var result = await _paystackService.CreateVirtualAccountAsync(
                request.CustomerId,
                request.PreferredBank,
                ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating Paystack virtual account: {CustomerId}", request.CustomerId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("payment/status/{reference}")]
    public async Task<IActionResult> GetPaymentStatus(string reference, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Getting Paystack payment status: {Reference}", reference);

            var result = await _paystackService.GetPaymentStatusAsync(reference, ct);

            if (!result.Success)
            {
                return NotFound(new { error = "Payment not found", reference });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting Paystack payment status: {Reference}", reference);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("reconciliation")]
    public async Task<IActionResult> ReconcilePayments([FromBody] ReconciliationRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Reconciling Paystack payments: {From} to {To}", request.From, request.To);

            var result = await _paystackService.ReconcilePaymentsAsync(request.From, request.To, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reconciling Paystack payments");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("report/generate")]
    public async Task<IActionResult> GeneratePaymentReport([FromBody] ReportRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Generating Paystack payment report: {From} to {To}", request.From, request.To);

            var result = await _paystackService.GeneratePaymentReportAsync(request.From, request.To, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = "Report generation failed" });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating Paystack payment report");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("compliance/validate/{transactionId}")]
    public async Task<IActionResult> ValidateCompliance(string transactionId, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Validating Paystack compliance: {TransactionId}", transactionId);

            var result = await _paystackService.ValidateComplianceAsync(transactionId, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message, transactionId });
            }

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating Paystack compliance: {TransactionId}", transactionId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("webhook")]
    [AllowAnonymous]
    public async Task<IActionResult> ProcessWebhook(CancellationToken ct)
    {
        try
        {
            var signature = Request.Headers["x-paystack-signature"].ToString();
            var eventType = Request.Headers["x-paystack-event"].ToString();

            using var reader = new StreamReader(Request.Body);
            var payload = await reader.ReadToEndAsync(ct);

            _logger.LogInformation("Processing Paystack webhook: {EventType}", eventType);

            var result = await _paystackService.ProcessWebhookAsync(signature, payload, eventType, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(new { message = "Webhook processed successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Paystack webhook");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }
}

public class InitializePaymentRequest
{
    public string Email { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "NGN";
    public string Reference { get; set; } = string.Empty;
}

public class ExecuteTransferRequest
{
    public string Recipient { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "NGN";
    public string Reason { get; set; } = string.Empty;
}

public class BulkTransferRequest
{
    public List<PaystackTransferRequest> Transfers { get; set; } = new();
}

public class CreateVirtualAccountRequest
{
    public string CustomerId { get; set; } = string.Empty;
    public string PreferredBank { get; set; } = string.Empty;
}

public class ReconciliationRequest
{
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}

public class ReportRequest
{
    public string ReportType { get; set; } = "";
    public DateTime? PeriodStart { get; set; }
    public DateTime? PeriodEnd { get; set; }
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}
