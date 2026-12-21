namespace KoreNet.Qgm.Domain;

/// <summary>Spec §24–§25 — the logical views that compose a BankTruthRoot.</summary>
public enum BankTruthView
{
    CoreLedger,
    CustomerAccount,
    PaymentLifecycle,
    Settlement,
    Nostro,
    Vostro,
    Statement,
    Suspense,
    Repair,
    Treasury,
    Custody,
    Csd,
    Shadow,
    Common,
    ExternalRailEvidence
}

/// <summary>
/// One assertion inside a bank truth view. Every assertion retains source
/// provenance (§25): which view, which source system, which hash, which signature.
/// The Truth Fabric stores the proof tuple — not raw customer records (§30).
/// </summary>
public sealed record BankTruthAssertion
{
    public required string AssertionId { get; init; }
    public required string KoreId { get; init; }
    public required BankTruthView View { get; init; }
    /// <summary>E.g. POSTED, NOT_POSTED, CREDITED, SETTLED, MATCHED, IN_SUSPENSE, REVERSED.</summary>
    public required string State { get; init; }
    public string? EvidenceHash { get; init; }
    public string? SourceSystem { get; init; }
    public string? SourceReference { get; init; }
    public required DateTimeOffset ObservedAt { get; init; }
    public string? BankNodeSignature { get; init; }
    public TruthClassification Classification { get; init; } = TruthClassification.Observed;
}

/// <summary>
/// Spec §26 — the strongest default bank-truth rule: CORE POSTING + BENEFICIARY
/// CREDIT + SETTLEMENT MOVEMENT + NOSTRO CONFIRMATION + STATEMENT CONFIRMATION +
/// NO SUSPENSE + NO REVERSAL + ZERO UNEXPLAINED RECONCILIATION BREAK.
/// </summary>
public sealed record BankTruthCandidateResult
{
    public required bool IsCandidate { get; init; }
    public IReadOnlyList<string> MissingConditions { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> Contradictions { get; init; } = Array.Empty<string>();
}
