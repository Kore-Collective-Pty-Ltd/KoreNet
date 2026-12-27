using System.Text.Json;
using System.Text.Json.Nodes;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>
/// Renders the approval dashboard (spec §17) as an Adaptive Card with two
/// prominent panels. The card is informational: approval decisions happen only
/// on the M365 approval card, and no execution action is ever rendered.
/// </summary>
public static class CardProgramDashboardCard
{
    public static string Render(CardProgramApprovalDashboard dashboard)
    {
        var body = new JsonArray
        {
            new JsonObject
            {
                ["type"] = "TextBlock",
                ["text"] = $"KoreOne approval gates — {dashboard.ProgramId}",
                ["size"] = "Large",
                ["weight"] = "Bolder",
                ["wrap"] = true,
            },
            new JsonObject
            {
                ["type"] = "TextBlock",
                ["text"] = "Automated readiness does not equal approval. Each gate requires its own explicit APPROVE by the accountable authority.",
                ["isSubtle"] = true,
                ["wrap"] = true,
            },
            Panel(dashboard.BinGoLive),
            Panel(dashboard.CardActivation),
            new JsonObject
            {
                ["type"] = "TextBlock",
                ["text"] = $"Generated {dashboard.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC",
                ["size"] = "Small",
                ["isSubtle"] = true,
            },
        };

        var actions = new JsonArray();
        foreach (var panel in new[] { dashboard.BinGoLive, dashboard.CardActivation })
        {
            if (panel.TeamsDeepLink is not null && panel.Controls.Contains(GateControls.ViewApproval))
                actions.Add(new JsonObject
                {
                    ["type"] = "Action.OpenUrl",
                    ["title"] = $"VIEW APPROVAL — {panel.Title}",
                    ["url"] = panel.TeamsDeepLink,
                });
        }

        var card = new JsonObject
        {
            ["$schema"] = "http://adaptivecards.io/schemas/adaptive-card.json",
            ["type"] = "AdaptiveCard",
            ["version"] = "1.5",
            ["body"] = body,
        };
        if (actions.Count > 0) card["actions"] = actions;
        return card.ToJsonString(new JsonSerializerOptions { WriteIndented = false });
    }

    private static JsonObject Panel(GateApprovalPanel panel)
    {
        var facts = new JsonArray
        {
            Fact("Readiness", panel.ReadinessStatus),
            Fact("Approval status", panel.ApprovalStatus + (panel.ApprovalStatusReason is null ? "" : $" ({panel.ApprovalStatusReason})")),
            Fact("Assigned approver", panel.AssignedApprover),
            Fact("Approval reference", panel.ApprovalReference ?? "—"),
            Fact("Requested", panel.RequestTimestampUtc?.ToString("yyyy-MM-dd HH:mm 'UTC'") ?? "—"),
            Fact("Expires", panel.ExpiryTimestampUtc?.ToString("yyyy-MM-dd HH:mm 'UTC'") ?? "—"),
            Fact("Evidence", $"{panel.EvidenceCompleteness.Passed} of {panel.EvidenceCompleteness.Mandatory} mandatory requirements passed"),
            Fact("Execution eligible", panel.ExecutionEligible ? "YES" : "NO"),
            Fact("Production status", panel.ProductionStatus),
            Fact("Production receipt", panel.ProductionReceipt ?? "—"),
            Fact("Controls", string.Join(", ", panel.Controls)),
        };
        var items = new JsonArray
        {
            new JsonObject
            {
                ["type"] = "TextBlock",
                ["text"] = panel.Title,
                ["size"] = "ExtraLarge",
                ["weight"] = "Bolder",
                ["color"] = Color(panel),
            },
            new JsonObject { ["type"] = "FactSet", ["facts"] = facts },
        };
        if (!panel.ExecutionEligible && panel.ExecutionBlockers.Count > 0)
        {
            items.Add(new JsonObject
            {
                ["type"] = "TextBlock",
                ["text"] = "Blockers: " + string.Join(", ", panel.ExecutionBlockers),
                ["wrap"] = true,
                ["size"] = "Small",
                ["color"] = "Attention",
            });
        }
        return new JsonObject
        {
            ["type"] = "Container",
            ["style"] = panel.ExecutionEligible ? "good" : panel.ReadinessStatus == GateReadinessStatuses.Blocked ? "attention" : "emphasis",
            ["bleed"] = true,
            ["separator"] = true,
            ["spacing"] = "Large",
            ["items"] = items,
        };
    }

    private static string Color(GateApprovalPanel panel) => panel.ApprovalStatus switch
    {
        GateApprovalStates.Approved => "Good",
        GateApprovalStates.PendingApproval => "Warning",
        GateApprovalStates.Rejected or GateApprovalStates.Expired or GateApprovalStates.Cancelled => "Attention",
        _ => "Default",
    };

    private static JsonObject Fact(string title, string value) => new() { ["title"] = title, ["value"] = value };
}
