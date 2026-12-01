namespace KoreNet.Qgm.Domain;

/// <summary>Spec §12 — presence states of a KoreID's active representation.</summary>
public enum PresenceState
{
    Dormant,
    Registered,
    Present,
    Active,
    Available,
    Degraded,
    Offline,
    Revoked
}

/// <summary>Spec §12 — the kind of representation a presence record describes.</summary>
public enum PresenceKind
{
    Node,
    Workload,
    Institution,
    Transaction,
    Session,
    Tenant
}

/// <summary>
/// Spec §12 — where/how a KoreID is currently represented: through which node,
/// tenant, workload, endpoint or institutional proxy.
/// </summary>
public sealed record PresenceRecord
{
    public required string KoreId { get; init; }
    public required PresenceKind Kind { get; init; }
    public required PresenceState State { get; init; }
    public string? NodeId { get; init; }
    public string? TenantId { get; init; }
    public string? WorkloadId { get; init; }
    public string? Endpoint { get; init; }
    public string? InstitutionalProxy { get; init; }
    public required DateTimeOffset RecordedAt { get; init; }
    public DateTimeOffset? LastHeartbeatAt { get; init; }
    public string? EvidenceRef { get; init; }
}

/// <summary>Spec §13 — classes of observers recognised by the observability fabric.</summary>
public enum ObserverClass
{
    BankNode,
    EdgeNode,
    SuperNode,
    Treasury,
    Operations,
    Regulator,
    Audit,
    SettlementSystem,
    LedgerService,
    TrustedApplication,
    Unknown
}

/// <summary>
/// Spec §13 — how and by whom a KoreID is being observed right now. Carries the
/// full governance context needed by the passport policy engine and the
/// facet-projection engine.
/// </summary>
public sealed record ObservationContext
{
    public required string ObserverKoreId { get; init; }
    public required ObserverClass ObserverType { get; init; }
    public string? ObserverTrustLevel { get; init; }
    public string? ObserverMandate { get; init; }
    public string? Purpose { get; init; }
    public string? Jurisdiction { get; init; }
    public string? Node { get; init; }
    public string? Tenant { get; init; }
    public IReadOnlySet<KoreIdFacetType> RequestedFacets { get; init; } = new HashSet<KoreIdFacetType>();
    public string? RiskState { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
}
