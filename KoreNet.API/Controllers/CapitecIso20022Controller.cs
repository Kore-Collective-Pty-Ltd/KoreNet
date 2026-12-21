using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.Capitec;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/capitec/iso20022")]
[Authorize]
public class CapitecIso20022Controller : ControllerBase
{
    private readonly ICapitecIso20022OrchestrationService _orchestration;
    private readonly ICapitecIso20022AckStore _ackStore;
    private readonly ICapitecBankAckPersister _ackPersister;
    private readonly ILogger<CapitecIso20022Controller> _logger;
    private readonly IConfiguration _configuration;

    public CapitecIso20022Controller(
        ICapitecIso20022OrchestrationService orchestration,
        ICapitecIso20022AckStore ackStore,
        ICapitecBankAckPersister ackPersister,
        ILogger<CapitecIso20022Controller> logger,
        IConfiguration configuration)
    {
        _orchestration = orchestration;
        _ackStore = ackStore;
        _ackPersister = ackPersister;
        _logger = logger;
        _configuration = configuration;
    }

    [HttpPost("initiate")]
    public async Task<IActionResult> Initiate([FromBody] CapitecIso20022InitiationRequest request, CancellationToken ct)
    {
        var result = await _orchestration.SubmitPain001Async(request, ct);
        if (!result.Success)
        {
            return StatusCode(502, result);
        }
        return Ok(result);
    }

    [HttpPost("4one7/dispatch")]
    public async Task<IActionResult> DispatchFourOne7([FromBody] FourOne7CapitecDispatchRequest request, CancellationToken ct)
    {
        var enabled = Environment.GetEnvironmentVariable("CAPITEC_ISO20022_LIVE")
            ?? _configuration["CapitecApi:Iso20022Live"];
        if (!IsEnabled(enabled))
        {
            return BadRequest(new
            {
                error = "Capitec ISO20022 live dispatch disabled. Set CAPITEC_ISO20022_LIVE=1 or CapitecApi:Iso20022Live=true.",
                runbook_id = request.RunbookId
            });
        }

        var result = await _orchestration.DispatchFourOne7Async(request, ct);
        if (!result.Success)
        {
            return StatusCode(result.Transmitted ? 502 : 400, result);
        }
        return Ok(result);
    }

    [HttpPost("h2h/liquidity-batch")]
    public async Task<IActionResult> DispatchLiquidityBatch(
        [FromBody] CapitecH2HLiquidityBatchRequest request,
        CancellationToken ct)
    {
        var enabled = Environment.GetEnvironmentVariable("CAPITEC_ISO20022_LIVE")
            ?? _configuration["CapitecApi:Iso20022Live"];
        if (!IsEnabled(enabled))
        {
            return BadRequest(new
            {
                error = "Capitec H2H live dispatch disabled. Set CAPITEC_ISO20022_LIVE=1.",
                runbook_id = request.RunbookId
            });
        }

        var result = await _orchestration.DispatchLiquidityBatchAsync(request, ct);
        if (!result.Success)
        {
            return StatusCode(result.CompletedLegs > 0 ? 502 : 400, result);
        }
        return Ok(result);
    }

    [HttpGet("acks/{uetr}")]
    public async Task<IActionResult> GetAcks(string uetr, CancellationToken ct)
    {
        if (_ackStore.TryGet(uetr, out var state) && state != null)
        {
            return Ok(state);
        }

        // Cache miss (restart / different replica / earlier payment): pull the authoritative
        // status from Capitec by UETR, which also persists it. Never in-memory-only.
        var polled = await _orchestration.PollAckStateAsync(uetr, ct);
        if (polled == null)
        {
            return NotFound(new { uetr, status = "not_found" });
        }
        return Ok(polled);
    }

    [HttpGet("acks/by-koreid/{koreId}")]
    public async Task<IActionResult> GetAcksByKoreId(string koreId, CancellationToken ct)
    {
        var states = await _orchestration.PollAckStatesByKoreIdAsync(koreId, ct);
        if (states.Count == 0)
        {
            return NotFound(new { koreId, status = "no_payments_for_koreid" });
        }
        return Ok(new { koreId, uetrs = states });
    }

    [HttpPost("inbound/pain002")]
    [AllowAnonymous]
    public async Task<IActionResult> InboundPain002(
        [FromBody] CapitecIso20022InboundAckRequest request,
        CancellationToken ct)
    {
        if (!ValidateInboundWebhook())
        {
            return Unauthorized(new { error = "Invalid Capitec webhook signature" });
        }

        request.MessageType = string.IsNullOrWhiteSpace(request.MessageType) ? "pain.002.001.10" : request.MessageType;
        request.Source = "CAPITEC_WEBHOOK";
        _ackStore.UpsertAck(request);
        var persistence = await _ackPersister.PersistAsync(request, ct);
        _logger.LogInformation(
            "Capitec pain.002 received UETR={Uetr} status={Status} persistence={Persistence}",
            request.Uetr, request.GroupStatus, persistence);
        return Ok(new { accepted = true, uetr = request.Uetr, messageType = request.MessageType, persistence = persistence.ToString() });
    }

    [HttpPost("inbound/pacs002")]
    [AllowAnonymous]
    public async Task<IActionResult> InboundPacs002(
        [FromBody] CapitecIso20022InboundAckRequest request,
        CancellationToken ct)
    {
        if (!ValidateInboundWebhook())
        {
            return Unauthorized(new { error = "Invalid Capitec webhook signature" });
        }

        request.MessageType = string.IsNullOrWhiteSpace(request.MessageType) ? "pacs.002.001.10" : request.MessageType;
        request.Source = "CAPITEC_WEBHOOK";
        _ackStore.UpsertAck(request);
        var persistence = await _ackPersister.PersistAsync(request, ct);
        _logger.LogInformation(
            "Capitec pacs.002 received UETR={Uetr} status={Status} persistence={Persistence}",
            request.Uetr, request.GroupStatus, persistence);
        return Ok(new { accepted = true, uetr = request.Uetr, messageType = request.MessageType, persistence = persistence.ToString() });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this, "CapitecIso20022");

    private bool ValidateInboundWebhook()
    {
        var expected = Environment.GetEnvironmentVariable("CAPITEC_WEBHOOK_SECRET")
            ?? _configuration["CapitecApi:WebhookSecret"];
        if (string.IsNullOrWhiteSpace(expected))
        {
            // Fail closed: these endpoints are anonymous, so an unset secret would let any
            // caller inject a bank acknowledgement for an arbitrary UETR.
            _logger.LogError(
                "HIGH Capitec inbound webhook rejected: CAPITEC_WEBHOOK_SECRET is not configured "
                + "errorTopic={ErrorTopic}", "korenet-settlement-errors");
            return false;
        }

        var provided = Request.Headers["X-Capitec-Webhook-Secret"].FirstOrDefault();
        if (string.IsNullOrEmpty(provided))
        {
            return false;
        }

        return CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(provided),
            Encoding.UTF8.GetBytes(expected));
    }

    private static bool IsEnabled(string? raw) =>
        raw is "1" or "true" or "TRUE" or "yes" or "on";
}
