namespace KoreNet.OmegaEngine.Harmonic;

/// <summary>
/// §17 seal tiers. HΩ is composite: it exists only as a recursive seal over a
/// complete set of constituent tiers H0–H5.
/// </summary>
public enum SealTier
{
    H0_Observation,
    H1_Evidence,
    H2_Reconciliation,
    H3_SettlementFinality,
    H4_Availability,
    H5_InstitutionalHarmonic,
    HOmega_Composite,
}

/// <summary>
/// A Harmonic Seal (§17). Every seal carries the roots it commits to, its
/// signature set, scope and explicit limitations, and a reference to the
/// previous seal in the chain. <see cref="Commitment"/> is computed over all
/// fields by <see cref="HarmonicSealService"/> — it is part of the record, not
/// an assertion alongside it.
/// </summary>
public sealed record HarmonicSeal(
    string SealId,
    SealTier Tier,
    string EvidenceRoot,
    string LedgerRoot,
    string DependencyRoot,
    string PolicyCommitment,
    string AuthorityCommitment,
    IReadOnlyList<string> Signatures,
    DateTimeOffset Timestamp,
    string Scope,
    IReadOnlyList<string> Limitations,
    string? PreviousSealId,
    IReadOnlyList<string> ConstituentSealIds,
    string Commitment);
