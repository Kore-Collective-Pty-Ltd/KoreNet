using System.Reflection;
using FluentAssertions;
using KoreNet.OmegaEngine.EndState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.Omega777;

public sealed class Omega777ControlRegistryTests
{
    [Fact]
    public void Every_control_maps_onto_existing_catalogue_entries_without_changing_the_count()
    {
        var catalogue = OmegaCapabilityCatalogue.All();
        var ids = catalogue.Select(e => e.CatalogueId).ToHashSet(StringComparer.Ordinal);

        catalogue.Should().HaveCount(77);
        Omega777ControlRegistry.All.Select(c => c.ControlName).Should().BeEquivalentTo(
            ["OmegaSupreme", "OmegaSovereign", "OmegaAssurance", "OmegaEternal", "OmegaFinal"]);
        foreach (var control in Omega777ControlRegistry.All)
        {
            ids.Should().Contain(control.CatalogueId);
            ids.Should().Contain(control.RelatedCatalogueIds);
            control.EnforcementPoints.Should().NotBeEmpty();
            control.EvidenceRequirement.Should().NotBeNullOrWhiteSpace();
        }
    }

    [Fact]
    public void OmegaEngine_acceptance_tests_named_in_the_registry_exist()
    {
        var types = Assembly.GetExecutingAssembly().GetTypes().Select(t => t.Name).ToHashSet(StringComparer.Ordinal);
        var named = Omega777ControlRegistry.All.SelectMany(c => c.AcceptanceTests)
            .Where(t => t.StartsWith("KoreNet.OmegaEngine.Tests:", StringComparison.Ordinal))
            .Select(t => t.Split(':')[1])
            .ToList();

        named.Should().NotBeEmpty();
        types.Should().Contain(named);
    }
}
