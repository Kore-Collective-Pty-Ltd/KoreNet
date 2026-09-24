using Xunit;
using RegulatorPacks.Core;
using RegulatorPacks.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace RegulatorPacks.UnitTests;

public class RegulatorPackTests
{
    [Fact]
    public void Build_CreatesPackWithAllSections()
    {
        var builder = new RegulatorPackBuilder(NullLogger<RegulatorPackBuilder>.Instance);
        var pack = builder.Build("ZA-US-001", "UETR-12345");
        Assert.Equal(6, pack.Sections.Count);
        Assert.All(pack.Sections, s => Assert.Equal("Pending", s.Status));
    }

    [Fact]
    public void CompleteSection_UpdatesSectionStatus()
    {
        var builder = new RegulatorPackBuilder(NullLogger<RegulatorPackBuilder>.Instance);
        var completion = new PackCompletionService(NullLogger<PackCompletionService>.Instance);
        var pack = builder.Build("ZA-US-001", "UETR-12345");
        var updated = completion.CompleteSection(pack, "UetrTimeline", "timeline-evidence");
        var section = updated.Sections.First(s => s.Name == "UetrTimeline");
        Assert.Equal("Completed", section.Status);
    }

    [Fact]
    public void Verify_DetectsIncompleteSections()
    {
        var builder = new RegulatorPackBuilder(NullLogger<RegulatorPackBuilder>.Instance);
        var completion = new PackCompletionService(NullLogger<PackCompletionService>.Instance);
        var pack = builder.Build("ZA-US-001", "UETR-12345");
        var result = completion.Verify(pack);
        Assert.False(result.IsComplete);
        Assert.Equal(6, result.IncompleteSections.Count);
    }

    [Fact]
    public void Verify_AllComplete_ReturnsTrue()
    {
        var builder = new RegulatorPackBuilder(NullLogger<RegulatorPackBuilder>.Instance);
        var completion = new PackCompletionService(NullLogger<PackCompletionService>.Instance);
        var pack = builder.Build("ZA-US-001", "UETR-12345");
        foreach (var section in pack.Sections)
            pack = completion.CompleteSection(pack, section.Name, "evidence");
        var result = completion.Verify(pack);
        Assert.True(result.IsComplete);
        Assert.Equal(0, result.IncompleteSections.Count);
    }
}
