using System.Text.Json.Nodes;

namespace KoreNet.Canonical.Functions.Shared;

/// <summary>
/// Shared verdict logic for the *-health families. Every health function evaluates a
/// caller-supplied snapshot against declared signals - the functions never probe a bank, node
/// or queue themselves, so a verdict is only ever as strong as the evidence supplied.
/// </summary>
public static class HealthProbe
{
    /// <summary>A signal that fails degrades the verdict; a critical signal fails it outright.</summary>
    public sealed record Signal(string Name, string Severity);

    /// <summary>
    /// Evaluates named boolean signals from the body: { "signals": { "reachable": true, ... } }
    /// plus family-declared signal severities. Any failing critical signal =&gt; UNHEALTHY;
    /// any failing signal =&gt; DEGRADED; all passing =&gt; HEALTHY. Missing signals =&gt; DEGRADED
    /// with the gap named - absent evidence is never treated as a pass.
    /// </summary>
    public static CanonicalOutcome Evaluate(
        string family, JsonObject body, CanonicalContext ctx, IReadOnlyList<Signal> signals)
    {
        var target = body["target"]?.GetValue<string>();
        if (string.IsNullOrEmpty(target))
        {
            return CanonicalOutcome.Refuse("TARGET_MISSING");
        }

        var supplied = body["signals"] as JsonObject ?? new JsonObject();
        var failed = new List<object>();
        var missing = new List<string>();
        foreach (var signal in signals)
        {
            if (supplied[signal.Name] is null)
            {
                missing.Add(signal.Name);
            }
            else if (supplied[signal.Name]!.GetValue<bool>() == false)
            {
                failed.Add(new { signal = signal.Name, severity = signal.Severity });
            }
        }

        var verdict =
            failed.Any(f => f.GetType().GetProperty("severity")!.GetValue(f) is "critical") ? "UNHEALTHY"
            : failed.Count > 0 || missing.Count > 0 ? "DEGRADED"
            : "HEALTHY";

        return CanonicalOutcome.Ok("HEALTH_EVALUATED", new
        {
            family,
            target,
            verdict,
            failedSignals = failed,
            missingEvidence = missing,
            probed = false,
            evaluatedUtc = ctx.ReceivedUtc,
        });
    }
}
