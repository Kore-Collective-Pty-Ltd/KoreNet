using System.Text.Json;
using Common.Fabric.Tickets;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class TeamsEventBusDispatcherServiceTests
{
    [Fact]
    public void ValidateSubscription_RejectsLegacyBacklogByDefault()
    {
        var exception = Assert.Throws<InvalidOperationException>(() =>
            TeamsEventBusDispatcherService.ValidateSubscription("teams-dispatcher", false));

        Assert.Contains("historical events", exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void ValidateSubscription_AllowsFutureOnlySubscription()
    {
        TeamsEventBusDispatcherService.ValidateSubscription("teams-dispatcher-live-v2", false);
    }

    [Fact]
    public void BuildAdaptiveCard_BoundsPayloadAndPreservesCorrelation()
    {
        using var document = JsonDocument.Parse(
            JsonSerializer.Serialize(new { eventType = "TEST", payload = new string('x', 5000) }));

        var card = TeamsEventBusDispatcherService.BuildAdaptiveCard(
            document.RootElement,
            "TEST",
            "unit-test",
            "corr-123",
            DateTimeOffset.Parse("2026-08-31T00:00:00Z"));
        var json = JsonSerializer.Serialize(card);

        Assert.Contains("corr-123", json, StringComparison.Ordinal);
        Assert.Contains("AdaptiveCard", json, StringComparison.Ordinal);
        Assert.True(json.Length < 5000);

        using var cardDocument = JsonDocument.Parse(json);
        var textBlocks = cardDocument.RootElement.GetProperty("body")
            .EnumerateArray()
            .Where(item => item.GetProperty("type").GetString() == "TextBlock");
        Assert.All(textBlocks, item => Assert.True(item.GetProperty("wrap").GetBoolean()));
    }

    [Fact]
    public void NcdApprovalCard_IsResponsiveAndUsesActionExecute()
    {
        var evt = new NcdIssuanceEvent(
            "1.0", "ncd.issued", "DRY_RUN", "record-1", "corr-approval", "2026-09-01T00:00:00Z",
            new NcdIssuanceSummary(
                "Issuer", "Holder", "ZAR", 1000, "ZAR 1,000", 8.5m, 90,
                "2026-09-01", "2026-11-30", false, false, "rail", "delivery"),
            "evidence/path", new NcdIssuanceGate("Awaiting operator review"),
            NcdIssuanceTeams.All, Array.Empty<NcdIssuanceAction>(), null);

        using var document = JsonDocument.Parse(NcdIssuanceCardBuilder.BuildCardJson(evt));
        var textBlocks = document.RootElement.GetProperty("body")
            .EnumerateArray()
            .Where(item => item.GetProperty("type").GetString() == "TextBlock");
        Assert.All(textBlocks, item => Assert.True(item.GetProperty("wrap").GetBoolean()));

        var actions = document.RootElement.GetProperty("actions").EnumerateArray().ToArray();
        Assert.Equal(3, actions.Length);
        Assert.All(actions, action =>
        {
            Assert.Equal("Action.Execute", action.GetProperty("type").GetString());
            Assert.Equal("ncd.logCall", action.GetProperty("verb").GetString());
            Assert.Equal("corr-approval", action.GetProperty("data").GetProperty("correlationId").GetString());
        });
    }
}