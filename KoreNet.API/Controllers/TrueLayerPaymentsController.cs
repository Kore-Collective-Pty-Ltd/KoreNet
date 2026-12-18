using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Read-only HTTP surface for TrueLayer payments.
/// </summary>
/// <remarks>
/// Deliberately exposes status lookup ONLY. There is no POST initiate action here:
/// <see cref="ITrueLayerPaymentService.CreatePaymentAsync"/> requires a
/// <see cref="KoreNet.API.Models.TrueLayer.TrueLayerPaymentAuthorization"/> issued by the
/// approval gate, and initiation runs solely through
/// <c>RB-TRUELAYER-PAYMENT-INITIATE-001</c> (confirmation phrase + PNR preflight).
/// Adding an HTTP initiate action would create an ungated money-movement path, which is
/// precisely what that design prevents.
/// </remarks>
[ApiController]
[Route("api/v1/truelayer")]
public sealed class TrueLayerPaymentsController : ControllerBase
{
    private readonly ITrueLayerPaymentService _payments;
    private readonly ILogger<TrueLayerPaymentsController> _logger;

    public TrueLayerPaymentsController(
        ITrueLayerPaymentService payments,
        ILogger<TrueLayerPaymentsController> logger)
    {
        _payments = payments;
        _logger = logger;
    }

    /// <summary>Fetches a payment's status from TrueLayer. READ-ONLY.</summary>
    [HttpGet("payments/{paymentId}")]
    [Authorize]
    public async Task<IActionResult> GetPayment(
        string paymentId,
        [FromHeader(Name = "x-correlation-id")] string? correlationId,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(paymentId))
        {
            return BadRequest(new { status = "invalid_request", reason = "paymentId is required" });
        }

        var corrId = string.IsNullOrWhiteSpace(correlationId) ? Guid.NewGuid().ToString() : correlationId;

        try
        {
            var result = await _payments.GetPaymentAsync(paymentId, corrId, ct);
            return Ok(new
            {
                status = "success",
                source = "TrueLayer",
                correlationId = result.CorrelationId,
                paymentId = result.PaymentId,
                paymentStatus = result.Status,
                receivedAtUtc = result.ReceivedAtUtc
            });
        }
        catch (Exception ex)
        {
            // Fail closed: never report a payment state that TrueLayer did not confirm.
            _logger.LogError(ex, "TrueLayer payment lookup failed. PaymentId: {PaymentId}, CorrelationId: {CorrelationId}", paymentId, corrId);
            return StatusCode(503, new
            {
                status = "unavailable",
                source = "TrueLayer",
                reason = "truelayer_lookup_failed",
                correlationId = corrId
            });
        }
    }

    /// <summary>
    /// Reports whether the TrueLayer transmit path is configured, without initiating
    /// anything. Intended for readiness checks and the go-live evidence pack.
    /// </summary>
    [HttpGet("readiness")]
    [Authorize]
    public IActionResult GetReadiness([FromServices] TrueLayerRequestSigner signer)
    {
        var signingConfigured = signer.IsConfigured;
        return Ok(new
        {
            status = signingConfigured ? "ready" : "not_ready",
            source = "TrueLayer",
            signingConfigured,
            initiationSurface = "runbook_only",
            initiationRunbookId = "RB-TRUELAYER-PAYMENT-INITIATE-001",
            note = "Payment initiation is not exposed over HTTP. It requires the runbook "
                 + "confirmation phrase plus PNR preflight.",
            timestamp = DateTime.UtcNow
        });
    }
}
