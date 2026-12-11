using FluentAssertions;
using KoreNet.OmegaEngine.EndState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// The optional graph / external-dependency surfaces must project the
/// catalogue and evaluated report faithfully — every edge carries the
/// dependency's real evaluated state and every blocker attributes to the
/// entries it actually holds.
/// </summary>
public class OmegaGraphProjectionTests
{
    private static OmegaEndStateReport Entry(
        string id, OmegaEndState state,
        IReadOnlyList<string>? blockers = null,
        OmegaEndState? internalAttainment = null) =>
        new(id, id + "-name", OmegaTier.Omega20, state,
            internalAttainment ?? state,
            [], blockers ?? [], [], [],
            OmegaEvidenceVerification.Verified);

    private static OmegaConvergenceReport Report(params OmegaEndStateReport[] entries) =>
        new(entries, entries.All(e => e.State == OmegaEndState.Certified),
            entries.Count(e => e.State == OmegaEndState.Certified), entries.Length,
            entries.SelectMany(e => e.ExternalBlockers).Distinct().ToList(), []);

    [Fact]
    public void Build_maps_every_catalogue_entry_to_a_node_with_its_evaluated_state()
    {
        var catalogue = OmegaCapabilityCatalogue.All();
        var report = Report(catalogue.Select(c =>
            Entry(c.CatalogueId, OmegaEndState.Certified)).ToArray());

        var graph = OmegaGraphProjection.Build(catalogue, report);

        graph.Nodes.Should().HaveCount(catalogue.Count);
        graph.Nodes.Should().OnlyContain(n => n.State == OmegaEndState.Certified);
        graph.Nodes.Select(n => n.CatalogueId).Should()
            .BeEquivalentTo(catalogue.Select(c => c.CatalogueId));
    }

    [Fact]
    public void Build_emits_one_edge_per_declared_dependency_with_the_deps_state()
    {
        var report = Report(
            Entry("OMEGA-04", OmegaEndState.Operational),
            Entry("OMEGA-A16", OmegaEndState.Certified),
            Entry("OMEGA-A17", OmegaEndState.Deployed));
        var catalogue = OmegaCapabilityCatalogue.All()
            .Where(c => c.CatalogueId is "OMEGA-A17" or "OMEGA-04" or "OMEGA-A16").ToList();

        var graph = OmegaGraphProjection.Build(catalogue, report);

        graph.Edges.Should().BeEquivalentTo(new[]
        {
            new OmegaGraphEdge("OMEGA-04", "OMEGA-A17", OmegaEndState.Operational),
            new OmegaGraphEdge("OMEGA-A16", "OMEGA-A17", OmegaEndState.Certified),
        });
    }

    [Fact]
    public void Build_reports_null_state_for_dependencies_outside_the_evaluated_set()
    {
        var report = Report(Entry("OMEGA-A17", OmegaEndState.Implemented));
        var catalogue = OmegaCapabilityCatalogue.All()
            .Where(c => c.CatalogueId == "OMEGA-A17").ToList();

        var graph = OmegaGraphProjection.Build(catalogue, report);

        graph.Edges.Should().OnlyContain(e => !e.DependencyState.HasValue);
    }

    [Fact]
    public void BuildBlockers_deduplicates_and_attributes_each_blocker_to_affected_entries()
    {
        var report = Report(
            Entry("OMEGA-01", OmegaEndState.ExternalDependencyBlocked, ["bank-x-confirm"]),
            Entry("OMEGA-02", OmegaEndState.ExternalDependencyBlocked, ["bank-x-confirm", "vendor-y-api"],
                internalAttainment: OmegaEndState.Operational),
            Entry("OMEGA-03", OmegaEndState.Certified));

        var groups = OmegaGraphProjection.BuildBlockers(report);

        groups.Should().HaveCount(2);
        var bankX = groups.Should().ContainSingle(g => g.Blocker == "bank-x-confirm").Subject;
        bankX.AffectedCount.Should().Be(2);
        bankX.Affected.Select(a => a.CatalogueId).Should().BeEquivalentTo("OMEGA-01", "OMEGA-02");
        bankX.Affected.Should().ContainSingle(a => a.CatalogueId == "OMEGA-02")
            .Which.InternalAttainment.Should().Be(OmegaEndState.Operational);
        groups.Should().ContainSingle(g => g.Blocker == "vendor-y-api")
            .Which.Affected.Should().ContainSingle(a => a.CatalogueId == "OMEGA-02");
    }

    [Fact]
    public void BuildBlockers_returns_empty_when_no_entry_reports_a_blocker()
    {
        var report = Report(Entry("OMEGA-01", OmegaEndState.Certified));

        OmegaGraphProjection.BuildBlockers(report).Should().BeEmpty();
    }
}
