using Common.Fabric.ObserverNode.Models;
using Common.Fabric.ObserverNode.Services;
using Xunit;

namespace Common.Fabric.Tests.ObserverNode;

public sealed class InMemoryObservedEvidenceStoreTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    private static ObservedEvidence Evidence(
        string id,
        string subject = "uetr-1",
        string observer = "obs-1",
        EvidenceKind kind = EvidenceKind.BankStatementLine,
        ProvenanceClass provenance = ProvenanceClass.BankOriginated,
        DateTimeOffset? captured = null,
        string channel = "swift-mt",
        IReadOnlyDictionary<string, string>? facts = null) =>
        new(id, observer, subject, kind, "SRCBBIC0", provenance, new string('a', 64),
            captured ?? Now, Now.AddSeconds(5), channel, $"raw://{id}")
        {
            Facts = facts ?? new Dictionary<string, string> { ["status"] = "settled" },
        };

    [Fact]
    public async Task Append_StoresRecordQueryableBySubject()
    {
        var store = new InMemoryObservedEvidenceStore();
        var evidence = Evidence("o-1");

        var stored = await store.AppendAsync(evidence);
        var results = await store.QueryAsync(new ObservationQuery(SubjectRef: "uetr-1"));

        Assert.Same(evidence, stored);
        Assert.Single(results);
        Assert.Equal("o-1", results[0].ObservationId);
    }

    [Fact]
    public async Task Append_SameIdTwice_IsIdempotent()
    {
        var store = new InMemoryObservedEvidenceStore();
        var evidence = Evidence("o-1");

        var first = await store.AppendAsync(evidence);
        var second = await store.AppendAsync(evidence with { }); // identical re-delivery
        var all = await store.QueryAsync(new ObservationQuery());

        Assert.Same(first, second);
        Assert.Single(all);
    }

    [Fact]
    public async Task Append_SameIdWithDifferentContent_FailsClosed()
    {
        var store = new InMemoryObservedEvidenceStore();
        await store.AppendAsync(Evidence("o-1"));

        var tampered = Evidence("o-1", subject: "uetr-2"); // same id, different content

        await Assert.ThrowsAsync<InvalidOperationException>(() => store.AppendAsync(tampered));
        Assert.Single(await store.QueryAsync(new ObservationQuery()));
    }

    [Fact]
    public async Task Append_InvalidRecord_IsRejected()
    {
        var store = new InMemoryObservedEvidenceStore();
        var invalid = Evidence("o-1") with { PayloadHash = "not-a-hash" };

        await Assert.ThrowsAsync<ArgumentException>(() => store.AppendAsync(invalid));
    }

    [Fact]
    public async Task Query_FiltersByObserverKindAndTimeRange()
    {
        var store = new InMemoryObservedEvidenceStore();
        await store.AppendAsync(Evidence("o-1", observer: "obs-1", captured: Now.AddMinutes(-30)));
        await store.AppendAsync(Evidence("o-2", observer: "obs-2",
            kind: EvidenceKind.PaymentStatusMessage, captured: Now.AddMinutes(-10)));
        await store.AppendAsync(Evidence("o-3", observer: "obs-1", captured: Now.AddMinutes(-5)));

        var byObserver = await store.QueryAsync(new ObservationQuery(ObserverId: "obs-1"));
        Assert.Equal(2, byObserver.Count);

        var byKind = await store.QueryAsync(new ObservationQuery(Kind: EvidenceKind.PaymentStatusMessage));
        Assert.Single(byKind);
        Assert.Equal("o-2", byKind[0].ObservationId);

        var byRange = await store.QueryAsync(new ObservationQuery(
            FromCapturedUtc: Now.AddMinutes(-20), ToCapturedUtc: Now));
        Assert.Equal(2, byRange.Count);
        Assert.Equal("o-2", byRange[0].ObservationId); // ordered by captured time
        Assert.Equal("o-3", byRange[1].ObservationId);
    }

    [Fact]
    public async Task Store_ExposesNoMutationPaths()
    {
        var store = new InMemoryObservedEvidenceStore();
        await store.AppendAsync(Evidence("o-1"));

        // Append-only contract: the only way back in is AppendAsync + QueryAsync.
        var contract = typeof(Common.Fabric.ObserverNode.Interfaces.IObservedEvidenceStore);
        Assert.Equal(
            new[] { "AppendAsync", "QueryAsync" },
            contract.GetMethods().Select(m => m.Name).Order().ToArray());
    }
}
