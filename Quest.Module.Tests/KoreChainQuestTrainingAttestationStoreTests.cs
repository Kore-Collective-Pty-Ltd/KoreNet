using Common.Fabric.KoreChain;
using Microsoft.Extensions.Logging.Abstractions;
using Quest.Module.Services;
using Xunit;

namespace Quest.Module.Tests;

/// <summary>
/// xUnit coverage for <see cref="KoreChainQuestTrainingAttestationStore"/>.
///
/// Exercises the fail-closed anchoring contract: every <see cref="SaveAsync"/>
/// must call <see cref="IKoreChainClient.AnchorTamperLockAsync"/> with a
/// canonical attestation hash, populate the returned attestation's
/// <c>Signature</c> with <c>{AnchorHash}:{TxId}</c>, and propagate anchor
/// failures rather than silently persisting an unanchored attestation.
/// </summary>
public sealed class KoreChainQuestTrainingAttestationStoreTests
{
    private static TrainingAttestation NewAttestation(
        string candidate = "operator-001",
        string scenario = "plan.shadow-campaign-authoring") =>
        new(
            ScenarioId: scenario,
            CandidateOperatorId: candidate,
            ShadowCampaignId: "shadow-campaign-abcd1234",
            Result: TrainingResult.Passed,
            AssertionsExercised: new[] { "assertion-a", "assertion-b" },
            ExecutedAt: new DateTime(2025, 11, 15, 12, 0, 0, DateTimeKind.Utc),
            ValidUntil: new DateTime(2026, 2, 13, 12, 0, 0, DateTimeKind.Utc));

    [Fact]
    public async Task SaveAsync_anchors_on_chain_and_enriches_signature()
    {
        var fake = new FakeKoreChainClient();
        var store = new KoreChainQuestTrainingAttestationStore(fake, NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);
        var attestation = NewAttestation();

        var signed = await store.SaveAsync(attestation);

        Assert.Single(fake.AnchorCalls);
        var call = fake.AnchorCalls[0];
        Assert.Equal(attestation.ShadowCampaignId, call.Uetr);
        Assert.Equal(attestation.ScenarioId, call.Pid);
        Assert.Equal(attestation.CandidateOperatorId, call.KoreId);
        Assert.Single(call.Artifacts);
        Assert.Equal("quest.training.attestation", call.Artifacts[0].Type);
        Assert.Equal(
            $"quest://training-attestation/{attestation.CandidateOperatorId}/{attestation.ScenarioId}",
            call.Artifacts[0].Uri);
        Assert.False(string.IsNullOrWhiteSpace(call.Artifacts[0].Hash));
        Assert.Matches("^[0-9a-f]{64}$", call.Artifacts[0].Hash);

        Assert.Equal($"{FakeKoreChainClient.StubAnchorHash}:{FakeKoreChainClient.StubTxId}", signed.Signature);
        // Every other field is preserved.
        Assert.Equal(attestation.ScenarioId, signed.ScenarioId);
        Assert.Equal(attestation.CandidateOperatorId, signed.CandidateOperatorId);
        Assert.Equal(attestation.Result, signed.Result);
    }

    [Fact]
    public async Task SaveAsync_fails_closed_when_anchor_throws()
    {
        var fake = new FakeKoreChainClient { FailOnAnchor = true };
        var store = new KoreChainQuestTrainingAttestationStore(fake, NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);
        var attestation = NewAttestation();

        await Assert.ThrowsAsync<InvalidOperationException>(() => store.SaveAsync(attestation));

        // Nothing cached if anchoring failed.
        var fetched = await store.GetAsync(attestation.CandidateOperatorId, attestation.ScenarioId);
        Assert.Null(fetched);
    }

    [Fact]
    public async Task SaveAsync_rejects_null_attestation()
    {
        var store = new KoreChainQuestTrainingAttestationStore(
            new FakeKoreChainClient(),
            NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);

        await Assert.ThrowsAsync<ArgumentNullException>(() => store.SaveAsync(null!));
    }

