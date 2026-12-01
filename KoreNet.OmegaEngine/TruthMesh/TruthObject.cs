namespace KoreNet.OmegaEngine.TruthMesh;

/// <summary>
/// §12 truth classification — the distinct states a record moves through.
/// Internal ledger agreement is never equated with external settlement
/// finality: <see cref="SettlementFinal"/> and <see cref="AvailabilityConfirmed"/>
/// require external evidence and sit above <see cref="Reconciled"/>.
/// </summary>
public enum TruthClass
{
    Asserted,
    Observed,
    Corroborated,
    Authoritative,
    Reconciled,
    Contested,
    SettlementFinal,
    AvailabilityConfirmed,
}

/// <summary>Delivery-finality progression (§26) — strictly ordered.</summary>
public enum FinalityStatus
{
    None,
    Instructed,
    Accepted,
    OriginatingDebit,
    InterbankProgress,
    SettlementSystemFinal,
    BeneficiaryCredited,
    Available,
}

public enum ReconciliationStatus
{
    Unreconciled,
    PartiallyReconciled,
    Reconciled,
    Exceptioned,
}

/// <summary>
/// §10 canonical Truth Object. Versioned; every field is part of the
/// cryptographic commitment computed by <see cref="TruthObjectCommitment"/>.
/// A record's truth classification, finality and reconciliation status are
/// carried explicitly so downstream consumers cannot infer them.
/// </summary>
public sealed record TruthObject(
    int Version,
    string EventId,
    string TransactionId,
    string InstitutionId,
    string AccountRef,
    string LedgerRef,
    string Asset,
    string Currency,
    decimal Amount,
    string Jurisdiction,
    string SourceAuthority,
    IReadOnlyList<string> EvidenceRefs,
    IReadOnlyList<string> Provenance,
    IReadOnlyList<string> IdentityRefs,
    DateTimeOffset ValidFrom,
    DateTimeOffset RecordedAt,
    ReconciliationStatus Reconciliation,
    FinalityStatus Finality,
    string LiquidityClassification,
    IReadOnlyList<string> DependencyRefs,
    IReadOnlyList<string> CascadeRefs,
    IReadOnlyList<string> SealRefs,
    IReadOnlyList<string> GenesisAnchorRefs)
{
    /// <summary>The truth classification of this record (§12).</summary>
    public TruthClass Classification { get; init; } = TruthClass.Asserted;

    /// <summary>
    /// Promotes the truth classification one step, appending the evidence that
    /// justifies the move and bumping the version. Disputed transitions must
    /// be argued, not jumped: promotion never skips evidence-bearing states,
    /// and finality states require the evidence ref to be supplied by the
    /// caller — the object itself never manufactures it.
    /// </summary>
    public TruthObject Promote(TruthClass next, string evidenceRef)
    {
        var allowed = (Classification, next) switch
        {
            (TruthClass.Asserted, TruthClass.Observed) => true,
            (TruthClass.Observed, TruthClass.Corroborated) => true,
            (TruthClass.Corroborated, TruthClass.Authoritative) => true,
            (TruthClass.Authoritative, TruthClass.Reconciled) => true,
            (_, TruthClass.Contested) => true,
            (TruthClass.Contested, TruthClass.Reconciled) => true,
            (TruthClass.Reconciled, TruthClass.SettlementFinal) => true,
            (TruthClass.SettlementFinal, TruthClass.AvailabilityConfirmed) => true,
            _ => false,
        };
        if (!allowed)
            throw new InvalidOperationException(
                $"truth transition {Classification} -> {next} is not permitted");
        return this with
        {
            Version = Version + 1,
            Classification = next,
            EvidenceRefs = EvidenceRefs.Append(evidenceRef).ToList(),
        };
    }
}
