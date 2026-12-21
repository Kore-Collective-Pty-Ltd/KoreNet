namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω09 OmegaContinuum — temporal integrity.
/// </summary>
/// <remarks>
/// Verifies that an ordered event sequence is temporally sound: timestamps are
/// monotonic non-decreasing, sequence versions strictly increase, and no event
/// claims a timestamp in the future beyond the supplied tolerance. A break in
/// temporal order is a finding, never silently re-ordered.
/// </remarks>
public sealed class OmegaContinuumService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-09", "OmegaContinuum",
        "Temporal integrity — monotonic sequencing and drift detection",
        ["event-ledger"], new Dictionary<string, string>
        {
            ["sequence.v1"] = "temporal-order",
        });

    public sealed record TemporalEvent(string EventId, long Version, DateTimeOffset OccurredAt);

    public sealed record TemporalReport(
        bool Monotonic, bool VersionsStrict, IReadOnlyList<string> Violations);

    public TemporalReport Verify(
        IReadOnlyList<TemporalEvent> events,
        DateTimeOffset now,
        TimeSpan futureTolerance)
    {
        var violations = new List<string>();
        var monotonic = true;
        var versionsStrict = true;

        for (var i = 0; i < events.Count; i++)
        {
            var e = events[i];
            if (e.OccurredAt > now + futureTolerance)
            {
                violations.Add($"{e.EventId}: timestamp in future beyond tolerance");
            }
            if (i == 0)
            {
                continue;
            }
            var prev = events[i - 1];
            if (e.OccurredAt < prev.OccurredAt)
            {
                monotonic = false;
                violations.Add($"{e.EventId}: timestamp regressed from {prev.EventId}");
            }
            if (e.Version <= prev.Version)
            {
                versionsStrict = false;
                violations.Add($"{e.EventId}: version {e.Version} not greater than {prev.Version}");
            }
        }

        return new TemporalReport(monotonic, versionsStrict, violations);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var report = Verify(
        [
            new("e1", 1, now.AddMinutes(-3)),
            new("e2", 2, now.AddMinutes(-2)),
            new("e3", 3, now.AddMinutes(-4)),   // regression — must be caught
            new("e4", 4, now.AddHours(2)),      // future beyond tolerance — must be caught
        ], now, TimeSpan.FromMinutes(5));

        var operational = !report.Monotonic
                          && report.VersionsStrict
                          && report.Violations.Count == 2;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: {report.Violations.Count} violations" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["monotonic"] = report.Monotonic.ToString(),
                ["violationsDetected"] = report.Violations.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.Violations)));
    }
}
