using System.Text.RegularExpressions;
using KoreNet.Config.Options;

namespace KoreNet.Teams.Services;

/// <summary>
/// Decision returned by <see cref="TeamsEventAuditThrottler"/> for one incoming event.
/// </summary>
/// <param name="ShouldWrite">Whether the audit/outbox write should be performed.</param>
/// <param name="IsAutomatedEvent">Whether the event type is classified as an automated stream.</param>
/// <param name="SuppressedSinceLastWrite">Number of automated events suppressed for this event type since the last emitted write.</param>
/// <param name="WindowSeconds">Effective throttle window in seconds.</param>
/// <param name="Scope">Scope used for deduplication: case, correlation, unscoped, or none.</param>
/// <param name="Reason">Machine-readable reason for the decision.</param>
public readonly record struct TeamsEventAuditThrottleDecision(
    bool ShouldWrite,
    bool IsAutomatedEvent,
    long SuppressedSinceLastWrite,
    int WindowSeconds,
    string Scope,
    string Reason);

/// <summary>
/// Thread-safe, in-memory coalescer for audit/outbox rows generated while processing
/// automated event streams. Event processing itself is outside this class and is never skipped.
///
/// Semantics are deliberately per pod: with N running pods, an automated event type can emit
/// up to N times the configured per-pod allowance in a window, and a pod restart resets both
/// windows and suppressed counts. Scoped deduplication uses the case ID when available and
/// falls back to the message correlation ID. In addition, the event-type ceiling bounds
/// producers that mint a fresh correlation/case for every occurrence. Emitted coalesced rows
/// carry <see cref="TeamsEventAuditThrottleDecision.SuppressedSinceLastWrite"/> so operators can
/// see how many automated occurrences were folded into that row.
/// </summary>
public sealed class TeamsEventAuditThrottler
{
    private static readonly string[] BuiltInNeverThrottleTokens =
    {
        "APPROVAL",
        "APPROVED",
        "APPROVE",
        "MANUAL",
        "HUMAN",
        "USER"
    };

    private static readonly char[] EventTypeTokenSeparators = { '.', '_', '-', ':', '/' };

    private readonly object _sync = new();
    private readonly Dictionary<string, ScopeEntry> _scopeEntries = new(StringComparer.Ordinal);
    private readonly Dictionary<string, EventTypeEntry> _eventTypeEntries = new(StringComparer.Ordinal);
    private readonly TeamsEventThrottlingOptions _options;
    private readonly Regex[] _automatedRegexes;
    private readonly TimeSpan _window;
    private readonly int _maxTrackedKeys;

    public TeamsEventAuditThrottler(TeamsEventThrottlingOptions? options)
    {
        _options = options ?? new TeamsEventThrottlingOptions();
        _window = TimeSpan.FromSeconds(Math.Max(1, _options.WindowSeconds));
        _maxTrackedKeys = Math.Max(1, _options.MaxTrackedKeys);
        _automatedRegexes = CompileRegexes(_options.AutomatedEventTypeRegexPatterns);
    }

    /// <summary>
    /// Evaluates an event using the current UTC time.
    /// </summary>
    public TeamsEventAuditThrottleDecision Evaluate(string eventType, Guid correlationId, Guid? caseId) =>
        Evaluate(eventType, correlationId, caseId, DateTimeOffset.UtcNow);

