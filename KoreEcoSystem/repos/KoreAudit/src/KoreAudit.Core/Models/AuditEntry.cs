namespace KoreAudit.Core.Models;

public sealed record AuditEntry
{
    public required string EventId { get; init; }
    public required string StreamId { get; init; }
    public required string EventType { get; init; }
    public required string Payload { get; init; }
    public required string PayloadHash { get; init; }
    public required string LickSignature { get; init; }
    public required string LickKeyId { get; init; }
    public required long SequenceNumber { get; init; }
    public required string PreviousHash { get; init; }
    public required string EntryHash { get; init; }
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;
    public string? CorrelationId { get; init; }
}

public sealed record MerkleNode
{
    public required string Hash { get; init; }
    public required string WindowId { get; init; }
    public required DateTimeOffset WindowStart { get; init; }
    public required DateTimeOffset WindowEnd { get; init; }
    public required int EntryCount { get; init; }
    public required string RootHash { get; init; }
}

public sealed record AnchorStatus
{
    public required string LastAnchoredWindowId { get; init; }
    public required DateTimeOffset LastAnchoredAt { get; init; }
    public required string AnchorHash { get; init; }
    public required string ChainProvider { get; init; }
    public required string Status { get; init; }
}

public sealed record AuditProof
{
    public required string EventId { get; init; }
    public required string EntryHash { get; init; }
    public required IReadOnlyList<string> MerklePath { get; init; }
    public required string MerkleRoot { get; init; }
    public required string WindowId { get; init; }
    public required bool IsValid { get; init; }
}
