using Common.Fabric.ObserverNode.Models;
using Common.Fabric.ObserverNode.Services;
using Xunit;

namespace Common.Fabric.Tests.ObserverNode;

public sealed class CorroborationServiceTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    private static ObservedEvidence Evidence(
        string id,
        ProvenanceClass provenance,
        string observer,
        string subject = "uetr-1",
        EvidenceKind kind = EvidenceKind.PaymentStatusMessage,
        string status = "settled") =>
        new(id, observer, subject, kind, "SRCBBIC0", provenance, new string('b', 64),
            Now, Now.AddSeconds(5), "iso20022-pacs", $"raw://{id}")
        {
            Facts = new Dictionary<string, string> { ["status"] = status },
        };

    private static async Task<CorroborationReport> Report(params ObservedEvidence[] evidence)
    {
        var store = new InMemoryObservedEvidenceStore();
        foreach (var e in evidence)
            await store.AppendAsync(e);
        return await new CorroborationService(store).FindCorroborationAsync("uetr-1");
    }

    [Fact]
    public async Task BankRecordPlusIndependentObserver_IsIndependent()
    {
        var report = await Report(
            Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed"),
            Evidence("obs-1", ProvenanceClass.IndependentObserver, "observer-node-za"));

        Assert.Equal(CorroborationVerdict.Independent, report.Verdict);
        Assert.Contains(ProvenanceClass.BankOriginated, report.CorroboratingProvenanceClasses);
        Assert.Contains(ProvenanceClass.IndependentObserver, report.CorroboratingProvenanceClasses);
        Assert.Empty(report.Conflicts);
    }

    [Fact]
    public async Task TwoInternalProjections_AreInternalOnly()
    {
        var report = await Report(
            Evidence("int-1", ProvenanceClass.InternalProjection, "ledger-worker-1"),
            Evidence("int-2", ProvenanceClass.InternalProjection, "ledger-worker-2"));

        Assert.Equal(CorroborationVerdict.InternalOnly, report.Verdict);
        Assert.Empty(report.CorroboratingProvenanceClasses);
    }

    [Fact]
    public async Task ConflictingStatus_IsConflicting_EvenWhenIndependent()
    {
        var report = await Report(
            Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed", status: "settled"),
            Evidence("obs-1", ProvenanceClass.IndependentObserver, "observer-node-za", status: "rejected"));

        Assert.Equal(CorroborationVerdict.Conflicting, report.Verdict);
        var conflict = Assert.Single(report.Conflicts);
        Assert.Equal("status", conflict.FactKey);
        Assert.Equal("settled", conflict.FirstValue);
        Assert.Equal("rejected", conflict.SecondValue);
    }

    [Fact]
    public async Task BankRecordPlusInternalProjection_IsSingleSource_NotIndependent()
    {
        // An internal projection agreeing with the bank is agreement, not
        // independence — a KoreNet-hosted worker reading its own record is
        // not a second confirmation.
        var report = await Report(
            Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed"),
            Evidence("int-1", ProvenanceClass.InternalProjection, "ledger-worker-1"));

        Assert.Equal(CorroborationVerdict.SingleSource, report.Verdict);
    }

    [Fact]
    public async Task AgentSelfReportNeverCorroborates()
    {
        var report = await Report(
            Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed"),
            Evidence("self-1", ProvenanceClass.AgentSelfReport, "agent-node-1"));

        Assert.Equal(CorroborationVerdict.SingleSource, report.Verdict);
        Assert.DoesNotContain(ProvenanceClass.AgentSelfReport, report.CorroboratingProvenanceClasses);
    }

    [Fact]
    public async Task IndependentObserversAlone_AreSingleSource_WithoutBankOrigin()
    {
        // Two external observers agreeing is real corroboration between
        // independent origins, but Independent still requires the bank's own
        // assertion — report keeps the nuance visible.
        var report = await Report(
            Evidence("obs-1", ProvenanceClass.IndependentObserver, "observer-node-za"),
            Evidence("obs-2", ProvenanceClass.IndependentObserver, "observer-node-nl"));

        Assert.Equal(CorroborationVerdict.SingleSource, report.Verdict);
        // Same provenance class cannot corroborate itself.
        Assert.Empty(report.CorroboratingProvenanceClasses);
    }

    [Fact]
    public async Task SingleBankRecord_IsSingleSource()
    {
        var report = await Report(
            Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed"));

        Assert.Equal(CorroborationVerdict.SingleSource, report.Verdict);
        Assert.Equal(new[] { ProvenanceClass.BankOriginated }, report.ProvenanceClassesPresent);
    }

    [Fact]
    public async Task NoEvidence_IsSingleSource_WithEmptyReport()
    {
        var store = new InMemoryObservedEvidenceStore();
        var report = await new CorroborationService(store).FindCorroborationAsync("uetr-unknown");

        Assert.Equal(CorroborationVerdict.SingleSource, report.Verdict);
        Assert.Empty(report.Observations);
    }

    [Fact]
    public async Task ComparableFactsDelegate_RestrictsWhatCountsAsConflict()
    {
        var store = new InMemoryObservedEvidenceStore();
        var bank = Evidence("bank-1", ProvenanceClass.BankOriginated, "bank-feed") with
        {
            Facts = new Dictionary<string, string> { ["status"] = "settled", ["memo"] = "bank-copy" },
        };
        var observer = Evidence("obs-1", ProvenanceClass.IndependentObserver, "observer-node-za") with
        {
            Facts = new Dictionary<string, string> { ["status"] = "settled", ["memo"] = "observer-note" },
        };
        await store.AppendAsync(bank);
        await store.AppendAsync(observer);

        // Default extraction compares every fact — the memo difference conflicts.
        var strict = await new CorroborationService(store).FindCorroborationAsync("uetr-1");
        Assert.Equal(CorroborationVerdict.Conflicting, strict.Verdict);

        // Kind declares only "status" as normative — the annotation cannot
        // manufacture a conflict and independence holds.
        var statusOnly = await new CorroborationService(
            store,
            e => e.Facts.Where(kv => kv.Key == "status")
                    .ToDictionary(kv => kv.Key, kv => kv.Value))
            .FindCorroborationAsync("uetr-1");
        Assert.Equal(CorroborationVerdict.Independent, statusOnly.Verdict);
    }
}
