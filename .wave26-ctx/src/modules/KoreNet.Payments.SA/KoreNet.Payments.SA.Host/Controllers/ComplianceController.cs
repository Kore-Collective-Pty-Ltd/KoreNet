using KoreNet.Compliance.SA.Application.Services;
using KoreNet.Compliance.SA.Core.Enums;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("compliance")]
[Authorize]
public sealed class ComplianceController : ControllerBase
{
    private readonly IComplianceClassificationService _complianceSvc;
    private readonly ILogger<ComplianceController> _logger;

    public ComplianceController(IComplianceClassificationService complianceSvc, ILogger<ComplianceController> logger)
    {
        _complianceSvc = complianceSvc;
        _logger = logger;
    }

    /// <summary>
    /// Classify Hold.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("holds/classify")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> ClassifyHold([FromBody] ClassifyHoldRequest request, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var flag = await _complianceSvc.ClassifyHoldAsync(
            request.TenantId, request.TransactionId, request.AccountHash,
            request.FlagType, request.Source, request.LawfulBasis,
            request.Owner, request.SlaMinutes, request.EvidenceJson ?? "{}", actor, ct);
        return Ok(new { flag.Id, FlagType = flag.FlagType.ToString(), Status = flag.Status.ToString() });
    }

    /// <summary>
    /// Search Holds.
    /// </summary>
    /// <param name="flagType">The type classification.</param>
    /// <param name="status">The status value.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("holds/search")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> SearchHolds(
        [FromQuery] ComplianceFlagType? flagType,
        [FromQuery] ComplianceFlagStatus? status,
        [FromQuery] int limit = 50,
        CancellationToken ct = default)
    {
        limit = Math.Min(limit, 500);
        var results = await _complianceSvc.SearchHoldsAsync(flagType, status, limit, ct);
        return Ok(new { Items = results, Total = results.Count });
    }
}

public sealed record ClassifyHoldRequest
{
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public string AccountHash { get; init; } = string.Empty;
    public ComplianceFlagType FlagType { get; init; }
    public ComplianceSource Source { get; init; }
    public string? LawfulBasis { get; init; }
    public string? Owner { get; init; }
    public int? SlaMinutes { get; init; }
    public string? EvidenceJson { get; init; }
}
