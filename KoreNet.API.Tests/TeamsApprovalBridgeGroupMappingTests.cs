using KoreNet.API.Controllers;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TeamsApprovalBridgeGroupMappingTests
{
    private const string Prefix = "Teams:ApprovalBridge:GroupObjectIds:";
    private const string TreasuryObjectId = "11111111-2222-3333-4444-555555555555";

    private static IConfiguration Configuration(Dictionary<string, string?> values) =>
        new ConfigurationBuilder().AddInMemoryCollection(values).Build();

    [Fact]
    public void PlaceholderKeysDisableTheWholeMapping()
    {
        var configuration = Configuration(new Dictionary<string, string?>
        {
            [Prefix + "REPLACE_WITH_TREASURY_GROUP_OBJECT_ID"] = "Treasury Exec Approvers",
            [Prefix + TreasuryObjectId] = "Compliance Exec Approvers",
        });

        var mapping = TeamsApprovalBridgeController.ResolveGroupObjectIds(configuration, out var rejected);

        Assert.Equal(1, rejected);
        Assert.Empty(mapping);
    }

    [Theory]
    [InlineData("00000000-0000-0000-0000-000000000000", "Treasury Exec Approvers")]
    [InlineData(TreasuryObjectId, "")]
    public void EmptyObjectIdsOrGroupNamesAreRejected(string key, string value)
    {
        var configuration = Configuration(new Dictionary<string, string?> { [Prefix + key] = value });

        var mapping = TeamsApprovalBridgeController.ResolveGroupObjectIds(configuration, out var rejected);

        Assert.Equal(1, rejected);
        Assert.Empty(mapping);
    }

    [Fact]
    public void RealObjectIdKeysAreMapped()
    {
        var configuration = Configuration(new Dictionary<string, string?>
        {
            [Prefix + TreasuryObjectId] = "Treasury Exec Approvers",
        });

        var mapping = TeamsApprovalBridgeController.ResolveGroupObjectIds(configuration, out var rejected);

        Assert.Equal(0, rejected);
        Assert.Equal("Treasury Exec Approvers", mapping[TreasuryObjectId.ToUpperInvariant()]);
    }

    [Fact]
    public void MissingMappingIsEmpty()
    {
        var mapping = TeamsApprovalBridgeController.ResolveGroupObjectIds(
            Configuration(new Dictionary<string, string?>()), out var rejected);

        Assert.Equal(0, rejected);
        Assert.Empty(mapping);
    }
}
