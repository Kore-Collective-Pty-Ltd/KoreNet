using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Parses a Teams command ("!kore &lt;verb&gt; &lt;args&gt;") into a declared verb + args. Unknown
/// verbs refuse; parsing is all this does - the routed agent acts, not the function.
/// </summary>
public sealed class TeamsCommandFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-command";

    private static readonly string[] Verbs =
        ["status", "sitrep", "trace", "reconcile", "alert", "escalate", "playbook", "help"];

    [Function("teams-command")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-command")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var text = Require(body, "text");
            var parts = text.Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            var offset = parts.Length > 0 && parts[0].StartsWith('!') ? 1 : 0;
            if (parts.Length <= offset || !Verbs.Contains(parts[offset], StringComparer.OrdinalIgnoreCase))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("UNKNOWN_VERB",
                    new { text, declaredVerbs = Verbs }));
            }

            return Task.FromResult(CanonicalOutcome.Ok("COMMAND_PARSED", new
            {
                verb = parts[offset].ToLowerInvariant(),
                args = parts.Skip(offset + 1).ToArray(),
                routed = false,
            }));
        }, ct);
}
