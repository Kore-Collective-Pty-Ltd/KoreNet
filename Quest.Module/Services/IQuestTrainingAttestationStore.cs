namespace Quest.Module.Services;

/// <summary>
/// Durable store for <see cref="TrainingAttestation"/> records.
///
/// Production deployments bind this to a KoreChain-backed implementation
/// that anchors each attestation hash on the KoreChain decision log so the
/// operator quorum's rehearsal-before-live-fire gate is tamper-evident.
/// Local development and tests may bind the in-memory implementation.
///
/// The store is the sole source of truth for coverage queries — the
/// training harness delegates <c>GetCoverageAsync</c> reads through here so
/// attestations written by parallel candidate sessions are visible across
/// harness instances.
/// </summary>
public interface IQuestTrainingAttestationStore
{
    /// <summary>
    /// Persist a fresh attestation. Implementations are expected to:
    /// <list type="number">
    ///   <item>compute a canonical hash of the attestation body,</item>
    ///   <item>anchor that hash on the decision log (fail-closed — any
    ///   anchoring failure must propagate so the harness records an
    ///   <see cref="TrainingResult.Failed"/> outcome instead of a silent
    ///   unanchored pass), and</item>
    ///   <item>return the enriched attestation with the chain signature
    ///   populated (format: <c>{AnchorHash}:{TxId}</c>).</item>
    /// </list>
    /// Re-certifying the same (candidate, scenario) pair overwrites the
    /// prior record so coverage stays at one attestation per pair.
    /// </summary>
    Task<TrainingAttestation> SaveAsync(
        TrainingAttestation attestation,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Fetch the most recent attestation for a (candidate, scenario) pair.
    /// Returns null when none has been recorded.
    /// </summary>
    Task<TrainingAttestation?> GetAsync(
        string candidateOperatorId,
        string scenarioId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// List every attestation currently on record for a candidate.
    /// Order is unspecified; callers must sort if they need one.
    /// </summary>
    Task<IReadOnlyList<TrainingAttestation>> ListByCandidateAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default);
}
