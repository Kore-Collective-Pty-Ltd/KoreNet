namespace KoreNet.Ksscp.Domain;

public enum NodeKind
{
    /// <summary>Spec §19 — DelegatedInstitutionalProxy acting for a bank within bank-authorised scope.</summary>
    BankAgentNode,
    /// <summary>Bank-side edge node.</summary>
    BankEdgeNode,
    /// <summary>Spec §20 — KoreInstitutionalProxy representing KoreNation/KoreNet only within valid delegation.</summary>
    KoreEdgeNode,
    SuperNode
}

/// <summary>
/// A registered node. Identity is certificate-bound; secrets are never inline —
/// <see cref="KeyVaultReference"/> names the secret location, never its value.
/// </summary>
public sealed record NodeIdentity
{
    public required string NodeId { get; init; }
    public required string InstitutionId { get; init; }
    public required string TenantId { get; init; }
    public required NodeKind Kind { get; init; }
    public required string Jurisdiction { get; init; }
    public IReadOnlySet<string> Capabilities { get; init; } = new HashSet<string>();
    public required string CertificateThumbprint { get; init; }
    /// <summary>Key Vault / Managed HSM reference (URI), never the secret itself.</summary>
    public string? KeyVaultReference { get; init; }
    /// <summary>Managed / workload identity bound to this node.</summary>
    public string? WorkloadIdentity { get; init; }
    public bool Revoked { get; init; }
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? CertificateExpiresAt { get; init; }
}

/// <summary>Spec §21 — the trusted pairing between a bank node and a Kore edge node.</summary>
public sealed record NodePairingIdentity
{
    public required string PairingId { get; init; }
    public required string BankNodeId { get; init; }
    public required string EdgeNodeId { get; init; }
    public required string BankTenantId { get; init; }
    public required string KoreTenantId { get; init; }
    public required string TrustAnchorId { get; init; }
    public required string MandateId { get; init; }
    public required string DelegationId { get; init; }
    public required string PairingCertificate { get; init; }
    public IReadOnlySet<string> AllowedOperations { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> AllowedMessageTypes { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> AllowedLedgerScopes { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> AllowedSettlementScopes { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> AllowedCommunicationScopes { get; init; } = new HashSet<string>();
    public required string Jurisdiction { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public required DateTimeOffset ExpiresAt { get; init; }
    public RevocationState Revocation { get; init; } = RevocationState.Active;

    public bool IsEffective(DateTimeOffset now)
        => Revocation == RevocationState.Active && ExpiresAt > now;
}

public enum RevocationState { Active, Revoked, Expired }