    /// <summary>
    /// Evaluates whether an automated event should produce an audit/outbox row now.
    /// This method is thread-safe and deterministic for a supplied <paramref name="utcNow"/>.
    /// </summary>
    public TeamsEventAuditThrottleDecision Evaluate(
        string eventType,
        Guid correlationId,
        Guid? caseId,
        DateTimeOffset utcNow)
    {
        var windowSeconds = Math.Max(1, _options.WindowSeconds);
        if (string.IsNullOrWhiteSpace(eventType))
        {
            return WriteDecision(false, 0, windowSeconds, "none", "MissingEventType");
        }

        var normalizedEventType = eventType.Trim().ToUpperInvariant();
        if (!_options.Enabled)
        {
            return WriteDecision(false, 0, windowSeconds, "none", "ThrottleDisabled");
        }

        if (IsNeverThrottleEvent(normalizedEventType))
        {
            return WriteDecision(false, 0, windowSeconds, "none", "HumanMeaningfulEvent");
        }

        if (!IsAutomatedEvent(normalizedEventType))
        {
            return WriteDecision(false, 0, windowSeconds, "none", "EventTypeNotAutomated");
        }

        var scope = caseId.HasValue && caseId.Value != Guid.Empty
            ? $"case:{caseId.Value:N}"
            : correlationId != Guid.Empty
                ? $"correlation:{correlationId:N}"
                : "unscoped";
        var scopeKey = $"{normalizedEventType}|{scope}";
        var scopeLabel = scope.Split(':', 2)[0];

        lock (_sync)
        {
            PruneExpiredEntries(utcNow);

            if (_scopeEntries.TryGetValue(scopeKey, out var scopeEntry)
                && utcNow - scopeEntry.LastWriteAt < _window)
            {
                var suppressedCount = IncrementSuppressed(normalizedEventType);
                return new TeamsEventAuditThrottleDecision(
                    false,
                    true,
                    suppressedCount,
                    windowSeconds,
                    scopeLabel,
                    "SuppressedByCaseOrCorrelationWindow");
            }

            if (!TryConsumeEventTypeWrite(normalizedEventType, utcNow, out var suppressedSinceLastWrite, out var eventTypeLimited))
            {
                return new TeamsEventAuditThrottleDecision(
                    false,
                    true,
                    suppressedSinceLastWrite,
                    windowSeconds,
                    scopeLabel,
                    eventTypeLimited ? "SuppressedByEventTypeWindow" : "Suppressed");
            }

            _scopeEntries[scopeKey] = new ScopeEntry { LastWriteAt = utcNow };
            return new TeamsEventAuditThrottleDecision(
                true,
                true,
                suppressedSinceLastWrite,
                windowSeconds,
                scopeLabel,
                "Write");
        }
    }

    private static TeamsEventAuditThrottleDecision WriteDecision(
        bool automated,
        long suppressedSinceLastWrite,
        int windowSeconds,
        string scope,
        string reason) =>
        new(true, automated, suppressedSinceLastWrite, windowSeconds, scope, reason);

    private bool IsAutomatedEvent(string eventType)
    {
        if ((_options.AutomatedEventTypePrefixes ?? Array.Empty<string>())
            .Any(prefix => MatchesPrefix(eventType, prefix)))
        {
            return true;
        }

        foreach (var regex in _automatedRegexes)
        {
            try
            {
                if (regex.IsMatch(eventType))
                {
                    return true;
                }
            }
            catch (RegexMatchTimeoutException)
            {
                // Treat a pathological configured pattern as non-matching rather than
                // blocking event processing. Trusted operators can correct the pattern.
            }
        }

        return false;
    }

    private bool IsNeverThrottleEvent(string eventType) =>
        eventType.Split(EventTypeTokenSeparators, StringSplitOptions.RemoveEmptyEntries)
            .Any(token => BuiltInNeverThrottleTokens.Contains(token, StringComparer.OrdinalIgnoreCase))
        || (_options.NeverThrottleEventTypePrefixes ?? Array.Empty<string>())
            .Any(prefix => MatchesPrefix(eventType, prefix));

    private static bool MatchesPrefix(string eventType, string? configuredPrefix)
    {
        if (string.IsNullOrWhiteSpace(configuredPrefix))
        {
            return false;
        }

        var prefix = configuredPrefix.Trim();
        if (prefix.EndsWith('*'))
        {
            return eventType.StartsWith(prefix[..^1], StringComparison.OrdinalIgnoreCase);
        }

        prefix = prefix.TrimEnd('.');
        return eventType.Equals(prefix, StringComparison.OrdinalIgnoreCase)
            || eventType.StartsWith(prefix + ".", StringComparison.OrdinalIgnoreCase);
    }

