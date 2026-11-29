namespace KoreNet.Ksscp.Domain;

/// <summary>
/// Spec §35 — the finality state machine. States are claimed only on evidence:
/// SETTLED ≈ POSTED ≈ RECONCILED ≈ FINAL ≈ TRUTH are brought together but never
/// asserted equal without evidence (§34).
/// </summary>
public enum OmegaFinalityState
{
    Created,
    Authorised,
    SourceFundsProven,
    DebitCommitted,
    ReleasedToRail,
    TransportAcknowledged,
    DestinationNodeReceived,
    BankAccepted,
    DestinationLedgerObserved,
    CorePostingObserved,
    BeneficiaryCreditObserved,
    SettlementAssetMovementObserved,
    NostroTruthConfirmed,
    SuspenseAndExceptionChecked,
    Reconciled,
    FinalityCandidate,
    IrrevocablyFinal,
    PostFinalityMonitoring
}

/// <summary>
/// Spec §45 — evidence authority classes. Higher-letter classes are ecosystem-internal;
/// they can strengthen a chain but can never invent external financial reality.
/// </summary>
public enum EvidenceClass
{
    /// <summary>Legally authoritative settlement evidence (RTGS/central bank/settlement system).</summary>
    A,
    /// <summary>Destination core ledger.</summary>
    B,
    /// <summary>Independent account statement.</summary>
    C,
    /// <summary>Correspondent / nostro evidence.</summary>
    D,
    /// <summary>Settlement infrastructure evidence.</summary>
    E,
    /// <summary>Authenticated Bank Node observation.</summary>
    F,
    /// <summary>Payment-hub status.</summary>
    G,
    /// <summary>KoreNet internal evidence — corroborating only, never sufficient for finality.</summary>
    H
}

/// <summary>The truth dimension an evidence item speaks to.</summary>
public enum TruthDimension
{
    SourceFunds,
    Debit,
    RailTransport,
    DestinationReception,
    BankAcceptance,
    DestinationLedger,
    CorePosting,
    BeneficiaryCredit,
    SettlementAssetMovement,
    Nostro,
    SuspenseClear,
    Reconciliation
}

public enum EvidenceObservation { Confirmed, Contradicted, Absent }

/// <summary>
/// Spec §36 — an append-only evidence record in the FinalityEvidenceGraph.
/// Hash-chained via <see cref="PreviousEvidenceHash"/>.
/// </summary>
public sealed record FinalityEvidence
{
    public string? EvidenceId { get; init; }
    public required string KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? CorrelationId { get; init; }
    public string? ExternalReference { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
    public required string InstitutionId { get; init; }
    public string? BankNodeId { get; init; }
    public string? EdgeNodeId { get; init; }
    public required string SourceSystem { get; init; }
    public required TruthDimension Dimension { get; init; }
    public required EvidenceObservation ObservedState { get; init; }
    public required EvidenceClass AuthorityClass { get; init; }
    public required DateTimeOffset ObservedAt { get; init; }
    public DateTimeOffset? EffectiveAt { get; init; }
    public string? Amount { get; init; }
    public string? Currency { get; init; }
    public string? Accounts { get; init; }
    public string? LedgerEntryId { get; init; }
    public string? PostingId { get; init; }
    public string? JournalId { get; init; }
    public string? SettlementId { get; init; }
    public string? MessageHash { get; init; }
    public string? PayloadHash { get; init; }
    public string? PreviousEvidenceHash { get; set; }
    public string? EvidenceHash { get; set; }
    public string? Signature { get; init; }
    public string? SignerIdentity { get; init; }
    public string? CertificateThumbprint { get; init; }
    public required string Jurisdiction { get; init; }
    public string? EvidencePointer { get; init; }
    public long SequenceNumber { get; set; }

    /// <summary>External evidence is anything not produced inside KoreNet (classes A–F).</summary>
    public bool IsExternal => AuthorityClass is EvidenceClass.A or EvidenceClass.B or EvidenceClass.C
        or EvidenceClass.D or EvidenceClass.E or EvidenceClass.F;
}

/// <summary>
/// Spec §47 — the finality certificate. The KoreNation Trust Anchor attests to the
/// integrity of the evidence framework — it does NOT substitute for the underlying
/// financial evidence.
/// </summary>
public sealed record FinalityCertificate
{
    public required string KoreNationTrustAnchorId { get; init; }
    public required string KsscpPolicyVersion { get; init; }
    public required string KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
    public required string Amount { get; init; }
    public required string Currency { get; init; }
    public string? Originator { get; init; }
    public string? Beneficiary { get; init; }
    public required string SourceDebitProof { get; init; }
    public required string DestinationPostingProof { get; init; }
    public required string BeneficiaryCreditProof { get; init; }
    public required string SettlementProof { get; init; }
    public required string NostroProof { get; init; }
    public required string StatementProof { get; init; }
    public required string ReconciliationProof { get; init; }
    public required IReadOnlyList<string> EvidenceHashes { get; init; }
    public required string MerkleRoot { get; init; }
    public required IReadOnlyList<string> Timestamps { get; init; }
    public required IReadOnlyList<string> Signatures { get; init; }
    public required string Jurisdiction { get; init; }
    public required string Rail { get; init; }
    public required string FinalityPolicyVersion { get; init; }
    public required string EngineVersion { get; init; }
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;
}
