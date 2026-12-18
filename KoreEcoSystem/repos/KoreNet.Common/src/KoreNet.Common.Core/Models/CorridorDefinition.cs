namespace KoreNet.Common.Core.Models;

/// <summary>Defines a payment corridor between two jurisdictions/institutions.</summary>
public sealed record CorridorDefinition
{
    public required string CorridorId { get; init; }
    public required string SourceInstitutionId { get; init; }
    public required string DestinationInstitutionId { get; init; }
    public required string SourceCountry { get; init; }
    public required string DestinationCountry { get; init; }
    public required string SourceCurrency { get; init; }
    public required string DestinationCurrency { get; init; }
    public required string RailType { get; init; }
    public bool IsAuthorized { get; init; }
    public bool IsEnabled { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ActivatedAt { get; init; }
    public string? DeactivationReason { get; init; }
}
