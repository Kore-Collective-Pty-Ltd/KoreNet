namespace KoreNet.Shared.Core.Abstractions;

public interface IAuditAppender
{
    Task<AuditAppendResult> AppendAsync(AuditEvent auditEvent, CancellationToken cancellationToken = default);
}

public sealed record AuditEvent
{
    public required string StreamId { get; init; }
    public required string EventType { get; init; }
    public required string Payload { get; init; }
    public required string LickSignature { get; init; }
    public required string LickKeyId { get; init; }
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;
    public string? CorrelationId { get; init; }
}

public sealed record AuditAppendResult
{
    public required string EventId { get; init; }
    public required long SequenceNumber { get; init; }
    public required string StreamHash { get; init; }
}
