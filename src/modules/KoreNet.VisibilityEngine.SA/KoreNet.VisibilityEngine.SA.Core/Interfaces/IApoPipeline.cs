using KoreNet.VisibilityEngine.SA.Core.Enums;

namespace KoreNet.VisibilityEngine.SA.Core.Interfaces;

public record RecordVisibilityRequest(
    Guid TenantId,
    Guid TransactionId,
    string Uetr,
    SettlementRail Rail,
    decimal Amount,
    string Currency,
    string? NodeDeskId,
    string Actor);

public record AdvanceVisibilityRequest(
    string Uetr,
    ApoState TargetState,
    string? RailReference,
    string EvidenceJson,
    string Actor);

public record ApoSnapshot(
    Guid TenantId,
    Guid TransactionId,
    string Uetr,
    SettlementRail Rail,
    ApoState State,
    bool NodeDeskCrossed,
    string? NodeDeskId,
    string? RailReference,
    decimal Amount,
    string Currency,
    DateTime? VisibleAt,
    DateTime? DependableAt,
    DateTime? AvailableAt,
    DateTime? SpendableAt,
    DateTime? BlockedAt,
    DateTime? FailedAt);

public interface IApoPipeline
{
    Task<ApoSnapshot>  RecordVisibilityAsync(RecordVisibilityRequest req, CancellationToken ct = default);
    Task<ApoSnapshot>  AdvanceAsync(AdvanceVisibilityRequest req, CancellationToken ct = default);
    Task<ApoSnapshot?> GetAsync(string uetr, CancellationToken ct = default);
    Task<IReadOnlyList<ApoSnapshot>> ListByStateAsync(ApoState state, int limit = 200, CancellationToken ct = default);

    /// <summary>
    /// Verifies PASA node-desk crossing (fail-closed if rail is unreachable)
    /// and, on success, promotes the entry to SPENDABLE. Persists the raw
    /// response as evidence for audit.
    /// </summary>
    Task<ApoSnapshot> VerifyAndPromoteToSpendableAsync(string uetr, CancellationToken ct = default);

    /// <summary>Marks an entry BLOCKED with a classified blocker reason.</summary>
    Task<ApoSnapshot> BlockAsync(string uetr, BlockerClassification reason, string evidenceJson, string actor, CancellationToken ct = default);
}

public interface IPasaNodeDeskClient
{
    /// <summary>Queries the PASA node-desk for the crossing status of a UETR. Fail-closed on transport or parse error.</summary>
    Task<(bool Crossed, string RawJson, string? PasaReference)> CheckCrossingAsync(string uetr, string nodeDeskId, CancellationToken ct = default);
}
