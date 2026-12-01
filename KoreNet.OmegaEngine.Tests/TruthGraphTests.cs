using FluentAssertions;
using KoreNet.OmegaEngine.TruthMesh;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class TruthGraphTests
{
    private static TruthObject Obj(
        string eventId,
        string txn,
        decimal amount = 100m,
        string[]? deps = null,
        DateTimeOffset? validFrom = null) => new(
        Version: 1, EventId: eventId, TransactionId: txn,
        InstitutionId: "fnb", AccountRef: "a1", LedgerRef: "l1",
        Asset: "ZAR", Currency: "ZAR", Amount: amount,
        Jurisdiction: "ZA", SourceAuthority: "stmt",
        EvidenceRefs: [], Provenance: [], IdentityRefs: [],
        ValidFrom: validFrom ?? new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero),
        RecordedAt: DateTimeOffset.UtcNow,
        Reconciliation: ReconciliationStatus.Unreconciled,
        Finality: FinalityStatus.Instructed,
        LiquidityClassification: "unverified",
        DependencyRefs: deps ?? [], CascadeRefs: [], SealRefs: [], GenesisAnchorRefs: []);

    [Fact]
    public void Dimension_index_returns_sharing_objects()
    {
        var g = new TruthGraph();
        g.Add(Obj("e1", "t1"));
        g.Add(Obj("e2", "t2"));
        g.ByDimension("institution", "fnb").Should().HaveCount(2);
        g.ByDimension("asset", "ZAR").Should().HaveCount(2);
    }

    [Fact]
    public void Dependency_traversal_is_transitive_and_reports_cycles()
    {
        var g = new TruthGraph();
        g.Add(Obj("a", "ta", deps: ["b"]));
        g.Add(Obj("b", "tb", deps: ["c"]));
        g.Add(Obj("c", "tc"));
        var (reachable, cycles) = g.DependenciesOf("a");
        reachable.Should().BeEquivalentTo(["b", "c"]);
        cycles.Should().BeEmpty();

        var g2 = new TruthGraph();
        g2.Add(Obj("x", "tx", deps: ["y"]));
        g2.Add(Obj("y", "ty", deps: ["x"]));
        var (_, c2) = g2.DependenciesOf("x");
        c2.Should().NotBeEmpty();
    }

    [Fact]
    public void Conflicts_flags_divergent_facts_for_one_transaction()
    {
        var g = new TruthGraph();
        g.Add(Obj("e1", "same-txn", amount: 100m));
        g.Add(Obj("e2", "same-txn", amount: 999m));
        var conflicts = g.Conflicts();
        conflicts.Should().ContainSingle(c => c.Dimension == "asset" && c.TransactionId == "same-txn");
    }

    [Fact]
    public void Same_event_new_version_is_evolution_not_conflict()
    {
        var g = new TruthGraph();
        var v1 = Obj("e1", "t1", amount: 100m);
        var v2 = v1 with { Version = 2, Amount = 150m };
        g.Add(v1);
        g.Add(v2);
        g.Conflicts().Should().BeEmpty("same EventId evolving is history, not conflict");
    }

    [Fact]
    public void ReconstructAt_returns_latest_version_at_or_before_instant()
    {
        var t0 = new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);
        var g = new TruthGraph();
        g.Add(Obj("e1", "t1", validFrom: t0));
        g.Add(Obj("e1", "t1") with { Version = 2, Amount = 77m, ValidFrom = t0.AddDays(5) });
        g.Add(Obj("e2", "t2", validFrom: t0.AddDays(10)));

        var at = g.ReconstructAt(t0.AddDays(6));
        at.Should().ContainSingle(o => o.EventId == "e1" && o.Version == 2 && o.Amount == 77m);
        at.Should().NotContain(o => o.EventId == "e2", "e2 did not exist yet at t0+6d");
    }
}
