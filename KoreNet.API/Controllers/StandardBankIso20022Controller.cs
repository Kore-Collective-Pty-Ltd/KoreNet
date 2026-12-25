using System.Security.Cryptography;
using System.Text;
using System.Xml;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.StandardBank;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/standardbank/iso20022")]
[Authorize]
public class StandardBankIso20022Controller : ControllerBase
{
    private readonly IStandardBankIso20022OrchestrationService _orchestration;
    private readonly IStandardBankIso20022AckStore _ackStore;
    private readonly IStandardBankBankAckPersister _ackPersister;
    private readonly IStandardBankAckEvidenceIntake _evidence;
    private readonly IStandardBankAckPcfPublisher _pcf;
    private readonly ILogger<StandardBankIso20022Controller> _logger;
    private readonly IConfiguration _configuration;

    public StandardBankIso20022Controller(
        IStandardBankIso20022OrchestrationService orchestration,
        IStandardBankIso20022AckStore ackStore,
        IStandardBankBankAckPersister ackPersister,
        IStandardBankAckEvidenceIntake evidence,
        IStandardBankAckPcfPublisher pcf,
        ILogger<StandardBankIso20022Controller> logger,
        IConfiguration configuration)
    {
        _orchestration = orchestration;
        _ackStore = ackStore;
        _ackPersister = ackPersister;
        _evidence = evidence;
        _pcf = pcf;
        _logger = logger;
        _configuration = configuration;
    }

    [HttpPost("initiate")]
    public async Task<IActionResult> Initiate([FromBody] StandardBankIso20022InitiationRequest request, CancellationToken ct)
    {
        var result = await _orchestration.SubmitPain001Async(request, ct);
        if (!result.Success)
        {
            return StatusCode(502, result);
        }
        return Ok(result);
    }

