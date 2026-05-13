using System.ComponentModel.DataAnnotations;

namespace Treaty.Module.Models;

/// <summary>Sovereign treaty record — bilateral, multilateral, or sovereign compact.</summary>
public sealed record TreatyRecord
{
    [Required] public string TreatyId { get; init; } = string.Empty;
    [Required] public string TreatyName { get; init; } = string.Empty;
    [Required] public string TreatyType { get; init; } = string.Empty; // BILATERAL, MULTILATERAL, BANKING, SETTLEMENT, TRADE, DEFENCE
    [Required] public IReadOnlyList<TreatyParty> Parties { get; init; } = Array.Empty<TreatyParty>();
    [Required] public string TreatyText { get; init; } = string.Empty;
    public string Status { get; init; } = "DRAFT"; // DRAFT, ACTIVE, SUSPENDED, TERMINATED
    public string AuditHash { get; init; } = string.Empty;
    public string PostgresRef { get; init; } = string.Empty;
    public string ChainRef { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset EffectiveDate { get; init; }
    public DateTimeOffset? ExpiryDate { get; init; }
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>A signatory party to a treaty — sovereign nation or institution.</summary>
public sealed record TreatyParty
{
    [Required] public string PartyId { get; init; } = string.Empty;
    [Required] public string PartyName { get; init; } = string.Empty;
    [Required] public string PartyType { get; init; } = string.Empty; // NATION, INSTITUTION, CENTRAL_BANK
    [Required] public string NationCode { get; init; } = string.Empty;
    public bool HasSigned { get; init; } = false;
    public DateTimeOffset? SignedAt { get; init; }
}

/// <summary>Treaty enforcement action triggered by a party.</summary>
public sealed record TreatyEnforcementRequest
{
    [Required] public string EnforcementId { get; init; } = string.Empty;
    [Required] public string TreatyId { get; init; } = string.Empty;
    [Required] public string RequestingPartyId { get; init; } = string.Empty;
    [Required] public string ClauseReference { get; init; } = string.Empty;
    [Required] public string Description { get; init; } = string.Empty;
    public string Severity { get; init; } = "MEDIUM";
    public string Status { get; init; } = "FILED";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset FiledAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Immutable treaty audit event.</summary>
public sealed record TreatyAuditEvent
{
    public string EventId { get; init; } = string.Empty;
    public string TreatyId { get; init; } = string.Empty;
    public string Action { get; init; } = string.Empty;
    public string ActorId { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string AuditHash { get; init; } = string.Empty;
    public DateTimeOffset OccurredAt { get; init; } = DateTimeOffset.UtcNow;
}
