using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

[ApiController]
[Route("api/korenow/payments")]
public sealed class PaymentEvidenceController(
    IKoreNowPaymentEvidenceService evidence, LickRequestAuth auth) : ControllerBase
{
    [HttpGet("{paymentId}/status")]
    public async Task<IActionResult> GetStatus(string paymentId, CancellationToken ct)
    {
        var rejected = await auth.RequireAsync(Request, string.Empty, "korenow.payment.evidence");
        if (rejected != null)
            return rejected;
        var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? HttpContext.TraceIdentifier;
        Response.Headers["X-Correlation-Id"] = correlationId;
        return Ok(await evidence.GetStatusAsync(paymentId, correlationId, ct));
    }
}