    [HttpPost("4one7/dispatch")]
    public async Task<IActionResult> DispatchFourOne7([FromBody] FourOne7StandardBankDispatchRequest request, CancellationToken ct)
    {
        var enabled = Environment.GetEnvironmentVariable("STANDARD_BANK_ISO20022_LIVE")
            ?? _configuration["StandardBankApi:Iso20022Live"];
        if (!IsEnabled(enabled))
        {
            return BadRequest(new
            {
                error = "Standard Bank ISO20022 live dispatch disabled. Set STANDARD_BANK_ISO20022_LIVE=1 or StandardBankApi:Iso20022Live=true.",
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
        [FromBody] StandardBankH2HLiquidityBatchRequest request,
        CancellationToken ct)
    {
        var enabled = Environment.GetEnvironmentVariable("STANDARD_BANK_ISO20022_LIVE")
            ?? _configuration["StandardBankApi:Iso20022Live"];
        if (!IsEnabled(enabled))
        {
            return BadRequest(new
            {
                error = "Standard Bank H2H live dispatch disabled. Set STANDARD_BANK_ISO20022_LIVE=1.",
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
        // status from Standard Bank by UETR, which also persists it. Never in-memory-only.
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
        [FromBody] StandardBankIso20022InboundAckRequest request,
        CancellationToken ct)
    {
        if (!await ValidateInboundWebhookAsync())
        {
            return Unauthorized(new { error = "Invalid Standard Bank webhook signature" });
        }

        return await IngestAsync(request, "pain.002", ct);
    }

    [HttpPost("inbound/pacs002")]
    [AllowAnonymous]
    public async Task<IActionResult> InboundPacs002(
        [FromBody] StandardBankIso20022InboundAckRequest request,
        CancellationToken ct)
    {
        if (!await ValidateInboundWebhookAsync())
        {
            return Unauthorized(new { error = "Invalid Standard Bank webhook signature" });
        }

        return await IngestAsync(request, "pacs.002", ct);
    }

    private async Task<IActionResult> IngestAsync(StandardBankIso20022InboundAckRequest request,
        string family, CancellationToken ct)
    {
        request.MessageType = string.IsNullOrWhiteSpace(request.MessageType)
            ? family + ".001.10" : request.MessageType;
        if (!request.MessageType.StartsWith(family + ".", StringComparison.OrdinalIgnoreCase))
            return BadRequest(new { error = "ACK message family does not match endpoint" });
        request.Source = "STANDARD_BANK_WEBHOOK";
        BankAckIntakeResult evidence;
        try
        {
            evidence = await _evidence.RecordAsync(request, family, ct);
        }
        catch (Exception ex) when (ex is ArgumentException or XmlException)
        {
            return BadRequest(new { error = "Invalid ACK XML or correlation" });
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogError(ex, "Standard Bank ACK evidence storage unavailable");
            return StatusCode(503, new { error = "ACK evidence storage unavailable" });
        }

        var persistence = await _ackPersister.PersistAsync(request, ct);
        if (persistence is BankAckPersistOutcome.Failed or BankAckPersistOutcome.NotConfigured)
            return StatusCode(503, new { accepted = false, evidenceHash = evidence.Hash, persistence = persistence.ToString() });
        if (persistence == BankAckPersistOutcome.UnmatchedPayment)
            return Accepted(new { accepted = true, correlated = false, evidenceHash = evidence.Hash });

        try
        {
            await _pcf.PublishAsync(request, family, evidence, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogError(ex, "Standard Bank ACK PCF projection unavailable hash={Hash}", evidence.Hash);
            return StatusCode(503, new { accepted = false, evidenceHash = evidence.Hash, error = "PCF projection unavailable" });
        }
        _logger.LogInformation(
            "Standard Bank ACK retained and projected UETR={Uetr} type={Type} status={Status} hash={Hash} persistence={Persistence}",
            request.Uetr, request.MessageType, request.TransactionStatus ?? request.GroupStatus, evidence.Hash, persistence);
        return Ok(new { accepted = true, correlated = true, evidenceHash = evidence.Hash, persistence = persistence.ToString() });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this, "StandardBankIso20022");

    private async Task<bool> ValidateInboundWebhookAsync()
    {
        // Standard Bank's outbound H2H webhook sends X-StandardBank-Webhook-Secret
        // as the SHA-256 digest of the raw request payload (hex, optionally
        // prefixed "sha256=", or base64). Recompute over the exact bytes and
        // compare in constant time. A configured shared secret remains accepted
        // as a fallback for legacy senders.
        var provided = Request.Headers["X-StandardBank-Webhook-Secret"].FirstOrDefault();
        if (string.IsNullOrEmpty(provided))
        {
            return false;
        }

        Request.EnableBuffering();
        Request.Body.Position = 0;
        using var buffer = new MemoryStream();
        await Request.Body.CopyToAsync(buffer);
        Request.Body.Position = 0;
        var computed = Convert.ToHexString(SHA256.HashData(buffer.ToArray())).ToLowerInvariant();

        var normalized = provided.Trim();
        if (normalized.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase))
            normalized = normalized["sha256=".Length..];
        if (!System.Text.RegularExpressions.Regex.IsMatch(normalized, "^[0-9a-fA-F]{64}$"))
        {
            try
            {
                normalized = Convert.ToHexString(Convert.FromBase64String(normalized)).ToLowerInvariant();
            }
            catch (FormatException) { /* leave as-is */ }
        }
        if (normalized.Length == 64
            && CryptographicOperations.FixedTimeEquals(
                Encoding.ASCII.GetBytes(computed), Encoding.ASCII.GetBytes(normalized.ToLowerInvariant())))
            return true;

        var expected = Environment.GetEnvironmentVariable("STANDARD_BANK_WEBHOOK_SECRET")
            ?? _configuration["StandardBankApi:WebhookSecret"];
        if (string.IsNullOrWhiteSpace(expected))
        {
            _logger.LogWarning(
                "Standard Bank inbound webhook rejected: payload-hash mismatch and STANDARD_BANK_WEBHOOK_SECRET is not configured "
                + "errorTopic={ErrorTopic}", "korenet-settlement-errors");
            return false;
        }
        return CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(provided),
            Encoding.UTF8.GetBytes(expected));
    }

    private static bool IsEnabled(string? raw) =>
        raw is "1" or "true" or "TRUE" or "yes" or "on";
}
