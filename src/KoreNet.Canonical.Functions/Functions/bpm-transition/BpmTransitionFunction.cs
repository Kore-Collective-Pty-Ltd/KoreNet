using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Applies a case state transition only when the declared transition map permits it. An
/// undeclared transition refuses rather than mutating the case.
/// </summary>
public sealed class BpmTransitionFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-transition";

    [Function("bpm-transition")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-transition")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var toState = Require(body, "toState").ToUpperInvariant();
            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");
            var from = record["state"]!.GetValue<string>();
            if (!BpmCreateFunction.Transitions.TryGetValue(from, out var allowed) || !allowed.Contains(toState))
            {
                return CanonicalOutcome.Refuse("TRANSITION_NOT_PERMITTED",
                    new { caseId, from, toState, permitted = allowed ?? [] });
            }

            record["state"] = toState;
            ((JsonArray)record["events"]!).Add(new JsonObject
            {
                ["atUtc"] = ctx.ReceivedUtc, ["event"] = "transition",
                ["from"] = from, ["to"] = toState, ["correlationId"] = ctx.CorrelationId,
            });
            await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
            return CanonicalOutcome.Ok("CASE_TRANSITIONED", new { caseId, from, to = toState });
        }, ct);
}
