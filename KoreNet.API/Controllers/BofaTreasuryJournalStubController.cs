using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Text.Json;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers;

/// <summary>
/// BoFA treasury journal-entry / transfer-execute endpoints.
///
/// FAIL-GATED: this endpoint group previously returned hardcoded "EXECUTED"
/// settlement results when the production bank connector / treasury rails were
/// unavailable. Fabricating a successful payment/settlement violates KoreNet
/// doctrine (a response must never assert money moved when nothing happened).
///
/// It now fails CLOSED: no real BoFA treasury connector is wired into this
/// deployment, so every call returns HTTP 503 and routes a structured error to
/// the <c>korenet-payment-errors</c> Service Bus topic. When a concrete
/// treasury connector is registered, delegate to it here instead of failing.
/// </summary>
[ApiController]
[AllowAnonymous]
public class BofaTreasuryJournalStubController : ControllerBase
{
    private const string PaymentErrorTopic = "korenet-payment-errors";

    private readonly ILogger<BofaTreasuryJournalStubController> _logger;

    public BofaTreasuryJournalStubController(ILogger<BofaTreasuryJournalStubController> logger)
    {
        _logger = logger;
    }

    [HttpPost("/api/v1/treasury/journal-entry")]
    [HttpPost("/api/v1/bofa/journal-entry")]
    public Task<IActionResult> PostJournalEntry([FromBody] JsonElement body, CancellationToken ct)
        => FailClosedAsync(body, "treasury.journal-entry", ct);

    [HttpPost("/api/treasury/journal/log")]
    public Task<IActionResult> PostJournalLog([FromBody] JsonElement body, CancellationToken ct)
        => FailClosedAsync(body, "treasury.journal.log", ct);

    [HttpPost("/api/v1/transfers/execute")]
    public Task<IActionResult> PostTransfersExecute([FromBody] JsonElement body, CancellationToken ct)
        => FailClosedAsync(body, "transfers.execute", ct);

    private async Task<IActionResult> FailClosedAsync(JsonElement body, string operation, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString();
        var timestamp = DateTime.UtcNow.ToString("O");

        // Echo only inbound reference fields for traceability ΓÇö never a success/EXECUTED claim.
        var context = new Dictionary<string, object?>
        {
            ["operation"] = operation,
            ["journalId"] = body.TryGetString("journalId"),
            ["transferType"] = body.TryGetString("transferType"),
            ["rail"] = body.TryGetString("rail"),
            ["amount"] = body.TryGetDecimal("amount"),
            ["currency"] = body.TryGetString("currency"),
            ["sourceAccount"] = body.TryGetString("sourceAccount"),
            ["destinationAccount"] = body.TryGetString("destinationAccount"),
            ["koreId"] = body.TryGetString("koreId"),
            ["uetr"] = body.TryGetString("uetr"),
            ["trn"] = body.TryGetString("trn"),
        };

        const string code = "TREASURY_CONNECTOR_UNAVAILABLE";
        const string message =
            "BoFA treasury connector is not wired into this deployment. Payment/journal execution is fail-closed; no settlement was performed.";

        _logger.LogCritical(
            "[FAILGATE] {Operation} rejected (no real treasury connector). correlationId={CorrelationId} severity=HIGH topic={Topic} source=mcp-korenet-api",
            operation, correlationId, PaymentErrorTopic);

        // Route the failure to the mapped Service Bus topic. Best-effort: a bus
        // outage must not turn a fail-closed response into a silent success.
        var publisher = HttpContext.RequestServices.GetService<IEventPublisher>();
        if (publisher is not null)
        {
            var errorEvent = new
            {
                correlationId,
                severity = "HIGH",
                topic = PaymentErrorTopic,
                source = "mcp-korenet-api",
                timestamp,
                error = new { code, message, category = "payment" },
                context,
            };

            try
            {
                await publisher.PublishAsync(PaymentErrorTopic, errorEvent, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "[FAILGATE] Failed to publish payment error event for {Operation}. correlationId={CorrelationId}",
                    operation, correlationId);
            }
        }
        else
        {
            _logger.LogError(
                "[FAILGATE] No IEventPublisher registered; payment error for {Operation} not routed to {Topic}. correlationId={CorrelationId}",
                operation, PaymentErrorTopic, correlationId);
        }

        var responseBody = new Dictionary<string, object?>
        {
            ["success"] = false,
            ["status"] = "REJECTED_FAILGATE",
            ["httpStatus"] = StatusCodes.Status503ServiceUnavailable,
            ["correlationId"] = correlationId,
            ["timestamp"] = timestamp,
            ["error"] = new Dictionary<string, object?>
            {
                ["code"] = code,
                ["message"] = message,
                ["category"] = "payment",
            },
            ["context"] = context,
        };

        return StatusCode(StatusCodes.Status503ServiceUnavailable, responseBody);
    }
}
