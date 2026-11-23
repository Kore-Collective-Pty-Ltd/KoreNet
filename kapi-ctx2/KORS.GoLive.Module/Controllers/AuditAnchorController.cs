using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace KORS.GoLive.Module.Controllers;

/// <summary>
/// Audit anchoring endpoint — inlined in kors-golive because the downstream
/// KoreAudit service has not been rebuilt with this endpoint.
/// Consumed by GoLiveReportService (Section 16) for cryptographic audit anchoring.
/// </summary>
[ApiController]
[Route("api/v1")]
[Authorize]
public class AuditAnchorController : ControllerBase
{
    private readonly ILogger<AuditAnchorController> _logger;

    private static readonly ConcurrentDictionary<string, object> AnchorStore = new();

    public AuditAnchorController(ILogger<AuditAnchorController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Anchor Report.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("anchor")]
    public IActionResult AnchorReport([FromBody] GoLiveAnchorRequest request)
    {
        _logger.LogInformation("[KOREAUDIT] Anchor request — reportType={ReportType}", request.ReportType);

        if (string.IsNullOrEmpty(request.Payload))
            return BadRequest(new { error = "Payload is required for anchoring" });

        var timestamp = DateTime.UtcNow;
        var anchorInput = $"{request.ReportType}:{request.Payload}:{request.LickSignature}:{timestamp:O}";
        var anchorHash = ComputeAnchorHash(anchorInput);

        var record = new
        {
            Hash = anchorHash,
            ReportType = request.ReportType ?? "UNKNOWN",
            PayloadHash = ComputeAnchorHash(request.Payload),
            LickSignature = request.LickSignature,
            AnchoredAt = timestamp,
            AnchorChain = $"KOREAUDIT-{anchorHash[..8]}-{timestamp:yyyyMMddHHmmss}"
        };

        AnchorStore[anchorHash] = record;

        _logger.LogInformation("[KOREAUDIT] Report anchored — hash={Hash}, chain={Chain}",
            anchorHash[..16] + "...", record.AnchorChain);

        return Ok(new { Hash = anchorHash, AnchoredAt = timestamp });
    }

    /// <summary>
    /// Get Anchor.
    /// </summary>
    /// <param name="hash">The hash parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("anchor/{hash}")]
    public IActionResult GetAnchor(string hash)
    {
        if (AnchorStore.TryGetValue(hash, out var record))
            return Ok(record);

        return NotFound(new { error = $"Anchor not found: {hash}" });
    }

    private static string ComputeAnchorHash(string data)
    {
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

public class GoLiveAnchorRequest
{
    public string? ReportType { get; set; }
    public string? Payload { get; set; }
    public string? LickSignature { get; set; }
}
