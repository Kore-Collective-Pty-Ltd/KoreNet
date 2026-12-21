using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Records or retrieves conversation context for a Teams surface. A write supplies key+value;
/// omitting them returns the recorded context for the conversation.
/// </summary>
public sealed class TeamsContextFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-context";

    private const string Kind = "teams-context";

    [Function("teams-context")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-context")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var conversationId = Require(body, "conversationId");
            var record = await Store.GetAsync(Kind, conversationId, ct)
                ?? Record(conversationId, ("conversationId", conversationId));

            var key = Str(body, "key");
            if (key is not null)
            {
                var entries = record["entries"] as System.Text.Json.Nodes.JsonObject
                    ?? new System.Text.Json.Nodes.JsonObject();
                entries[key] = new System.Text.Json.Nodes.JsonObject
                {
                    ["value"] = Str(body, "value"),
                    ["correlationId"] = ctx.CorrelationId,
                    ["recordedUtc"] = ctx.ReceivedUtc,
                };
                record["entries"] = entries;
                await Store.PutAsync(Kind, conversationId, record, ct);
                return CanonicalOutcome.Ok("CONTEXT_RECORDED", new { conversationId, key });
            }

            if (record["entries"] is null)
            {
                return CanonicalOutcome.Refuse("CONTEXT_NOT_FOUND", new { conversationId });
            }

            return CanonicalOutcome.Ok("CONTEXT_RETURNED",
                new { conversationId, entries = record["entries"]!.DeepClone() });
        }, ct);
}
