using System.Text;
using System.Security.Cryptography;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/fnb/iso20022")]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public class FnbIso20022Controller : ControllerBase
{
    private readonly IFnbIso20022OrchestrationService _orchestration;
    private readonly IFnbIso20022AckStore _ackStore;
    private readonly ILogger<FnbIso20022Controller> _logger;
    private readonly IConfiguration _configuration;

    public FnbIso20022Controller(
        IFnbIso20022OrchestrationService orchestration,
        IFnbIso20022AckStore ackStore,
        ILogger<FnbIso20022Controller> logger,
        IConfiguration configuration)
    {
        _orchestration = orchestration;
        _ackStore = ackStore;
        _logger = logger;
        _configuration = configuration;
    }
    [HttpPost("initiate")]
    public async Task<IActionResult> Initiate([FromBody] FnbIso20022InitiationRequest request, CancellationToken ct)
    {
        var result = await _orchestration.SubmitPain001Async(request, ct);
        if (!result.Success)
        {
            return StatusCode(502, result);
        }
        return Ok(result);
    }
    [HttpPost("4one7/dispatch")]
    public async Task<IActionResult> DispatchFourOne7([FromBody] FourOne7FnbDispatchRequest request, CancellationToken ct)
    {
        var enabled = Environment.GetEnvironmentVariable("FNB_ISO20022_LIVE")
            ?? _configuration["FnbApi:Iso20022Live"];
        if (!IsEnabled(enabled))
        {
            return BadRequest(new
            {
                error = "FNB ISO20022 live dispatch disabled. Set FNB_ISO20022_LIVE=1 or FnbApi:Iso20022Live=true.",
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
    [HttpGet("acks/{uetr}")]
    public IActionResult GetAcks(string uetr)
    {
        if (!_ackStore.TryGet(uetr, out var state) || state == null)
        {
            return NotFound(new { uetr, status = "not_found" });
        }
        return Ok(state);
    }
    [HttpPost("inbound/pain002")]
    [AllowAnonymous]
    public async Task<IActionResult> InboundPain002([FromBody] FnbIso20022InboundAckRequest request, CancellationToken ct)
    {
        if (!ValidateInboundWebhook())
        {
            return Unauthorized(new { error = "Invalid FNB webhook signature" });
        }

        request.MessageType = string.IsNullOrWhiteSpace(request.MessageType) ? "pain.002.001.10" : request.MessageType;
        request.Source = "FNB_WEBHOOK";
        _ackStore.UpsertAck(request);
        await _orchestration.ResolveReservationAsync(request.Uetr, ct);
        _logger.LogInformation("FNB pain.002 received UETR={Uetr} status={Status}", request.Uetr, request.GroupStatus);
        return Ok(new { accepted = true, uetr = request.Uetr, messageType = request.MessageType });
    }
    [HttpPost("inbound/pacs002")]
    [AllowAnonymous]
    public async Task<IActionResult> InboundPacs002([FromBody] FnbIso20022InboundAckRequest request, CancellationToken ct)
    {
        if (!ValidateInboundWebhook())
        {
            return Unauthorized(new { error = "Invalid FNB webhook signature" });
        }

        request.MessageType = string.IsNullOrWhiteSpace(request.MessageType) ? "pacs.002.001.10" : request.MessageType;
        request.Source = "FNB_WEBHOOK";
        _ackStore.UpsertAck(request);
        await _orchestration.ResolveReservationAsync(request.Uetr, ct);
        _logger.LogInformation("FNB pacs.002 received UETR={Uetr} status={Status}", request.Uetr, request.GroupStatus);
        return Ok(new { accepted = true, uetr = request.Uetr, messageType = request.MessageType });
    }

    private bool ValidateInboundWebhook()
    {
        var expected = Environment.GetEnvironmentVariable("FNB_WEBHOOK_SECRET")
            ?? _configuration["FnbApi:WebhookSecret"];
        if (string.IsNullOrWhiteSpace(expected))
        {
            // Fail closed: these endpoints are anonymous, so an unset secret would let any
            // caller inject a bank acknowledgement for an arbitrary UETR.
            _logger.LogError(
                "HIGH FNB inbound webhook rejected: FNB_WEBHOOK_SECRET is not configured "
                + "errorTopic={ErrorTopic}", "korenet-settlement-errors");
            return false;
        }

        var provided = Request.Headers["X-FNB-Webhook-Secret"].FirstOrDefault();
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
