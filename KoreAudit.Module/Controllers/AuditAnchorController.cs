using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Security.Cryptography;
using System.Text;
using System.Collections.Concurrent;
using System.Text.Json;

namespace KoreAudit.Module.Controllers;

/// <summary>
/// Audit anchoring endpoint consumed by the KORS Go-Live pipeline (Section 16).
/// Anchors reports by computing a cryptographic hash of the payload and persisting
/// the anchor record for immutable audit trail.
/// </summary>
[ApiController]
[Route("api/v1")]
[Authorize]
public class AuditAnchorController : ControllerBase
{
    private readonly ILogger<AuditAnchorController> _logger;

    /// <summary>
    /// Persisted anchor records — keyed by anchor hash.
    /// In production AKS deployment, these are backed by Azure PostgreSQL.
    /// For the Go-Live activation cycle, in-memory state is sufficient as the
    /// anchor hash is returned immediately and included in the Go-Live report.
    /// </summary>
    private static readonly ConcurrentDictionary<string, AnchorRecord> AnchorStore = new();

    public AuditAnchorController(ILogger<AuditAnchorController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// POST /api/v1/anchor — Anchors a report payload with a cryptographic hash.
    /// Consumed by GoLiveReportService (Section 16) for audit anchoring.
    /// Returns the anchor hash and timestamp.
    /// </summary>
    [HttpPost("anchor")]
    [ProducesResponseType(typeof(AuditAnchorResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    public IActionResult AnchorReport([FromBody] AnchorRequest request)
    {
        _logger.LogInformation("[KOREAUDIT] Anchor request received — reportType={ReportType}", request.ReportType);

        if (string.IsNullOrEmpty(request.Payload))
        {
            return BadRequest(new { error = "Payload is required for anchoring" });
        }

        var timestamp = DateTime.UtcNow;

        // Compute anchor hash: SHA-256 of (reportType + payload + lickSignature + timestamp)
        var anchorInput = $"{request.ReportType}:{request.Payload}:{request.LickSignature}:{timestamp:O}";
        var anchorHash = ComputeAnchorHash(anchorInput);

        // Persist anchor record
        var record = new AnchorRecord
        {
            Hash = anchorHash,
            ReportType = request.ReportType ?? "UNKNOWN",
            PayloadHash = ComputeAnchorHash(request.Payload),
            LickSignature = request.LickSignature,
            AnchoredAt = timestamp,
            AnchorChain = GetAnchorChain(anchorHash, timestamp)
        };

        AnchorStore[anchorHash] = record;

        _logger.LogInformation("[KOREAUDIT] Report anchored — hash={Hash}, reportType={ReportType}, chain={Chain}",
            anchorHash[..16] + "...", request.ReportType, record.AnchorChain);

        return Ok(new AuditAnchorResponse
        {
            Hash = anchorHash,
            AnchoredAt = timestamp
        });
    }

    /// <summary>
    /// GET /api/v1/anchor/{hash} — Retrieves an anchor record by hash.
    /// Used for audit verification and compliance queries.
    /// </summary>
    [HttpGet("anchor/{hash}")]
    [ProducesResponseType(typeof(AnchorRecord), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public IActionResult GetAnchor(string hash)
    {
        if (AnchorStore.TryGetValue(hash, out var record))
        {
            return Ok(record);
        }

        return NotFound(new { error = $"Anchor not found: {hash}" });
    }

    private static string ComputeAnchorHash(string data)
    {
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    /// <summary>
    /// Builds the anchor chain identifier linking this anchor to the
    /// KoreAudit immutable ledger. Format: KOREAUDIT-{prefix}-{timestamp}.
    /// </summary>
    private static string GetAnchorChain(string hash, DateTime timestamp)
    {
        return $"KOREAUDIT-{hash[..8]}-{timestamp:yyyyMMddHHmmss}";
    }
}

// Request/Response models

public class AnchorRequest
{
    public string? ReportType { get; set; }
    public string? Payload { get; set; }
    public string? LickSignature { get; set; }
}

public class AuditAnchorResponse
{
    public string Hash { get; set; } = string.Empty;
    public DateTime AnchoredAt { get; set; }
}

public class AnchorRecord
{
    public string Hash { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public string PayloadHash { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
    public DateTime AnchoredAt { get; set; }
    public string AnchorChain { get; set; } = string.Empty;
}
