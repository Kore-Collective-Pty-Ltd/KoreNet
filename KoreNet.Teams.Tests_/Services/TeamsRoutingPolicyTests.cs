using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging.Abstractions;
using KoreNet.Config.Options;
using KoreNet.Common.Constants;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class TeamsRoutingPolicyTests
{
    private readonly TeamsRoutingPolicy _routingPolicy;

    public TeamsRoutingPolicyTests()
    {
        var options = new TeamsOptions
        {
            Graph = new TeamsGraphOptions
            {
                TeamId = "team-123"
            },
            ChannelRouting = new TeamsChannelRoutingOptions
            {
                OpsChannelId = "channel-ops",
                TreasuryChannelId = "channel-treasury",
                ComplianceChannelId = "channel-compliance",
                BankEscalationsChannelId = "channel-bank-escalations",
                AllowedBanks = new[] { "FNB", "CAPITEC", "ABSA", "STANDARDBANK", "NEDBANK" },
                BankChannels = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
                {
                    ["FNB"] = "channel-fnb",
                    ["CAPITEC"] = "channel-capitec",
                    ["ABSA"] = "channel-absa",
                    ["STANDARDBANK"] = "channel-standardbank",
                    ["NEDBANK"] = "channel-nedbank"
                }
            }
        };

        _routingPolicy = new TeamsRoutingPolicy(Options.Create(options), NullLogger<TeamsRoutingPolicy>.Instance);
    }

    [Theory]
    [InlineData("FNB", "channel-fnb")]
    [InlineData("CAPITEC", "channel-capitec")]
    [InlineData("ABSA", "channel-absa")]
    [InlineData("STANDARDBANK", "channel-standardbank")]
    [InlineData("NEDBANK", "channel-nedbank")]
    public void GetRoutingForBankEscalation_ReturnsCorrectBankChannel(string bank, string expectedChannel)
    {
        var result = _routingPolicy.GetRoutingForBankEscalation(bank);
        Assert.Equal(expectedChannel, result.ChannelId);
        Assert.Equal("team-123", result.TeamId);
    }

    [Theory]
    [InlineData("fnb", "channel-fnb")]
    [InlineData("Fnb", "channel-fnb")]
    [InlineData("capitec", "channel-capitec")]
    public void GetRoutingForBankEscalation_IsCaseInsensitive(string bank, string expectedChannel)
    {
        var result = _routingPolicy.GetRoutingForBankEscalation(bank);
        Assert.Equal(expectedChannel, result.ChannelId);
    }

    [Theory]
    [InlineData("UNKNOWN_BANK")]
    [InlineData("BARCLAYS")]
    [InlineData("")]
    public void GetRoutingForBankEscalation_ReturnsFallbackForUnknownBank(string bank)
    {
        var result = _routingPolicy.GetRoutingForBankEscalation(bank);
        Assert.Equal("channel-bank-escalations", result.ChannelId);
        Assert.False(result.IsBankSpecific);
    }

    [Fact]
    public void GetOpsChannelRouting_ReturnsOpsChannel()
    {
        var result = _routingPolicy.GetOpsChannelRouting();
        Assert.Equal("channel-ops", result.ChannelId);
    }

    [Fact]
    public void GetTreasuryChannelRouting_ReturnsTreasuryChannel()
    {
        var result = _routingPolicy.GetTreasuryChannelRouting();
        Assert.Equal("channel-treasury", result.ChannelId);
    }

    [Fact]
    public void GetComplianceChannelRouting_ReturnsComplianceChannel()
    {
        var result = _routingPolicy.GetComplianceChannelRouting();
        Assert.Equal("channel-compliance", result.ChannelId);
    }

    [Fact]
    public void GetRoutingForEvent_ComplianceEvent_RoutesComplianceChannel()
    {
        var evt = new KoreNetEventDto
        {
            EventType = TeamsConstants.EventTypes.ComplianceHoldApplied,
            Severity = TeamsConstants.Severity.Warn,
            Bank = "FNB"
        };

        var result = _routingPolicy.GetRoutingForEvent(evt);
        Assert.Equal("channel-compliance", result.ChannelId);
        Assert.Equal("team-123", result.TeamId);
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
