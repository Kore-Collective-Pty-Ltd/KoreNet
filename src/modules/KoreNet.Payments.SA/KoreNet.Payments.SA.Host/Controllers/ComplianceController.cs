using KoreNet.Compliance.SA.Application.Services;
using KoreNet.Compliance.SA.Core.Enums;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("compliance")]
public sealed class ComplianceController : ControllerBase
{
    private readonly IComplianceClassificationService _complianceSvc;

    public ComplianceController(IComplianceClassificationService complianceSvc)
    {
        _complianceSvc = complianceSvc;
    }

    [HttpPost("holds/classify")]
    public async Task<IActionResult> ClassifyHold([FromBody] ClassifyHoldRequest request, CancellationToken ct)
    {
        var result = await _complianceSvc.ClassifyHoldAsync(
            request.TenantId, request.TransactionId, request.AccountHash,
            request.FlagType, request.Source, request.LawfulBasis,
            request.Owner, request.SlaMinutes, request.EvidenceJson ?? "{}",
            request.Actor ?? "system", ct);
        return Ok(new { result.Id, FlagType = result.FlagType.ToString(), Status = result.Status.ToString() });
    }

    [HttpGet("holds/search")]
    public async Task<IActionResult> SearchHolds(
        [FromQuery] ComplianceFlagType? flagType,
        [FromQuery] ComplianceFlagStatus? status,
        [FromQuery] int limit = 50,
        CancellationToken ct = default)
    {
        var results = await _complianceSvc.SearchHoldsAsync(flagType, status, limit, ct);
        return Ok(new { count = results.Count, holds = results });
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
    public string? Actor { get; init; }
}