    private static Regex[] CompileRegexes(IEnumerable<string>? patterns)
    {
        if (patterns is null)
        {
            return Array.Empty<Regex>();
        }

        var regexes = new List<Regex>();
        foreach (var pattern in patterns)
        {
            if (string.IsNullOrWhiteSpace(pattern))
            {
                continue;
            }

            try
            {
                regexes.Add(new Regex(
                    pattern,
                    RegexOptions.IgnoreCase | RegexOptions.CultureInvariant,
                    TimeSpan.FromSeconds(1)));
            }
            catch (ArgumentException)
            {
                // Invalid optional patterns are ignored. The deterministic built-in and
                // configured prefixes remain active, preserving the default flood guard.
            }
        }

        return regexes.ToArray();
    }

    private long IncrementSuppressed(string eventType) =>
        ++GetEventTypeEntry(eventType).SuppressedSinceLastWrite;

    private bool TryConsumeEventTypeWrite(
        string eventType,
        DateTimeOffset utcNow,
        out long suppressedSinceLastWrite,
        out bool eventTypeLimited)
    {
        var entry = GetEventTypeEntry(eventType);
        PruneWriteTimes(entry, utcNow);

        var perTypeLimit = _options.MaxWritesPerEventTypePerWindow;
        if (perTypeLimit > 0 && entry.WriteTimes.Count >= perTypeLimit)
        {
            entry.SuppressedSinceLastWrite++;
            suppressedSinceLastWrite = entry.SuppressedSinceLastWrite;
            eventTypeLimited = true;
            return false;
        }

        entry.WriteTimes.Enqueue(utcNow);
        suppressedSinceLastWrite = entry.SuppressedSinceLastWrite;
        entry.SuppressedSinceLastWrite = 0;
        eventTypeLimited = false;
        return true;
    }

    private EventTypeEntry GetEventTypeEntry(string eventType)
    {
        if (!_eventTypeEntries.TryGetValue(eventType, out var entry))
        {
            entry = new EventTypeEntry();
            _eventTypeEntries[eventType] = entry;
        }

        return entry;
    }

    private void PruneExpiredEntries(DateTimeOffset utcNow)
    {
        foreach (var entry in _eventTypeEntries.Values)
        {
            PruneWriteTimes(entry, utcNow);
        }

        foreach (var pair in _eventTypeEntries
            .Where(pair => pair.Value.WriteTimes.Count == 0 && pair.Value.SuppressedSinceLastWrite == 0)
            .ToArray())
        {
            _eventTypeEntries.Remove(pair.Key);
        }

        var cutoff = utcNow - _window;
        foreach (var pair in _scopeEntries.Where(pair => pair.Value.LastWriteAt <= cutoff).ToArray())
        {
            _scopeEntries.Remove(pair.Key);
        }

        if (_scopeEntries.Count <= _maxTrackedKeys)
        {
            return;
        }

        var excess = _scopeEntries.Count - _maxTrackedKeys;
        foreach (var key in _scopeEntries
            .OrderBy(pair => pair.Value.LastWriteAt)
            .Take(excess)
            .Select(pair => pair.Key)
            .ToArray())
        {
            _scopeEntries.Remove(key);
        }
    }

    private void PruneWriteTimes(EventTypeEntry entry, DateTimeOffset utcNow)
    {
        var cutoff = utcNow - _window;
        while (entry.WriteTimes.Count > 0 && entry.WriteTimes.Peek() <= cutoff)
        {
            entry.WriteTimes.Dequeue();
        }
    }

    private sealed class ScopeEntry
    {
        public DateTimeOffset LastWriteAt { get; set; }
    }

    private sealed class EventTypeEntry
    {
        public Queue<DateTimeOffset> WriteTimes { get; } = new();
        public long SuppressedSinceLastWrite { get; set; }
    }
}
