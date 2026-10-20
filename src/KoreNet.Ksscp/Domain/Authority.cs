namespace KoreNet.Ksscp.Domain;

/// <summary>Spec §18 — kinds of machine-readable authority the KSSCP may issue or verify.</summary>
public enum AuthorityInstrumentKind
{
    SovereignSupportMandate,
    DelegationCertificate,
    InstitutionTrustCertificate,
    TreasuryAuthority,
    SettlementAuthority,
    NodeAuthority,
    LedgerObservationAuthority,
    CommunicationAuthority,
    JurisdictionPolicy,
    FinalityPolicy
}

/// <summary>
/// Spec §10 — the four distinct authority layers. ExecutionAuthority always stays with
/// whichever authorised institution actually controls the account, ledger, rail or node.
/// </summary>
public enum AuthorityLayer
{
    ConstitutionalPrinciple,
    CooperativeGovernance,
    MachineEnforceablePolicy,
    ExecutionAuthority
}

/// <summary>
/// A mandate: an explicit grant of authority from a participant. Every mandate is
/// per-party — a mandate from party A never implies anything about party B.
/// </summary>
public sealed record Mandate
{
    public required string MandateId { get; init; }
    public required string GrantedBy { get; init; }
    public required ParticipantKind GrantorKind { get; init; }
    public required string GrantedTo { get; init; }
    public required IReadOnlySet<string> Scopes { get; init; }
    public required string Jurisdiction { get; init; }
    public required DateTimeOffset IssuedAt { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
    public required string Signature { get; init; }
    public required string CertificateThumbprint { get; init; }
    public required string Version { get; init; }
    public bool Revoked { get; init; }

    public bool IsEffective(DateTimeOffset now)
        => !Revoked && (ExpiresAt is null || ExpiresAt > now);

    public bool CoversScope(string scope) => Scopes.Contains(scope);
}

/// <summary>
/// A delegation: the operational act of entrusting a defined function to KoreNation /
/// KSSCP or a node. Signed, versioned, scope-limited, revocable, auditable, time-bound.
/// </summary>
public sealed record DelegationRecord
{
    public required string DelegationId { get; init; }
    /// <summary>The mandate that authorises this delegation. Never null.</summary>
    public required string MandateId { get; init; }
    public required string DelegatorId { get; init; }
    public required ParticipantKind DelegatorKind { get; init; }
    public required string DelegateId { get; init; }
    public required IReadOnlySet<string> Operations { get; init; }
    public required IReadOnlySet<string> Scopes { get; init; }
    public required string Jurisdiction { get; init; }
    public required DateTimeOffset IssuedAt { get; init; }
    public required DateTimeOffset ExpiresAt { get; init; }
    public bool Revoked { get; init; }
    public required string Signature { get; init; }
    public required string CertificateThumbprint { get; init; }

    public bool IsEffective(DateTimeOffset now) => !Revoked && ExpiresAt > now;
    public bool Permits(string operation, string scope)
        => Operations.Contains(operation) && Scopes.Contains(scope);
}
