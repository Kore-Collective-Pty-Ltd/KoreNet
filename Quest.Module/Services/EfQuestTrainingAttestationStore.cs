using System.Text.Json;
using Common.Fabric.KoreChain;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace Quest.Module.Services;

/// <summary>
/// EF-backed production attestation store. Every <see cref="SaveAsync"/>
/// computes the canonical SHA-256 hash and anchors it on KoreChain via
/// <see cref="IKoreChainClient.AnchorTamperLockAsync"/> before the signed
/// attestation is projected into the durable store. Anchoring failures
/// propagate — the harness must fail closed rather than accept an
/// unanchored training pass.
///
/// Unlike <see cref="KoreChainQuestTrainingAttestationStore"/>, the
/// coverage-query projection lives in the fabric database rather than a
/// process-local dictionary, so attestations written by parallel candidate
/// sessions are visible across replicas and survive restarts — the
/// contract required by <see cref="IQuestTrainingAttestationStore"/>.
/// </summary>
public sealed class EfQuestTrainingAttestationStore : IQuestTrainingAttestationStore
{
    private const string ArtifactType = "quest.training.attestation";

    private readonly FabricDbContext _db;
    private readonly IKoreChainClient _chainClient;
    private readonly ILogger<EfQuestTrainingAttestationStore> _logger;

    public EfQuestTrainingAttestationStore(
        FabricDbContext db,
        IKoreChainClient chainClient,
        ILogger<EfQuestTrainingAttestationStore> logger)
    {
        _db = db ?? throw new ArgumentNullException(nameof(db));
        _chainClient = chainClient ?? throw new ArgumentNullException(nameof(chainClient));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<TrainingAttestation> SaveAsync(
        TrainingAttestation attestation,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(attestation);

        var canonicalHash = KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(attestation);
        var artifactUri = KoreChainQuestTrainingAttestationStore.BuildArtifactUri(attestation);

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

        var row = await _db.QuestTrainingAttestations.FindAsync(
            new object[] { signed.CandidateOperatorId, signed.ScenarioId },
            cancellationToken).ConfigureAwait(false);

        if (row is null)
        {
            row = new QuestTrainingAttestationEntity
            {
                CandidateOperatorId = signed.CandidateOperatorId,
                ScenarioId = signed.ScenarioId,
            };
            _db.QuestTrainingAttestations.Add(row);
        }

        row.ShadowCampaignId = signed.ShadowCampaignId;
        row.Result = signed.Result.ToString();
        row.AssertionsJson = JsonSerializer.Serialize(signed.AssertionsExercised);
        row.ExecutedAtUtc = signed.ExecutedAt.ToUniversalTime();
        row.ValidUntilUtc = signed.ValidUntil.ToUniversalTime();
        row.FailureReason = signed.FailureReason;
        row.Signature = signed.Signature;
        row.AnchoredAtUtc = DateTime.UtcNow;

        await _db.SaveChangesAsync(cancellationToken).ConfigureAwait(false);
        return signed;
    }

    public async Task<TrainingAttestation?> GetAsync(
        string candidateOperatorId,
        string scenarioId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        ArgumentNullException.ThrowIfNull(scenarioId);

        var row = await _db.QuestTrainingAttestations
            .AsNoTracking()
            .FirstOrDefaultAsync(
                a => a.CandidateOperatorId == candidateOperatorId && a.ScenarioId == scenarioId,
                cancellationToken)
            .ConfigureAwait(false);

        return row is null ? null : ToAttestation(row);
    }

    public async Task<IReadOnlyList<TrainingAttestation>> ListByCandidateAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);

        var rows = await _db.QuestTrainingAttestations
            .AsNoTracking()
            .Where(a => a.CandidateOperatorId == candidateOperatorId)
            .ToListAsync(cancellationToken)
            .ConfigureAwait(false);

        IReadOnlyList<TrainingAttestation> snapshot = rows.Select(ToAttestation).ToArray();
        return snapshot;
    }

    private static TrainingAttestation ToAttestation(QuestTrainingAttestationEntity row)
    {
        var assertions = JsonSerializer.Deserialize<List<string>>(row.AssertionsJson) ?? new List<string>();
        var result = Enum.TryParse<TrainingResult>(row.Result, out var parsed)
            ? parsed
            : TrainingResult.Incomplete;

        return new TrainingAttestation(
            ScenarioId: row.ScenarioId,
            CandidateOperatorId: row.CandidateOperatorId,
            ShadowCampaignId: row.ShadowCampaignId,
            Result: result,
            AssertionsExercised: assertions,
            ExecutedAt: row.ExecutedAtUtc,
            ValidUntil: row.ValidUntilUtc,
            FailureReason: row.FailureReason,
            Signature: row.Signature);
    }
}
