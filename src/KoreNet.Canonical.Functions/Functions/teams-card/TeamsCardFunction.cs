using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Builds an Adaptive Card payload for a declared template. The card is returned to the caller;
/// the function does not post it to a channel.
/// </summary>
public sealed class TeamsCardFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-card";

    private static readonly string[] Templates = ["status", "alert", "approval", "incident"];

    [Function("teams-card")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-card")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var template = Require(body, "template").ToLowerInvariant();
            if (!Templates.Contains(template))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("UNKNOWN_TEMPLATE",
                    new { template, declaredTemplates = Templates }));
            }

            var title = Require(body, "title");
            var facts = Obj(body, "facts") ?? new JsonObject();
            var factSet = new JsonArray();
            foreach (var fact in facts)
            {
                factSet.Add(new JsonObject
                {
                    ["title"] = fact.Key,
                    ["value"] = fact.Value?.ToJsonString() ?? string.Empty,
                });
            }

            var card = new JsonObject
            {
                ["type"] = "AdaptiveCard",
                ["version"] = "1.5",
                ["$schema"] = "http://adaptivecards.io/schemas/adaptive-card.json",
                ["body"] = new JsonArray
                {
                    new JsonObject
                    {
                        ["type"] = "TextBlock", ["text"] = title, ["weight"] = "Bolder", ["size"] = "Medium",
                    },
                    new JsonObject
                    {
                        ["type"] = "TextBlock", ["text"] = $"korenet/{template}", ["isSubtle"] = true,
                    },
                    new JsonObject { ["type"] = "FactSet", ["facts"] = factSet },
                },
            };

            return Task.FromResult(CanonicalOutcome.Ok("CARD_BUILT", new { template, card }));
        }, ct);
}
