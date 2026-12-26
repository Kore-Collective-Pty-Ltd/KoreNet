namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §3 — strongly typed facet kinds. External identifiers (BIC, LEI, IBAN, UETR,
/// node IDs …) are scoped FACETS of a KoreID, never competing root identities.
/// </summary>
public enum KoreIdFacetType
{
    Bic,
    Lei,
    ApNumber,
    ParticipantNumber,
    RtgsParticipantId,
    ClearingMemberId,
    BankAccountNumber,
    Iban,
    WalletAddress,
    TenantId,
    NodeId,
    CertificateId,
    Uetr,
    CorrelationId,
    ExternalReference,
    EndToEndId,
    TransactionId,
    SettlementReference,
    PostingId,
    JournalId,
    CsdReference,
    DltTransactionId,
    ServiceBusMessageId,
    EventGridEventId,
    EventHubOffset,
    /// <summary>A scoped pseudonymous projection of the KoreID (spec §29).</summary>
    ScopedAlias,
    Other
}

/// <summary>How broadly a facet's raw value may be disclosed.</summary>
public enum FacetVisibility
{
    /// <summary>Only resolvable inside the issuing institution's boundary.</summary>
    InstitutionalOnly,
    /// <summary>Disclosable to mandate-holding counterparties.</summary>
    MandatedObservers,
    /// <summary>Disclosable within the tenant boundary.</summary>
    Tenant,
    /// <summary>Disclosable ecosystem-wide where a purpose exists.</summary>
    Ecosystem,
    /// <summary>Public facet (e.g. a published BIC).</summary>
    Public
}

/// <summary>
/// Spec §3 — a scoped identifier facet bound to a canonical KoreID. The KoreID is
/// canonical internally; what an observer sees of a facet is governed by
/// KorePassport policy (visibility, accessPolicy, disclosurePolicy).
/// </summary>
public sealed record KoreIdFacet
{
    public required string FacetId { get; init; }
    public required string KoreId { get; init; }
    public required KoreIdFacetType FacetType { get; init; }
    public required string FacetValue { get; init; }
    public required string Issuer { get; init; }
    public string? Authority { get; init; }
    public string? Jurisdiction { get; init; }
    public string? Purpose { get; init; }
    public required DateTimeOffset ValidFrom { get; init; }
    public DateTimeOffset? ValidUntil { get; init; }
    public FacetVisibility Visibility { get; init; } = FacetVisibility.MandatedObservers;
    public string? Classification { get; init; }
    public string? AccessPolicy { get; init; }
    public string? DisclosurePolicy { get; init; }
    public string? TrustAnchorId { get; init; }
    public string? Signature { get; init; }
    public bool Revoked { get; init; }

    public bool IsEffective(DateTimeOffset now)
        => !Revoked && ValidFrom <= now && (ValidUntil is null || ValidUntil > now);
}

/// <summary>
/// Spec §29 — a scoped pseudonymous projection of a KoreID. Resolution back to the
/// canonical KoreID is only possible through the facet registry under mandate.
/// </summary>
public sealed record KoreIdAlias
{
    public required string AliasKoreId { get; init; }
    public required string CanonicalKoreId { get; init; }
    /// <summary>The scope this alias is valid in, e.g. "bank:BANK-ZA-01" or "txn:KORE-…".</summary>
    public required string Scope { get; init; }
    public required DateTimeOffset CreatedAt { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
}
