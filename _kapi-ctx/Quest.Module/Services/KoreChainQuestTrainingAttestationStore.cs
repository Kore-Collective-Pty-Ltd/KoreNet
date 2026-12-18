using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.KoreChain;
using Microsoft.Extensions.Logging;

namespace Quest.Module.Services;

/// <summary>
/// Chain-anchoring attestation store with a process-local projection. Every
/// <see cref="SaveAsync"/> computes a canonical SHA-256 hash of the attestation
/// body and anchors it on KoreChain via
/// <see cref="IKoreChainClient.AnchorTamperLockAsync"/> before the attestation
/// is returned to the harness. Anchoring failures propagate — the harness must
/// fail closed rather than accept an unanchored training pass.
///
/// The projection cache mirrors only writes seen by this process, so production
/// coverage queries use <see cref="EfQuestTrainingAttestationStore"/> for a
/// durable cross-replica projection. This implementation remains useful for
/// chain-only tests and owns the canonical hash/artifact helpers shared by the
/// EF-backed store.
/// </summary>
public sealed class KoreChainQuestTrainingAttestationStore : IQuestTrainingAttestationStore
{
    private const string ArtifactType = "quest.training.attestation";

    private static readonly JsonSerializerOptions CanonicalJsonOptions = new()
    {
        WriteIndented = false,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    private readonly IKoreChainClient _chainClient;
    private readonly ILogger<KoreChainQuestTrainingAttestationStore> _logger;
    private readonly ConcurrentDictionary<(string Candidate, string Scenario), TrainingAttestation> _projection = new();

    public KoreChainQuestTrainingAttestationStore(
        IKoreChainClient chainClient,
        ILogger<KoreChainQuestTrainingAttestationStore> logger)
    {
        _chainClient = chainClient ?? throw new ArgumentNullException(nameof(chainClient));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<TrainingAttestation> SaveAsync(
        TrainingAttestation attestation,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(attestation);

        var canonicalHash = ComputeCanonicalHash(attestation);
        var artifactUri = BuildArtifactUri(attestation);

        var request = new AnchorRequest(
            Uetr: attestation.ShadowCampaignId,
            Pid: attestation.ScenarioId,
            KoreId: attestation.CandidateOperatorId,
            Artifacts: new[] { (ArtifactType, artifactUri, canonicalHash) });

        _logger.LogInformation(
            "Anchoring QUEST training attestation: scenario={Scenario} candidate={Candidate} shadow={Shadow} hash={Hash}",
            attestation.ScenarioId,
            attestation.CandidateOperatorId,
            attestation.ShadowCampaignId,
            canonicalHash);

        var anchor = await _chainClient.AnchorTamperLockAsync(request, cancellationToken).ConfigureAwait(false);

        var signed = attestation with
        {
            Signature = $"{anchor.AnchorHash}:{anchor.TxId}",
        };

        _projection[(signed.CandidateOperatorId, signed.ScenarioId)] = signed;
        return signed;
    }

    public Task<TrainingAttestation?> GetAsync(
        string candidateOperatorId,
        string scenarioId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        ArgumentNullException.ThrowIfNull(scenarioId);
        cancellationToken.ThrowIfCancellationRequested();
        _projection.TryGetValue((candidateOperatorId, scenarioId), out var attestation);
        return Task.FromResult(attestation);
    }

    public Task<IReadOnlyList<TrainingAttestation>> ListByCandidateAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        cancellationToken.ThrowIfCancellationRequested();
        IReadOnlyList<TrainingAttestation> snapshot = _projection
            .Where(kv => kv.Key.Candidate == candidateOperatorId)
            .Select(kv => kv.Value)
            .ToArray();
        return Task.FromResult(snapshot);
    }

    internal static string ComputeCanonicalHash(TrainingAttestation attestation)
    {
        // Canonical body: stable field order, no timestamps rounded, no
        // signature (the signature is what we're about to emit). Assertions
        // are serialised in source order — they're part of the doctrine
        // catalogue so the order is deterministic per scenario id.
        var body = new
        {
            attestation.ScenarioId,
            attestation.CandidateOperatorId,
            attestation.ShadowCampaignId,
            Result = attestation.Result.ToString(),
            AssertionsExercised = attestation.AssertionsExercised,
            ExecutedAt = attestation.ExecutedAt.ToUniversalTime().ToString("O"),
            ValidUntil = attestation.ValidUntil.ToUniversalTime().ToString("O"),
            attestation.FailureReason,
        };
        var json = JsonSerializer.Serialize(body, CanonicalJsonOptions);
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(json));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    internal static string BuildArtifactUri(TrainingAttestation attestation) =>
        $"quest://training-attestation/{attestation.CandidateOperatorId}/{attestation.ScenarioId}";
}
