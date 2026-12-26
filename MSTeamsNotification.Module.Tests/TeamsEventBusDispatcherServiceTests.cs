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
    public void BuildAdaptiveCard_UsesReadableFactsWithoutRawJson()
    {
        using var document = JsonDocument.Parse(
            JsonSerializer.Serialize(new Dictionary<string, object?>
            {
                ["eventType"] = "TEST",
                ["status"] = "WARN",
                ["cycle"] = 42,
                ["results"] = new[] { new { domain = "cards" }, new { domain = "trading" } },
                ["lick_signature"] = "must-not-render",
                [""] = "readable",
            }));

        var card = TeamsEventBusDispatcherService.BuildAdaptiveCard(
            document.RootElement,
            "TEST",
            "unit-test",
            "corr-123",
            DateTimeOffset.Parse("2026-08-31T00:00:00Z"));
        var json = JsonSerializer.Serialize(card);

        Assert.Contains("corr-123", json, StringComparison.Ordinal);
        Assert.Contains("AdaptiveCard", json, StringComparison.Ordinal);
        Assert.DoesNotContain("must-not-render", json, StringComparison.Ordinal);
        Assert.DoesNotContain("fontType", json, StringComparison.Ordinal);

        using var cardDocument = JsonDocument.Parse(json);
        var body = cardDocument.RootElement.GetProperty("body").EnumerateArray().ToArray();
        Assert.Equal(2, body.Length);
        var facts = body[1].GetProperty("facts").EnumerateArray().ToArray();
        Assert.Contains(facts, fact =>
            fact.GetProperty("title").GetString() == "Status"
            && fact.GetProperty("value").GetString() == "WARN");
        Assert.Contains(facts, fact =>
            fact.GetProperty("title").GetString() == "Cycle"
            && fact.GetProperty("value").GetString() == "42");
        Assert.Contains(facts, fact =>
            fact.GetProperty("title").GetString() == "Results"
            && fact.GetProperty("value").GetString() == "2 items");
        Assert.Contains(facts, fact =>
            fact.GetProperty("title").GetString() == "Detail"
            && fact.GetProperty("value").GetString() == "readable");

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
    [Fact]
    public void PaymentResponseIncidentCard_RendersV14ContractFields()
    {
        using var document = JsonDocument.Parse(
            JsonSerializer.Serialize(new Dictionary<string, object?>
            {
                ["eventType"] = "payment.response.incident",
                ["incidentType"] = "EVIDENCE_CONFLICT",
                ["outcome"] = "CONFLICTED",
                ["paymentId"] = "KORE-PAY-1",
                ["uetr"] = "11111111-2222-3333-4444-555555555555",
                ["provider"] = "USETTL",
                ["rail"] = "USETTL",
                ["bankReference"] = "BANK-REF-1",
                ["discrepancy"] = "rejection conflicts with acceptance",
                ["exceptionId"] = "EXC-123",
                ["evidenceLink"] = "evidence://bank-acks/45",
                ["owner"] = "SETTLEMENT_OPERATIONS",
                ["nextCheck"] = "2026-10-02T10:30:00Z",
                ["maskedDetails"] = new Dictionary<string, object?>
                {
                    ["amount"] = "1250.00",
                    ["currency"] = "USD",
                    ["debtorAccount"] = "12..12",
                },
                ["hold"] = new Dictionary<string, object?>
                {
                    ["state"] = "HOLD",
                    ["finalityBlocked"] = true,
                    ["automaticResend"] = "NEVER",
                },
            }));

        var card = TeamsEventBusDispatcherService.BuildAdaptiveCard(
            document.RootElement,
            "payment.response.incident",
            "payment-confirmation-fabric",
            "corr-payment-1",
            DateTimeOffset.Parse("2026-10-02T10:15:00Z"));
        var json = JsonSerializer.Serialize(card);

        foreach (var expected in new[]
        {
            "KORE-PAY-1", "EVIDENCE_CONFLICT", "CONFLICTED", "BANK-REF-1",
            "rejection conflicts with acceptance", "EXC-123", "evidence://bank-acks/45",
            "SETTLEMENT_OPERATIONS", "2026-10-02T10:30:00Z", "12..12", "HOLD", "NEVER",
        })
        {
            Assert.Contains(expected, json, StringComparison.Ordinal);
        }
        Assert.DoesNotContain("123456789012", json, StringComparison.Ordinal);
    }

}
