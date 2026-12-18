namespace KoreNet.Common.Core.Models;

/// <summary>Represents a financial institution onboarded onto the Kore network.</summary>
public sealed record InstitutionProfile
{
    public required string InstitutionId { get; init; }
    public required string Name { get; init; }
    public required string BicCode { get; init; }
    public required string Country { get; init; }
    public required string Timezone { get; init; }
    public bool IsOnboarded { get; init; }
    public bool IsActive { get; init; }
    public DateTimeOffset OnboardedAt { get; init; }
    public IReadOnlyList<string> AuthorizedRails { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AuthorizedCorridors { get; init; } = Array.Empty<string>();
    public IReadOnlyDictionary<string, string> Configuration { get; init; } = new Dictionary<string, string>();
}
