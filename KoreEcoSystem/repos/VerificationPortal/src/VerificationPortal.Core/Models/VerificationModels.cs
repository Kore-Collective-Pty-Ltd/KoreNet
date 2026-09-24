namespace VerificationPortal.Core.Models;

public sealed record VerificationRequest
{
    public required string RequestId { get; init; }
    public required string VerificationType { get; init; }
}

public sealed record VerificationResult
{
    public required string RequestId { get; init; }
    public required string Status { get; init; }
    public required LickVerificationDetail LickVerification { get; init; }
    public required MerkleProofDetail MerkleProof { get; init; }
    public required UVTimelineDetail UVTimeline { get; init; }
    public DateTimeOffset VerifiedAt { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record LickVerificationDetail
{
    public bool IsValid { get; init; }
    public required string KeyId { get; init; }
    public required string Algorithm { get; init; }
    public DateTimeOffset SignedAt { get; init; }
}

public sealed record MerkleProofDetail
{
    public bool IsValid { get; init; }
    public required string MerkleRoot { get; init; }
    public int ProofDepth { get; init; }
    public DateTimeOffset AnchoredAt { get; init; }
}

public sealed record UVTimelineDetail
{
    public required string Uetr { get; init; }
    public required string CurrentState { get; init; }
    public required IReadOnlyList<UVTimelineEntry> Entries { get; init; }
}

public sealed record UVTimelineEntry
{
    public required string FromState { get; init; }
    public required string ToState { get; init; }
    public DateTimeOffset TransitionedAt { get; init; }
    public required string Evidence { get; init; }
}
