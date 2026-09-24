namespace Portals.Core.Models;

public sealed record OnboardingRequest
{
    public required string RequestId { get; init; }
    public required string InstitutionId { get; init; }
    public required string InstitutionName { get; init; }
    public required string BicCode { get; init; }
    public required string Country { get; init; }
    public required IReadOnlyList<string> RequestedRails { get; init; }
    public required IReadOnlyList<string> RequestedCorridors { get; init; }
    public required string Status { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public string? ReviewedBy { get; init; }
    public DateTimeOffset? ReviewedAt { get; init; }
}

public sealed record PortalSession
{
    public required string SessionId { get; init; }
    public required string UserId { get; init; }
    public required string InstitutionId { get; init; }
    public required string Role { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset ExpiresAt { get; init; }
    public bool IsActive => DateTimeOffset.UtcNow < ExpiresAt;
}
