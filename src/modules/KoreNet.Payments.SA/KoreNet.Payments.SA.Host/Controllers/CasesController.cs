using KoreNet.Cases.Application.Services;
using KoreNet.Cases.Core.Enums;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("cases")]
public sealed class CasesController : ControllerBase
{
    private readonly ICaseManagementService _caseSvc;
    private readonly IEvidencePackService _evidenceSvc;

    public CasesController(ICaseManagementService caseSvc, IEvidencePackService evidenceSvc)
    {
        _caseSvc = caseSvc;
        _evidenceSvc = evidenceSvc;
    }

    [HttpPost("create")]
    public async Task<IActionResult> Create([FromBody] CreateCaseRequest request, CancellationToken ct)
    {
        var result = await _caseSvc.CreateCaseAsync(
            request.TenantId, request.CaseType, request.Severity,
            request.Owner, request.SlaDueAt, request.EvidenceJson ?? "{}",
            request.TransactionId, request.Actor ?? "system", ct);
        return Ok(new { result.Id, CaseType = result.CaseType.ToString(), Severity = result.Severity.ToString(), Status = result.Status.ToString() });
    }

    [HttpGet("{id:guid}")]
    public async Task<IActionResult> Get(Guid id, CancellationToken ct)
    {
        var result = await _caseSvc.GetCaseAsync(id, ct);
        if (result is null) return NotFound(new { message = $"Case {id} not found" });
        return Ok(result);
    }

    [HttpGet("search")]
    public async Task<IActionResult> Search(
        [FromQuery] CaseType? caseType, [FromQuery] CaseStatus? status,
        [FromQuery] CaseSeverity? severity, [FromQuery] int limit = 50,
        [FromQuery] int offset = 0, CancellationToken ct = default)
    {
        var results = await _caseSvc.SearchCasesAsync(caseType, status, severity, limit, offset, ct);
        return Ok(new { count = results.Count, cases = results });
    }

    [HttpPost("{id:guid}/evidence-pack")]
    public async Task<IActionResult> GenerateEvidencePack(Guid id, [FromBody] EvidencePackRequest request, CancellationToken ct)
    {
        var result = await _evidenceSvc.GenerateAsync(id, request.TenantId, request.Actor ?? "system", ct);
        return Ok(result);
    }

    [HttpPost("{id:guid}/escalate/bank-posting")]
    public async Task<IActionResult> EscalateBankPosting(Guid id, [FromBody] EscalateRequest request, CancellationToken ct)
    {
        await _caseSvc.EscalateBankPostingAsync(id, request.TenantId, request.Actor ?? "system", ct);
        return Ok(new { caseId = id, escalated = true });
    }
}

public sealed record CreateCaseRequest
{
    public Guid TenantId { get; init; }
    public CaseType CaseType { get; init; }
    public CaseSeverity Severity { get; init; }
    public string Owner { get; init; } = "unassigned";
    public DateTime? SlaDueAt { get; init; }
    public string? EvidenceJson { get; init; }
    public Guid? TransactionId { get; init; }
    public string? Actor { get; init; }
}

public sealed record EvidencePackRequest
{
    public Guid TenantId { get; init; }
    public string? Actor { get; init; }
}

public sealed record EscalateRequest
{
    public Guid TenantId { get; init; }
    public string? Actor { get; init; }
}
