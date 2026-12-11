using System.Collections.Concurrent;

namespace Quest.Module.Services;

/// <summary>
/// Process-local attestation store. Intended for unit tests and local
/// development — production deployments must bind
/// <see cref="EfQuestTrainingAttestationStore"/> so attestations are anchored
/// on the decision log and projected durably for cross-replica coverage queries.
///
/// Emits <c>null</c> signatures — the contract is that signature enrichment
/// is the chain-backed implementation's responsibility.
/// </summary>
public sealed class InMemoryQuestTrainingAttestationStore : IQuestTrainingAttestationStore
{
    private readonly ConcurrentDictionary<(string Candidate, string Scenario), TrainingAttestation> _attestations = new();

    public Task<TrainingAttestation> SaveAsync(
        TrainingAttestation attestation,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(attestation);
        cancellationToken.ThrowIfCancellationRequested();
        _attestations[(attestation.CandidateOperatorId, attestation.ScenarioId)] = attestation;
        return Task.FromResult(attestation);
    }

    public Task<TrainingAttestation?> GetAsync(
        string candidateOperatorId,
        string scenarioId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        ArgumentNullException.ThrowIfNull(scenarioId);
        cancellationToken.ThrowIfCancellationRequested();
        _attestations.TryGetValue((candidateOperatorId, scenarioId), out var attestation);
        return Task.FromResult(attestation);
    }

    public Task<IReadOnlyList<TrainingAttestation>> ListByCandidateAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        cancellationToken.ThrowIfCancellationRequested();
        IReadOnlyList<TrainingAttestation> snapshot = _attestations
            .Where(kv => kv.Key.Candidate == candidateOperatorId)
            .Select(kv => kv.Value)
            .ToArray();
        return Task.FromResult(snapshot);
    }
}
