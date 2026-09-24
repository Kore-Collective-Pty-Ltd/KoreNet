using System;
using System.Text.Json;
using KoreNet.API.Services;
using KoreNet.Common.Constants;
using Xunit;

namespace KoreNet.API.Tests;

public class GbccTeamsEventMapperTests
{
    [Fact]
    public void BuildTeamsEvent_MapsEmergencyHoldToExplicitGbccTeamsEvent()
    {
        var payload = JsonDocument.Parse(
            """
            {
              "EventType": "EMERGENCY_HOLD_ACTIVATED",
              "HoldId": "HOLD-777",
              "Reason": "Liquidity containment",
              "Scope": "SYSTEM",
              "ExpiresAt": "2026-04-25T12:00:00Z",
              "Timestamp": "2026-04-25T10:00:00Z"
            }
            """).RootElement;

        var result = GbccTeamsEventMapper.BuildTeamsEvent("gbcc-emergency-events", payload);

        Assert.NotNull(result);
        Assert.Equal(TeamsConstants.EventTypes.GbccEmergencyHoldActivated, result!.EventType);
        Assert.Equal(TeamsConstants.Severity.Critical, result.Severity);
        Assert.Equal("HOLD-777", result.Trn);
        Assert.Equal("Common.Fabric.GBCC", result.SourceSystem);
        Assert.Equal(TeamsConstants.ChannelCategories.Gbcc, result.Tags["channel"]);
        Assert.Equal("gbcc-emergency-events", result.Tags["sourceQueue"]);
        Assert.Contains("Liquidity containment", result.NextAction);
    }

    [Fact]
    public void BuildTeamsEvent_MapsSentinelCommandWithKoreIdAndSuccessTag()
    {
        var koreId = Guid.NewGuid();
        var payload = JsonDocument.Parse(
            $$"""
            {
              "EventType": "SENTINEL_COMMAND_ISSUED",
              "CommandId": "CMD-123",
              "CommandType": "FORCE_WITHDRAWAL",
              "KoreId": "{{koreId}}",
              "Success": true,
              "Timestamp": "2026-04-25T11:00:00Z"
            }
            """
        ).RootElement;

        var result = GbccTeamsEventMapper.BuildTeamsEvent("gbcc-sentinel-commands", payload);

        Assert.NotNull(result);
        Assert.Equal(TeamsConstants.EventTypes.GbccSentinelCommandIssued, result!.EventType);
        Assert.Equal(TeamsConstants.Severity.Warn, result.Severity);
        Assert.Equal(koreId, result.KoreId);
        Assert.Equal("CMD-123", result.Trn);
        Assert.Equal("FORCE_WITHDRAWAL", result.Tags["commandType"]);
        Assert.Equal(bool.TrueString, result.Tags["success"]);
    }
}