using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class TeamsRoutingPolicyTests
{
    private readonly TeamsRoutingPolicy _routingPolicy;
    private readonly TeamsOptions _options;

    public TeamsRoutingPolicyTests()
    {
        _options = new TeamsOptions
        {
            Graph = new TeamsGraphOptions
            {
                TeamId = "team-123",
                Channels = new TeamsChannelOptions
                {
                    Ops = "channel-ops",
                    Treasury = "channel-treasury",
                    Compliance = "channel-compliance",
                    BankEscalations = "channel-bank-escalations",
                    Fnb = "channel-fnb",
                    Capitec = "channel-capitec",
                    Absa = "channel-absa",
                    StandardBank = "channel-standardbank",
                    Nedbank = "channel-nedbank"
                },
                AllowListBanks = new List<string> { "FNB", "CAPITEC", "ABSA", "STANDARDBANK", "NEDBANK" }
            }
        };

        _routingPolicy = new TeamsRoutingPolicy(Options.Create(_options));
    }

    [Theory]
    [InlineData("FNB", "channel-fnb")]
    [InlineData("CAPITEC", "channel-capitec")]
    [InlineData("ABSA", "channel-absa")]
    [InlineData("STANDARDBANK", "channel-standardbank")]
    [InlineData("NEDBANK", "channel-nedbank")]
    public void GetChannelForBank_ReturnsCorrectBankChannel(string bank, string expectedChannel)
    {
        var result = _routingPolicy.GetChannelForBank(bank);
        Assert.Equal(expectedChannel, result);
    }

    [Theory]
    [InlineData("fnb", "channel-fnb")]
    [InlineData("Fnb", "channel-fnb")]
    [InlineData("capitec", "channel-capitec")]
    public void GetChannelForBank_IsCaseInsensitive(string bank, string expectedChannel)
    {
        var result = _routingPolicy.GetChannelForBank(bank);
        Assert.Equal(expectedChannel, result);
    }

    [Theory]
    [InlineData("UNKNOWN_BANK")]
    [InlineData("BARCLAYS")]
    [InlineData("")]
    public void GetChannelForBank_ReturnsFallbackForUnknownBank(string bank)
    {
        var result = _routingPolicy.GetChannelForBank(bank);
        Assert.Equal("channel-bank-escalations", result);
    }

    [Fact]
    public void GetOpsChannel_ReturnsOpsChannel()
    {
        var result = _routingPolicy.GetOpsChannel();
        Assert.Equal("channel-ops", result);
    }

    [Fact]
    public void GetTreasuryChannel_ReturnsTreasuryChannel()
    {
        var result = _routingPolicy.GetTreasuryChannel();
        Assert.Equal("channel-treasury", result);
    }

    [Fact]
    public void GetComplianceChannel_ReturnsComplianceChannel()
    {
        var result = _routingPolicy.GetComplianceChannel();
        Assert.Equal("channel-compliance", result);
    }

    [Fact]
    public void GetTeamId_ReturnsConfiguredTeamId()
    {
        var result = _routingPolicy.GetTeamId();
        Assert.Equal("team-123", result);
    }

    [Theory]
    [InlineData("FNB")]
    [InlineData("CAPITEC")]
    [InlineData("fnb")]
    public void IsBankAllowed_ReturnsTrueForAllowedBanks(string bank)
    {
        var result = _routingPolicy.IsBankAllowed(bank);
        Assert.True(result);
    }

    [Theory]
    [InlineData("UNKNOWN")]
    [InlineData("BARCLAYS")]
    public void IsBankAllowed_ReturnsFalseForDisallowedBanks(string bank)
    {
        var result = _routingPolicy.IsBankAllowed(bank);
        Assert.False(result);
    }
}