    [Fact]
    public async Task GetAsync_returns_most_recent_saved_attestation_from_projection_cache()
    {
        var fake = new FakeKoreChainClient();
        var store = new KoreChainQuestTrainingAttestationStore(fake, NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);

        var first = await store.SaveAsync(NewAttestation() with { ExecutedAt = new DateTime(2025, 1, 1, 0, 0, 0, DateTimeKind.Utc) });
        var second = await store.SaveAsync(NewAttestation() with { ExecutedAt = new DateTime(2025, 6, 1, 0, 0, 0, DateTimeKind.Utc) });

        var fetched = await store.GetAsync(first.CandidateOperatorId, first.ScenarioId);
        Assert.NotNull(fetched);
        Assert.Equal(second.ExecutedAt, fetched!.ExecutedAt);
    }

    [Fact]
    public async Task GetAsync_returns_null_for_unknown_pair()
    {
        var store = new KoreChainQuestTrainingAttestationStore(
            new FakeKoreChainClient(),
            NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);

        var fetched = await store.GetAsync("unknown-operator", "unknown-scenario");
        Assert.Null(fetched);
    }

    [Fact]
    public async Task ListByCandidateAsync_returns_all_signed_attestations_for_candidate()
    {
        var fake = new FakeKoreChainClient();
        var store = new KoreChainQuestTrainingAttestationStore(fake, NullLogger<KoreChainQuestTrainingAttestationStore>.Instance);

        await store.SaveAsync(NewAttestation(candidate: "alice", scenario: "plan.shadow-campaign-authoring"));
        await store.SaveAsync(NewAttestation(candidate: "alice", scenario: "execute.arm-corridor"));
        await store.SaveAsync(NewAttestation(candidate: "bob", scenario: "plan.shadow-campaign-authoring"));

        var aliceList = await store.ListByCandidateAsync("alice");
        var bobList = await store.ListByCandidateAsync("bob");

        Assert.Equal(2, aliceList.Count);
        Assert.All(aliceList, a => Assert.Equal("alice", a.CandidateOperatorId));
        Assert.All(aliceList, a => Assert.False(string.IsNullOrEmpty(a.Signature)));

        Assert.Single(bobList);
        Assert.Equal("bob", bobList[0].CandidateOperatorId);
    }

    [Fact]
    public void ComputeCanonicalHash_is_deterministic_for_equal_attestations()
    {
        var a = NewAttestation();
        var b = NewAttestation();

        Assert.Equal(
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(a),
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(b));
    }

    [Fact]
    public void ComputeCanonicalHash_differs_when_any_field_differs()
    {
        var baseline = NewAttestation();
        Assert.NotEqual(
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline),
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline with { ScenarioId = "different" }));
        Assert.NotEqual(
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline),
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline with { Result = TrainingResult.Failed }));
        Assert.NotEqual(
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline),
            KoreChainQuestTrainingAttestationStore.ComputeCanonicalHash(baseline with { ExecutedAt = baseline.ExecutedAt.AddSeconds(1) }));
    }

    [Fact]
    public void Ctor_rejects_null_dependencies()
    {
        Assert.Throws<ArgumentNullException>(() =>
            new KoreChainQuestTrainingAttestationStore(null!, NullLogger<KoreChainQuestTrainingAttestationStore>.Instance));
        Assert.Throws<ArgumentNullException>(() =>
            new KoreChainQuestTrainingAttestationStore(new FakeKoreChainClient(), null!));
    }

    private sealed class FakeKoreChainClient : IKoreChainClient
    {
        public const string StubAnchorHash = "0xTEST_ANCHOR_HASH";
        public const string StubTxId = "0xTEST_TX_ID";

        public List<AnchorRequest> AnchorCalls { get; } = new();
        public bool FailOnAnchor { get; set; }

        public Task<AnchorResult> AnchorTamperLockAsync(AnchorRequest request, CancellationToken ct = default)
        {
            AnchorCalls.Add(request);
            if (FailOnAnchor)
            {
                throw new InvalidOperationException("Simulated KoreChain anchor failure.");
            }

            return Task.FromResult(new AnchorResult(
                AnchorHash: StubAnchorHash,
                TxId: StubTxId,
                Timestamp: DateTimeOffset.UtcNow,
                Network: "KoreChain.Test",
                CertificateJson: null));
        }

        public Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
            => Task.CompletedTask;
    }
}
