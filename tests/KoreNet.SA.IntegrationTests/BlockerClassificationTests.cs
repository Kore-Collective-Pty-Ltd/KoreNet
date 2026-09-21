using FluentAssertions;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using Xunit;

namespace KoreNet.SA.IntegrationTests;

public class BlockerClassificationTests
{
    [Fact]
    public void AllBlockerClassifications_AreDefined()
    {
        var values = Enum.GetValues<BlockerClassification>();
        values.Should().HaveCount(10);
        values.Should().Contain(BlockerClassification.ValidComplianceHold);
        values.Should().Contain(BlockerClassification.GlSuspense);
        values.Should().Contain(BlockerClassification.BankReturn);
        values.Should().Contain(BlockerClassification.ValueDateWindow);
        values.Should().Contain(BlockerClassification.ChannelSyncFailure);
        values.Should().Contain(BlockerClassification.TreasuryLimit);
        values.Should().Contain(BlockerClassification.PostingDelayBank);
        values.Should().Contain(BlockerClassification.DataIntegrityError);
        values.Should().Contain(BlockerClassification.NodeDeskPending);
        values.Should().Contain(BlockerClassification.NodeDeskRejected);
    }

    [Fact]
    public void NoUnknownBlockerState_Exists()
    {
        var names = Enum.GetNames<BlockerClassification>();
        names.Should().NotContain("Unknown");
        names.Should().NotContain("UNKNOWN");
    }
}
