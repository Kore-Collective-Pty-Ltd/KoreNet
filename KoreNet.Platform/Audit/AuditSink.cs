using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;

namespace KoreNet.Platform.Audit;

/// <summary>
/// Immutable audit record capturing every governed action. Written centrally by the
/// platform; tools never write their own audit trail.
/// </summary>
public sealed class AuditRecord
{
    public string Id { get; init; } = Guid.NewGuid().ToString("D");
    public DateTimeOffset TimestampUtc { get; init; } = DateTimeOffset.UtcNow;

    public string? User { get; init; }
    public string? Agent { get; init; }
    public string? TenantId { get; init; }

    public required string Tool { get; init; }
    public required string ToolVersion { get; init; }

    public required string CorrelationId { get; init; }
    public string? CausationId { get; init; }

    /// <summary>Redacted / summarised parameters (never raw secrets or PII).</summary>
    public string? Parameters { get; init; }

    public string? Result { get; init; }
    public double ExecutionMs { get; init; }
    public double RiskScore { get; init; }

    /// <summary>Approval status at execution time (e.g. NotRequired / Approved / Pending).</summary>
    public required string ApprovalStatus { get; init; }

    /// <summary>Governance outcome (e.g. Allow / Deny / RequiresApproval).</summary>
    public required string PolicyOutcome { get; init; }
}

/// <summary>
/// Central audit sink. Every governed action is appended here. Swap the implementation to
/// persist to Postgres / Cosmos / Elastic without touching call sites.
/// </summary>
public interface IAuditSink
{
    ValueTask WriteAsync(AuditRecord record, CancellationToken cancellationToken = default);

    IReadOnlyList<AuditRecord> Query(string? correlationId = null, string? tool = null, int limit = 100);
}

/// <summary>In-memory append-only audit sink with structured-log mirroring.</summary>
public sealed class InMemoryAuditSink : IAuditSink
{
    private readonly ILogger<InMemoryAuditSink> _logger;
    private readonly ConcurrentQueue<AuditRecord> _records = new();
    private readonly int _capacity;

    public InMemoryAuditSink(ILogger<InMemoryAuditSink> logger, int capacity = 20000)
    {
        _logger = logger;
        _capacity = capacity;
    }

    /// <inheritdoc />
    public ValueTask WriteAsync(AuditRecord record, CancellationToken cancellationToken = default)
    {
        _records.Enqueue(record);
        while (_records.Count > _capacity && _records.TryDequeue(out _)) { }

        _logger.LogInformation(
            "platform.audit tool={Tool}@{Version} outcome={PolicyOutcome} approval={ApprovalStatus} risk={RiskScore} correlationId={CorrelationId} user={User} agent={Agent}",
            record.Tool, record.ToolVersion, record.PolicyOutcome, record.ApprovalStatus,
            record.RiskScore, record.CorrelationId, record.User, record.Agent);

        return ValueTask.CompletedTask;
    }

    /// <inheritdoc />
    public IReadOnlyList<AuditRecord> Query(string? correlationId = null, string? tool = null, int limit = 100)
    {
        IEnumerable<AuditRecord> q = _records.Reverse();
        if (!string.IsNullOrWhiteSpace(correlationId))
            q = q.Where(r => r.CorrelationId == correlationId);
        if (!string.IsNullOrWhiteSpace(tool))
            q = q.Where(r => string.Equals(r.Tool, tool, StringComparison.OrdinalIgnoreCase));
        return q.Take(Math.Clamp(limit, 1, 1000)).ToList();
    }
}
