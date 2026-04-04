using KoreNet.Approvals.Application.Services;
using KoreNet.Approvals.Core.Enums;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Approvals.Host.Controllers;

[ApiController]
[Route("api/v1/approvals")]
[Authorize]
public sealed class ApprovalsController : ControllerBase
{
    private readonly IApprovalsService _service;
    private readonly ILogger<ApprovalsController> _logger;

    public ApprovalsController(IApprovalsService service, ILogger<ApprovalsController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost]
    public async Task<IActionResult> RequestApproval([FromBody] RequestApprovalDto dto, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var approval = await _service.RequestApprovalAsync(
            dto.TenantId, dto.SubjectType, dto.SubjectId,
            dto.PolicyKey, dto.RequestedBy, dto.ExpiresAt, actor, ct);
        return CreatedAtAction(nameof(GetById), new { id = approval.Id }, approval);
    }

    [HttpGet("{id:guid}")]
    public async Task<IActionResult> GetById(Guid id, CancellationToken ct)
    {
        var approval = await _service.GetByIdAsync(id, ct);
        return approval is null ? NotFound() : Ok(approval);
    }

    [HttpGet("pending")]
    public async Task<IActionResult> GetPending([FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var results = await _service.GetPendingAsync(limit, ct);
        return Ok(results);
    }

    [HttpGet("by-subject")]
    public async Task<IActionResult> GetBySubject(
        [FromQuery] ApprovalSubjectType subjectType,
        [FromQuery] Guid subjectId,
        CancellationToken ct)
    {
        var results = await _service.GetBySubjectAsync(subjectType, subjectId, ct);
        return Ok(results);
    }

    [HttpPost("{id:guid}/approve")]
    public async Task<IActionResult> Approve(Guid id, [FromBody] ApprovalActionDto dto, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var approval = await _service.ApproveAsync(id, dto.ActorName, actor, ct);
        return Ok(approval);
    }

    [HttpPost("{id:guid}/reject")]
    public async Task<IActionResult> Reject(Guid id, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var approval = await _service.RejectAsync(id, actor, ct);
        return Ok(approval);
    }

    [HttpPost("{id:guid}/cancel")]
    public async Task<IActionResult> Cancel(Guid id, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var approval = await _service.CancelAsync(id, actor, ct);
        return Ok(approval);
    }
}

public sealed record RequestApprovalDto(
    Guid TenantId,
    ApprovalSubjectType SubjectType,
    Guid SubjectId,
    string PolicyKey,
    string RequestedBy,
    DateTime? ExpiresAt);

public sealed record ApprovalActionDto(string ActorName);
