using System.Text.Json;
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
    }
}