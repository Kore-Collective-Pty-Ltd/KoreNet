using KoreNet.Approvals.Application.Services;
using KoreNet.Approvals.Core.Enums;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Approvals.Host.Controllers;

[ApiController]
[Route("api/v1/approvals")]
[Authorize]
public sealed class ApprovalsController : ControllerBase
{
    private readonly IApprovalsService _service;
    private readonly ILogger<ApprovalsController> _logger;
    private readonly IConfiguration _configuration;

    public ApprovalsController(IApprovalsService service, ILogger<ApprovalsController> logger, IConfiguration configuration)
    {
        _service = service;
        _logger = logger;
        _configuration = configuration;
    }

    [HttpPost]
    public async Task<IActionResult> RequestApproval([FromBody] RequestApprovalDto dto, CancellationToken ct)
    {
        var actor = ResolveActor();
        var tenantId = ResolveTenantId(dto.TenantId, dto.RequestedBy ?? actor);
        var subjectId = dto.SubjectId == Guid.Empty ? Guid.CreateVersion7() : dto.SubjectId;
        var subjectType = dto.SubjectType ?? ApprovalSubjectType.TreasurySwiftRequest;
        var payloadJson = dto.Payload is null ? null : System.Text.Json.JsonSerializer.Serialize(dto.Payload);

        var approval = await _service.RequestApprovalAsync(
            tenantId, subjectType, subjectId,
            dto.PolicyKey ?? "treasury-swift-request", dto.RequestedBy ?? actor,
            payloadJson, dto.CorrelationId, dto.ExpiresAt, actor, ct);

        var queueItem = await _service.GetQueueItemAsync(approval.Id, ct);
        return CreatedAtAction(nameof(GetQueueItem), new { id = approval.Id }, queueItem);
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

    [HttpGet("queue")]
    public async Task<IActionResult> GetQueue([FromQuery] ApprovalStatus? status, [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var results = await _service.GetQueueAsync(status, limit, ct);
        return Ok(results);
    }

    [HttpGet("queue/{id:guid}")]
    public async Task<IActionResult> GetQueueItem(Guid id, CancellationToken ct)
    {
        var approval = await _service.GetQueueItemAsync(id, ct);
        return approval is null ? NotFound() : Ok(approval);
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
        var actor = ResolveActor();
        await _service.ApproveAsync(id, dto.ActorName ?? actor, actor, dto.Reason, ct);
        var queueItem = await _service.GetQueueItemAsync(id, ct);
        return Ok(queueItem);
    }

    [HttpPost("{id:guid}/reject")]
    public async Task<IActionResult> Reject(Guid id, [FromBody] ApprovalActionDto? dto, CancellationToken ct)
    {
        var actor = ResolveActor();
        await _service.RejectAsync(id, dto?.ActorName ?? actor, dto?.Reason, ct);
        var queueItem = await _service.GetQueueItemAsync(id, ct);
        return Ok(queueItem);
    }

    [HttpPost("{id:guid}/cancel")]
    public async Task<IActionResult> Cancel(Guid id, CancellationToken ct)
    {
        var actor = ResolveActor();
        await _service.CancelAsync(id, actor, ct);
        var queueItem = await _service.GetQueueItemAsync(id, ct);
        return Ok(queueItem);
    }

    private string ResolveActor() =>
        User.Identity?.Name
        ?? User.FindFirst("preferred_username")?.Value
        ?? User.FindFirst("unique_name")?.Value
        ?? User.FindFirst("email")?.Value
        ?? User.FindFirst("sub")?.Value
        ?? User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value
        ?? "api";

    private Guid ResolveTenantId(Guid? providedTenantId, string seed)
    {
        if (providedTenantId.HasValue && providedTenantId.Value != Guid.Empty)
        {
            return providedTenantId.Value;
        }

        var configured = _configuration["Approvals:DefaultTenantId"];
        if (!string.IsNullOrWhiteSpace(configured) && Guid.TryParse(configured, out var configuredTenantId) && configuredTenantId != Guid.Empty)
        {
            return configuredTenantId;
        }

        using var md5 = MD5.Create();
        var hash = md5.ComputeHash(Encoding.UTF8.GetBytes($"korenet-approvals:{seed}"));
        return new Guid(hash);
    }
}

public sealed class RequestApprovalDto
{
    public Guid? TenantId { get; set; }
    public ApprovalSubjectType? SubjectType { get; set; }
    public Guid SubjectId { get; set; }
    public string? PolicyKey { get; set; }
    public string? RequestedBy { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public string? CorrelationId { get; set; }
    public RequestPayloadDto? Payload { get; set; }
}

public sealed class RequestPayloadDto
{
    public string? RequestId { get; set; }
    public string? RequestMode { get; set; }
    public string? SourceName { get; set; }
    public string? DestinationBic { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public string? Amount { get; set; }
    public string? Currency { get; set; }
    public string? ComplianceSummary { get; set; }
    public string[]? Blockers { get; set; }
}

public sealed class ApprovalActionDto
{
    public string? ActorName { get; set; }
    public string? Reason { get; set; }
}
