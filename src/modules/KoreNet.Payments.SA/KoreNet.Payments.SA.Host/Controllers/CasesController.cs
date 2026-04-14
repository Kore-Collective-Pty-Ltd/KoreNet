using KoreNet.Cases.Application.Services;
using KoreNet.Cases.Core.Enums;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("cases")]
[Authorize]
public sealed class CasesController : ControllerBase
{
    private readonly ICaseManagementService _caseSvc;
    private readonly IEvidencePackService _evidenceSvc;
    private readonly ILogger<CasesController> _logger;

    public CasesController(ICaseManagementService caseSvc, IEvidencePackService evidenceSvc, ILogger<CasesController> logger)
    {
        _caseSvc = caseSvc;
        _evidenceSvc = evidenceSvc;
        _logger = logger;
    }

    /// <summary>
    /// Create.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("create")]
    [ProducesResponseType(StatusCodes.Status201Created)]
    public async Task<IActionResult> Create([FromBody] CreateCaseRequest request, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var result = await _caseSvc.CreateCaseAsync(
            request.TenantId, request.CaseType, request.Severity,
            request.Owner, request.SlaDueAt, request.EvidenceJson ?? "{}",
            request.TransactionId, actor, ct);
        return CreatedAtAction(nameof(Get), new { id = result.Id }, new { result.Id, CaseType = result.CaseType.ToString(), Severity = result.Severity.ToString(), Status = result.Status.ToString() });
    }

    /// <summary>
    /// Get.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id:guid}")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> Get(Guid id, CancellationToken ct)
    {
        var result = await _caseSvc.GetCaseAsync(id, ct);
        if (result is null) return NotFound(new { message = $"Case {id} not found" });
        return Ok(result);
    }

    /// <summary>
    /// Search.
    /// </summary>
    /// <param name="caseType">The type classification.</param>
    /// <param name="status">The status value.</param>
    /// <param name="severity">The severity parameter.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("search")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> Search(
        [FromQuery] CaseType? caseType, [FromQuery] CaseStatus? status,
        [FromQuery] CaseSeverity? severity, [FromQuery] int limit = 50,
        [FromQuery] int offset = 0, CancellationToken ct = default)
    {
        limit = Math.Min(limit, 500);
        var results = await _caseSvc.SearchCasesAsync(caseType, status, severity, limit, offset, ct);
        return Ok(new { Items = results, Total = results.Count, Limit = limit, Offset = offset });
    }

    /// <summary>
    /// Generate Evidence Pack.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id:guid}/evidence-pack")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> GenerateEvidencePack(Guid id, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var tenantClaim = User.FindFirst("tenant_id")?.Value;
        if (string.IsNullOrEmpty(tenantClaim) || !Guid.TryParse(tenantClaim, out var tenantId) || tenantId == Guid.Empty)
            return BadRequest(new { error = "Missing or invalid tenant_id claim." });
        var result = await _evidenceSvc.GenerateAsync(id, tenantId, actor, ct);
        return Ok(result);
    }

    /// <summary>
    /// Escalate Bank Posting.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id:guid}/escalate/bank-posting")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> EscalateBankPosting(Guid id, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var tenantClaim = User.FindFirst("tenant_id")?.Value;
        if (string.IsNullOrEmpty(tenantClaim) || !Guid.TryParse(tenantClaim, out var tenantId) || tenantId == Guid.Empty)
            return BadRequest(new { error = "Missing or invalid tenant_id claim." });
        await _caseSvc.EscalateBankPostingAsync(id, tenantId, actor, ct);
        return Ok(new { CaseId = id, Status = "Escalated", EscalatedAt = DateTime.UtcNow });
    }
}

public sealed record CreateCaseRequest
{
    public Guid TenantId { get; init; }
    public CaseType CaseType { get; init; }
    public CaseSeverity Severity { get; init; }
    public string Owner { get; init; } = string.Empty;
    public DateTime? SlaDueAt { get; init; }
    public string? EvidenceJson { get; init; }
    public Guid? TransactionId { get; init; }
}
