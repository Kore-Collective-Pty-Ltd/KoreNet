namespace KoreNet.Ksscp.Domain;

/// <summary>Spec §29 — supported cross-tenant trust mechanisms.</summary>
public enum TrustMechanism
{
    EntraCrossTenantAccess,
    WorkloadIdentityFederation,
    CertificateFederation,
    ServicePrincipal,
    PrivateLink,
    Rbac,
    Abac,
    ApiManagement,
    ServiceMeshFederation,
    Mtls
}

/// <summary>
/// Spec §29/§30 — an explicit cross-tenant trust relationship. Trust is
/// institution-specific, tenant-specific, node-specific, workload-specific,
/// scope-specific, revocable and auditable. Shared trust never implies shared
/// sovereignty — every tenant retains a local veto.
/// </summary>
public sealed record TenantTrustRelationship
{
    public required string RelationshipId { get; init; }
    public required string GrantorTenantId { get; init; }
    public required string GranteeTenantId { get; init; }
    public required string GrantorInstitutionId { get; init; }
    public required string GranteeInstitutionId { get; init; }
    public IReadOnlySet<string> NodeIds { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> WorkloadIdentities { get; init; } = new HashSet<string>();
    public required IReadOnlySet<string> Scopes { get; init; }
    public IReadOnlySet<TrustMechanism> Mechanisms { get; init; } = new HashSet<TrustMechanism>();
    /// <summary>Mandate + delegation under which this trust was established. Mandatory.</summary>
    public required string MandateId { get; init; }
    public required string DelegationId { get; init; }
    public required DateTimeOffset CreatedAt { get; init; }
    public required DateTimeOffset ExpiresAt { get; init; }
    public bool Revoked { get; init; }
    /// <summary>Tenants that have exercised their local veto. A vetoed relationship is suspended.</summary>
    public IReadOnlySet<string> VetoedBy { get; init; } = new HashSet<string>();

    public bool IsEffective(DateTimeOffset now)
        => !Revoked && ExpiresAt > now && VetoedBy.Count == 0;

    public bool Grants(string scope) => Scopes.Contains(scope);
}
