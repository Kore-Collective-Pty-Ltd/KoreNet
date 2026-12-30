using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using FluentAssertions;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Orchestration;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class ClosedLoopTests
{
    private sealed class FakeAnchor : IChainAnchorSubmitter
    {
        public bool Land = true;
        public string? LastHash;
        public Task<ChainAnchorResult?> SubmitAnchorAsync(string h, string tx, CancellationToken ct = default)
        {
            LastHash = h;
            return Task.FromResult<ChainAnchorResult?>(Land ? new("0xabc", 777, 12, "korechain") : null);
        }
    }

    private sealed class StubServiceProvider : IServiceProvider
    {
        public object? GetService(Type serviceType) => null;
    }

    private static ClosedLoopOrchestrator Loop(ICascadeStore store, FakeAnchor anchor) =>
        new(new CascadeEngine(store, new DomainCascadeHandler(new HarmonicSealService())),
            new CascadeDefinitionRegistry(CascadeDefinitions.All()),
            new HarmonicSealService(), anchor, new StubServiceProvider());

    private static CascadeEvent SettlementEvent(string id) => new(
        id, null, "c1", CascadeFamily.Settlement, "payload://p",
        ["originating_debit_confirmed", "settlement_system_finality",
         "beneficiary_credit_confirmed", "funds_availability_attested"],
        DateTimeOffset.UtcNow);

    [Fact]
    public async Task Completed_settlement_cascade_seals_and_anchors()
    {
        var anchor = new FakeAnchor();
        var report = await Loop(new InMemoryCascadeStore(), anchor)
            .RunAsync(CascadeFamily.Settlement, SettlementEvent("e1"));

        report.Outcome.Should().Be("COMPLETE_ANCHORED");
        report.SealCommitment.Should().HaveLength(64);
        anchor.LastHash.Should().Be(report.SealCommitment,
            "the anchored hash is the seal commitment, nothing else");
        report.AnchorBlock.Should().Be(777);
    }

    [Fact]
    public async Task Unlanded_anchor_reports_unanchored_not_final()
    {
        var anchor = new FakeAnchor { Land = false };
        var report = await Loop(new InMemoryCascadeStore(), anchor)
            .RunAsync(CascadeFamily.Settlement, SettlementEvent("e2"));

        report.Outcome.Should().Be("UNANCHORED");
        report.AnchorTxHash.Should().BeNull(
            "a failed anchor produces no receipt — never a synthesised hash");
    }

    [Fact]
    public async Task Failed_cascade_never_reaches_sealing()
    {
        var anchor = new FakeAnchor();
        var report = await Loop(new InMemoryCascadeStore(), anchor)
            .RunAsync(CascadeFamily.Settlement,
                SettlementEvent("e3") with { EvidenceRefs = [] });

        report.Outcome.Should().Be("CASCADE_FAILED");
        report.SealCommitment.Should().BeNull();
        anchor.LastHash.Should().BeNull("no seal means nothing to anchor");
    }

    [Fact]
    public async Task Sparse_event_with_null_evidence_fails_closed_never_throws()
    {
        // System.Text.Json leaves positional record members null when the client
        // omits them — observed as an unhandled 500 in production (2026-12-30).
        // The correct posture: fail closed inside cascade logic, never throw.
        var anchor = new FakeAnchor();
        var sparse = SettlementEvent("e4") with { EvidenceRefs = null! };
        var report = await Loop(new InMemoryCascadeStore(), anchor)
            .RunAsync(CascadeFamily.Settlement, sparse);

        report.Outcome.Should().Be("CASCADE_FAILED",
            "a sparse event carries no finality evidence and must not settle");
        anchor.LastHash.Should().BeNull();
    }
}
