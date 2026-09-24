using System.Text.Json;
using Common.Fabric.Tickets;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Builds an Adaptive Card rendering of an <see cref="NcdIssuanceEvent"/> for
/// the GBCC / Ops / Treasury Ops Teams channels. The card exposes three
/// <c>Action.Execute</c> buttons (Universal Action Model, verb
/// <c>ncd.logCall</c>) — "Log call with GBCC", "Log call with Ops", "Log
/// call with Treasury Ops" — each carrying the correlation id and target
/// team so the bot's invoke handler (<see cref="NcdCardInvokeHandler"/>)
/// can route the click to
/// <see cref="ILinearTicketService.CreateNcdIssuanceTicketAsync"/>.
/// Action.Execute (not Action.Submit) is used because only the former
/// arrives as an <c>adaptiveCard/action</c> invoke activity the bot's
/// <c>OnInvokeActivityAsync</c> override receives; Action.Submit would
/// arrive as a message activity with the data in Activity.Value, which
/// the router does not see.
///
/// The builder does not send the card — callers use
/// <see cref="ITeamsNotificationService.SendAdaptiveCardAsync"/> so that
/// existing channel resolution, retry, and fallback policy continues to
/// apply uniformly.
/// </summary>
public static class NcdIssuanceCardBuilder
{
    private const string AdaptiveCardSchema = "http://adaptivecards.io/schemas/adaptive-card.json";
    private const string AdaptiveCardVersion = "1.5";

    /// <summary>
    /// Produce an Adaptive Card JSON string for the supplied NCD issuance event.
    /// </summary>
    public static string BuildCardJson(NcdIssuanceEvent evt)
    {
        ArgumentNullException.ThrowIfNull(evt);

        var card = new Dictionary<string, object?>
        {
            ["$schema"] = AdaptiveCardSchema,
            ["type"] = "AdaptiveCard",
            ["version"] = AdaptiveCardVersion,
            ["body"] = BuildBody(evt),
            ["actions"] = BuildActions(evt),
        };
        return JsonSerializer.Serialize(card);
    }

    /// <summary>
    /// A short single-line summary suitable for channel notification text
    /// (falls back to when adaptive cards aren't rendered by the client).
    /// </summary>
    public static string BuildFallbackText(NcdIssuanceEvent evt)
    {
        ArgumentNullException.ThrowIfNull(evt);
        var notional = evt.Summary.PrincipalFormatted
                       ?? $"{evt.Summary.Currency} {evt.Summary.Notional:N0}";
        return
            $"NCD {evt.Mode}: {evt.RecordId} — {notional}, "
            + $"{evt.Summary.CouponPct}% / {evt.Summary.TenorDays}d — "
            + $"correlation {evt.CorrelationId}";
    }

    private static List<object> BuildBody(NcdIssuanceEvent evt)
    {
        var colour = MapModeToColour(evt.Mode);
        var facts = BuildFacts(evt);

        return new List<object>
        {
            new Dictionary<string, object?>
            {
                ["type"] = "TextBlock",
                ["text"] = $"NCD issuance — {evt.Mode}",
                ["weight"] = "Bolder",
                ["size"] = "Large",
                ["color"] = colour,
                ["wrap"] = true,
            },
            new Dictionary<string, object?>
            {
                ["type"] = "TextBlock",
                ["text"] =
                    $"Record {evt.RecordId} · correlation {evt.CorrelationId}",
                ["isSubtle"] = true,
                ["wrap"] = true,
                ["spacing"] = "None",
            },
            new Dictionary<string, object?>
            {
                ["type"] = "TextBlock",
                ["text"] = evt.Gate.Reason,
                ["wrap"] = true,
                ["spacing"] = "Small",
            },
            new Dictionary<string, object?>
            {
                ["type"] = "FactSet",
                ["facts"] = facts,
            },
        };
    }

    private static List<object> BuildFacts(NcdIssuanceEvent evt)
    {
        var facts = new List<object>();
        void Add(string title, string? value)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                facts.Add(new Dictionary<string, object?>
                {
                    ["title"] = title,
                    ["value"] = value,
                });
            }
        }

        var summary = evt.Summary;
        Add("Issuer", summary.Issuer);
        Add("Holder", summary.Holder);
        Add(
            "Notional",
            summary.PrincipalFormatted
            ?? (summary.Currency is null || summary.Notional is null
                ? null
                : $"{summary.Currency} {summary.Notional:N0}"));
        Add("Coupon", summary.CouponPct is null ? null : $"{summary.CouponPct:0.##}%");
        Add(
            "Tenor",
            summary.TenorDays is null ? null : $"{summary.TenorDays}d");
        Add("Issue date", summary.IssueDate);
        Add("Maturity", summary.MaturityDate);
        Add("Funding rail", summary.FundingRail);
        Add("Delivery", summary.DeliveryMethod);
        Add(
            "Callable by holder",
            summary.ImmediatelyCallableByHolder is null
                ? null
                : summary.ImmediatelyCallableByHolder.Value ? "Yes" : "No");
        Add(
            "Puttable",
            summary.ImmediatelyPuttable is null
                ? null
                : summary.ImmediatelyPuttable.Value ? "Yes" : "No");
        Add("Evidence", evt.EvidencePath);
        return facts;
    }

    private static List<object> BuildActions(NcdIssuanceEvent evt)
    {
        // Action.Execute (Universal Action Model) is required for the click to
        // be delivered to the bot as an `adaptiveCard/action` invoke activity.
        // Action.Submit would arrive as a message activity with the data in
        // Activity.Value, which the bot's OnInvokeActivityAsync router does not
        // see. Teams/Outlook/Web clients all support Action.Execute for cards
        // posted by a bot, and "verb" is the primary routing key the handler
        // reads from the invoke payload.
        var actions = new List<object>();
        foreach (var team in NcdIssuanceTeams.All)
        {
            actions.Add(new Dictionary<string, object?>
            {
                ["type"] = "Action.Execute",
                ["title"] = $"Log call with {NcdIssuanceTeams.Label(team)}",
                ["verb"] = "ncd.logCall",
                ["data"] = new Dictionary<string, object?>
                {
                    ["action"] = "ncd.logCall",
                    ["team"] = team,
                    ["correlationId"] = evt.CorrelationId,
                    ["recordId"] = evt.RecordId,
                    ["mode"] = evt.Mode,
                    ["evidencePath"] = evt.EvidencePath,
                },
            });
        }
        return actions;
    }

    private static string MapModeToColour(string mode) => mode switch
    {
        "LIVE" => "Good",
        "DRY_RUN" => "Accent",
        "GATE_CLOSED" => "Warning",
        "POLICY_FAIL" => "Attention",
        "LICK_SECRET_MISSING" => "Attention",
        "LIVE_FAILED" => "Attention",
        _ => "Default",
    };
}
