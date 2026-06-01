using System.Text.Json;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Severity buckets used by the PNR preflight gate. Mirrors the {LOW, MEDIUM,
/// HIGH, CRITICAL} taxonomy used by the runbook-executor / mcp-eventbus-server
/// pair so error events flowing between MCP servers and the .NET control plane
/// carry the same shape.
/// </summary>
public enum PnrErrorSeverity
{
    Low,
    Medium,
    High,
    Critical
}

/// <summary>
/// Classification of a single inbound error message off
/// `korenet-payment-errors` / `korenet-settlement-errors`. Keeps the parse
/// result + extracted correlation chain alongside the bucket so consumers
/// don't have to re-deserialize the payload twice.
/// </summary>
public sealed record PnrErrorClassification(
    PnrErrorSeverity Severity,
    string SourceTopic,
    string? Source,
    string? Event,
    string? CorrelationId,
    string? Reason,
    bool ParseSucceeded);

/// <summary>
/// Stateless classifier for incoming error envelopes. Pure so it is easy to
/// unit-test without standing up an actual Service Bus client. The classifier
/// is intentionally lenient: any malformed payload falls back to HIGH so the
/// flood detector still treats it as worth attention rather than silently
/// dropping it.
/// </summary>
public static class PnrErrorClassifier
{
    private static readonly HashSet<string> CriticalKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "CRITICAL",
        "FATAL",
        "PANIC",
        "KILL_SWITCH",
        "POISON",
    };

    private static readonly HashSet<string> HighKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "HIGH",
        "ERROR",
        "FAIL",
        "FAILED",
        "FAILURE",
        "BREACH",
        "REJECTED",
    };

    private static readonly HashSet<string> MediumKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "MEDIUM",
        "WARN",
        "WARNING",
        "RETRY",
    };

    private static readonly HashSet<string> LowKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "LOW",
        "INFO",
    };

    /// <summary>
    /// Classify a raw JSON body received from `korenet-payment-errors` or
    /// `korenet-settlement-errors`. Returns a classification result even when
    /// the body is malformed; in that case Severity defaults to HIGH because
    /// "we received something on the error topic and could not parse it" is
    /// itself a HIGH-severity condition and must not be silently dropped.
    /// </summary>
    public static PnrErrorClassification Classify(string sourceTopic, string body)
    {
        if (string.IsNullOrWhiteSpace(body))
        {
            return new PnrErrorClassification(
                Severity: PnrErrorSeverity.High,
                SourceTopic: sourceTopic,
                Source: null,
                Event: null,
                CorrelationId: null,
                Reason: "empty body",
                ParseSucceeded: false);
        }

        JsonElement root;
        try
        {
            using var doc = JsonDocument.Parse(body);
            root = doc.RootElement.Clone();
        }
        catch (JsonException)
        {
            return new PnrErrorClassification(
                Severity: PnrErrorSeverity.High,
                SourceTopic: sourceTopic,
                Source: null,
                Event: null,
                CorrelationId: null,
                Reason: "malformed JSON",
                ParseSucceeded: false);
        }

        var severityField = TryGetStringInsensitive(root, "severity");
        var source = TryGetStringInsensitive(root, "source");
        var ev = TryGetStringInsensitive(root, "event")
                 ?? TryGetStringInsensitive(root, "eventType");
        var correlationId = TryGetStringInsensitive(root, "correlationId")
                            ?? TryGetStringInsensitive(root, "correlation_id");
        var reason = TryGetStringInsensitive(root, "reason")
                     ?? TryGetStringInsensitive(root, "message");

        var severity = MapSeverity(severityField);

        return new PnrErrorClassification(
            Severity: severity,
            SourceTopic: sourceTopic,
            Source: source,
            Event: ev,
            CorrelationId: correlationId,
            Reason: reason,
            ParseSucceeded: true);
    }

    /// <summary>
    /// Map a free-form severity string to the canonical {LOW, MEDIUM, HIGH,
    /// CRITICAL} bucket. Unknown / missing values fall back to MEDIUM so the
    /// counter still ticks and the operator gets observability. CRITICAL is
    /// the only bucket the flood detector arms on.
    /// </summary>
    public static PnrErrorSeverity MapSeverity(string? severityField)
    {
        if (string.IsNullOrWhiteSpace(severityField)) return PnrErrorSeverity.Medium;

        if (CriticalKeywords.Contains(severityField)) return PnrErrorSeverity.Critical;
        if (HighKeywords.Contains(severityField)) return PnrErrorSeverity.High;
        if (MediumKeywords.Contains(severityField)) return PnrErrorSeverity.Medium;
        if (LowKeywords.Contains(severityField)) return PnrErrorSeverity.Low;

        return PnrErrorSeverity.Medium;
    }

    /// <summary>
    /// Sliding-window flood detector. Returns true iff the supplied set of
    /// recent CRITICAL timestamps contains at least <paramref name="threshold"/>
    /// entries within the last <paramref name="window"/>. The caller is
    /// expected to have already filtered to CRITICAL only and to have pruned
    /// stale entries before calling this.
    /// </summary>
    public static bool IsFloodCondition(
        IReadOnlyCollection<DateTime> recentCriticalUtcTimestamps,
        DateTime nowUtc,
        TimeSpan window,
        int threshold)
    {
        if (threshold <= 0) return false;
        if (window <= TimeSpan.Zero) return false;

        var cutoff = nowUtc - window;
        var count = 0;
        foreach (var ts in recentCriticalUtcTimestamps)
        {
            if (ts >= cutoff) count++;
        }

        return count >= threshold;
    }

    private static string? TryGetStringInsensitive(JsonElement root, string propertyName)
    {
        if (root.ValueKind != JsonValueKind.Object) return null;
        foreach (var prop in root.EnumerateObject())
        {
            if (string.Equals(prop.Name, propertyName, StringComparison.OrdinalIgnoreCase))
            {
                return prop.Value.ValueKind switch
                {
                    JsonValueKind.String => prop.Value.GetString(),
                    JsonValueKind.Number => prop.Value.ToString(),
                    _ => null,
                };
            }
        }
        return null;
    }
}
