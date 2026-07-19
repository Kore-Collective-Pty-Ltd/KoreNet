using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

/// <summary>
/// Authenticated inbound channel for GENUINE bank financial messages
/// (SWIFT MT and ISO 20022 MX). The raw request body is HMAC-SHA256 verified
/// (X-Signature-SHA256) against a configured shared secret, then captured
/// verbatim by <see cref="IFinancialMessageIngestor"/>. This endpoint never
/// fabricates a confirmation - it only persists what an authenticated sender
/// (a bank / sponsor gateway) actually delivers, and the ingestor extracts
/// only metadata literally present in the message.
/// </summary>
[ApiController]
[Route("api/v1/sentinel/inbound")]
public class InboundBankMessageController : ControllerBase
{
    private readonly IFinancialMessageIngestor _ingestor;
    private readonly IInboundBankMessageAuthenticator _authenticator;
    private readonly ILogger<InboundBankMessageController> _logger;
    private const int MaxContentLength = 16 * 1024 * 1024; // 16MB

    public InboundBankMessageController(
        IFinancialMessageIngestor ingestor,
        IInboundBankMessageAuthenticator authenticator,
        ILogger<InboundBankMessageController> logger)
    {
        _ingestor = ingestor;
        _authenticator = authenticator;
        _logger = logger;
    }

    /// <summary>
    /// Capture an authenticated inbound bank message.
    /// </summary>
    /// <param name="format">Message format (e.g. mt910, camt.054, pacs.002). May also be supplied via the X-Message-Format header.</param>
    /// <response code="200">Captured.</response>
    /// <response code="400">Empty body.</response>
    /// <response code="401">Missing or invalid signature.</response>
    /// <response code="413">Payload too large.</response>
    /// <response code="500">Ingestion failure.</response>
    [HttpPost("message")]
    public async Task<IActionResult> IngestInbound([FromQuery] string? format)
    {
        if (Request.ContentLength > MaxContentLength)
            return StatusCode(413, new { error = "Payload too large" });

        Request.EnableBuffering();
        Request.Body.Position = 0;
        using var reader = new StreamReader(Request.Body, leaveOpen: true);
        var body = await reader.ReadToEndAsync();
        Request.Body.Position = 0;

        var signature = Request.Headers["X-Signature-SHA256"].FirstOrDefault();
        if (!_authenticator.Verify(body, signature))
            return Unauthorized(new { error = "Invalid or missing signature" });

        if (string.IsNullOrWhiteSpace(body))
            return BadRequest(new { error = "Empty message body" });

        var messageFormat = format
            ?? Request.Headers["X-Message-Format"].FirstOrDefault()
            ?? "UNKNOWN";

        try
        {
            var koreId = await _ingestor.IngestMessage(body, messageFormat);
            _logger.LogInformation(
                "Inbound bank message captured: {KoreId} (format={Format})", koreId, messageFormat);
            return Ok(new { koreId, status = "INGESTED", format = messageFormat });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Inbound bank message ingestion failed");
            return StatusCode(500, new { error = "Inbound ingestion failed" });
        }
    }

    /// <summary>
    /// Channel health/config probe. Does not reveal the signing secret.
    /// </summary>
    /// <response code="200">Channel status.</response>
    [HttpGet("health")]
    public IActionResult Health()
        => Ok(new { channel = "sentinel-inbound-bank-message", authConfigured = _authenticator.IsConfigured });
}
