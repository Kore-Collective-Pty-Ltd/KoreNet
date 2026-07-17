namespace KoreNet.Ops.Domain.Models;

public sealed class EvidenceItem
{
    public required string Name { get; init; }
    public required string Category { get; init; }
    public bool IsPresent { get; init; }
    public bool IsValid { get; init; }
    public bool IsExpired { get; init; }
    public string? ReasonArtifact { get; init; }
    public string? Hash { get; init; }
    public DateTimeOffset? CollectedAt { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
}
