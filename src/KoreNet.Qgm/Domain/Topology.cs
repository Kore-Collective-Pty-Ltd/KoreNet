namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §21 — bitemporal validity. Effective time is when the fact was true in the
/// world; recorded time is when the system learned it. Both are kept.
/// </summary>
public sealed record TemporalValidity
{
    public DateTimeOffset? ValidFrom { get; init; }
    public DateTimeOffset? ValidUntil { get; init; }
    public DateTimeOffset? ObservedAt { get; init; }
    public DateTimeOffset? EffectiveAt { get; init; }
    public DateTimeOffset? RecordedAt { get; init; }
    public DateTimeOffset? RevokedAt { get; init; }

    public bool IsEffective(DateTimeOffset now)
        => (ValidFrom is null || ValidFrom <= now)
           && (ValidUntil is null || ValidUntil > now)
           && RevokedAt is null;
}

/// <summary>Which topology plane a node/edge belongs to (§17–§20).</summary>
public enum TopologyPlane
{
    Physical,
    Logical,
    Trust,
    Monetary
}

/// <summary>A node in one of the topology planes.</summary>
public sealed record TopologyNode
{
    public required string NodeId { get; init; }
    public required TopologyPlane Plane { get; init; }
    /// <summary>E.g. Country, Region, Datacenter, SuperNode (physical); Api, ServiceBus
    /// (logical); TrustAnchor, Mandate (trust); Nostro, Rtgs, Vault (monetary).</summary>
    public required string NodeType { get; init; }
    public string? KoreId { get; init; }
    public string? Jurisdiction { get; init; }
    public IReadOnlyDictionary<string, string> Attributes { get; init; } =
        new Dictionary<string, string>();
    public TemporalValidity Validity { get; init; } = new();
}

/// <summary>A typed, temporal edge between two topology nodes.</summary>
public sealed record TopologyEdge
{
    public required string EdgeId { get; init; }
    public required TopologyPlane Plane { get; init; }
    public required string FromNodeId { get; init; }
    public required string ToNodeId { get; init; }
    /// <summary>E.g. HOSTS, ROUTES_TO, TRUSTS, SETTLES_THROUGH.</summary>
    public required string EdgeType { get; init; }
    public TemporalValidity Validity { get; init; } = new();
}
