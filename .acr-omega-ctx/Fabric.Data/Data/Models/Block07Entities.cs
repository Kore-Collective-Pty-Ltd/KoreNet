namespace Fabric.Data.Data.Models;

/// <summary>
/// Immutable Block07 extinguishment record — written once, never mutated
/// (migrated from Block07.Module's private schema into the shared Fabric store).
/// The domain record is used directly as the entity (insert + query only).
/// </summary>
public sealed record ExtinguishmentRecord
{
    public string RecordId { get; init; } = string.Empty;
    public string RequestId { get; init; } = string.Empty;
    public string ObligationId { get; init; } = string.Empty;
    public string ObligationHolder { get; init; } = string.Empty;
    public string ObligationDebtor { get; init; } = string.Empty;
    public decimal ExtinguishedAmount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string ExtinguishmentMethod { get; init; } = string.Empty;
    public string? SettlementProofRef { get; init; }
    public string? TreatyRef { get; init; }
    public string AuditHash { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ExtinguishedAt { get; init; } = DateTimeOffset.UtcNow;
    public string PostgresRef { get; init; } = string.Empty;
}
