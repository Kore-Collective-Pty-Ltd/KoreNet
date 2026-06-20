using Xunit;
using RegulatorPacks.Core;
using RegulatorPacks.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace RegulatorPacks.IntegrationTests;

public class PackBuildTests
{
    [Fact]
    public void FullPackLifecycle_Build_Complete_Verify()
    {
        var builder = new RegulatorPackBuilder(NullLogger<RegulatorPackBuilder>.Instance);
        var completion = new PackCompletionService(NullLogger<PackCompletionService>.Instance);

        var pack = builder.Build("ZA-US-001", "UETR-12345");
        Assert.Equal(6, pack.Sections.Count);

        pack = completion.CompleteSection(pack, "UetrTimeline", "timeline");
        pack = completion.CompleteSection(pack, "UVHistory", "uv-history");
        pack = completion.CompleteSection(pack, "ParitySnapshots", "parity");
        pack = completion.CompleteSection(pack, "SanctionsAMLFlags", "aml");
        pack = completion.CompleteSection(pack, "AuditProofs", "proofs");
        pack = completion.CompleteSection(pack, "MerkleProofs", "merkle");

        var result = completion.Verify(pack);
        Assert.True(result.IsComplete);
        Assert.Equal(6, result.CompletedSections);
    }
}
