using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Handles a declared Teams message-action (card button) submission. Undeclared action ids are
/// refused; declared ones are recorded, not executed.
/// </summary>
public sealed class TeamsMessageActionFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-message-action";

    private const string Kind = "teams-action";

    private static readonly string[] Actions =
        ["acknowledge", "assign", "escalate", "resolve", "request-approval"];

    [Function("teams-message-action")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-message-action")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var actionId = Require(body, "actionId");
            if (!Actions.Contains(actionId, StringComparer.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_ACTION", new { actionId, declaredActions = Actions });
            }

            var actor = Require(body, "actor");
            var subject = Require(body, "subjectId");
            var id = $"ta-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("actionId", actionId), ("actor", actor), ("subjectId", subject),
                ("correlationId", ctx.CorrelationId), ("recordedUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("ACTION_RECORDED",
                new { actionId, actor, subjectId = subject, actionRecordId = id, executed = false });
        }, ct);
}
