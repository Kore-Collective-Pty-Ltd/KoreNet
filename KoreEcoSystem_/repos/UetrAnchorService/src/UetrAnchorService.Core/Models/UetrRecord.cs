namespace UetrAnchorService.Core.Models;

public enum UVState
{
    NOT_VISIBLE = 0,
    VISIBLE = 1,
    DEPENDABLE = 2,
    AVAILABLE = 3,
    SPENDABLE = 4,
    SETTLED = 5,
    AUDITED = 6,
    ARCHIVED = 7
}

public sealed record UetrRecord
{
    public required string Uetr { get; init; }
    public required string CorridorId { get; init; }
    public required string RailId { get; init; }
    public UVState CurrentState { get; init; } = UVState.NOT_VISIBLE;
    public required string RailStatus { get; init; }
    public string? CorePostingStatus { get; init; }
    public string? GLStatus { get; init; }
    public string? NostroImpact { get; init; }
    public string? VaultMirrorStatus { get; init; }
    public decimal DriftScore { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? LastTransitionAt { get; init; }
    public IReadOnlyList<UVTransition> TransitionHistory { get; init; } = Array.Empty<UVTransition>();
}

public sealed record UVTransition
{
    public required UVState FromState { get; init; }
    public required UVState ToState { get; init; }
    public required string Evidence { get; init; }
    public required string AuditEventId { get; init; }
    public DateTimeOffset TransitionedAt { get; init; } = DateTimeOffset.UtcNow;
}
