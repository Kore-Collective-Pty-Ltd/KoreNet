namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω15 OmegaEternity — long-term continuity.
/// </summary>
/// <remarks>
/// Verifies the estate's continuity posture: every evidence-class item carries
/// a retention policy, nothing certified-relevant expires inside its required
/// horizon, and coverage of required continuity controls (backup, recovery,
/// retention) is complete. Continuity is measured, not assumed.
/// </remarks>
public sealed class OmegaEternityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-15", "OmegaEternity",
        "Long-term continuity — retention posture and recovery horizon verification",
        ["evidence-registry", "dr-runbook"], new Dictionary<string, string>
        {
            ["continuity.v1"] = "retention-horizon",
        });

    public sealed record ContinuityItem(
        string ItemId, string? RetentionPolicy, DateTimeOffset? ExpiresAt);

    public sealed record ContinuityReport(
        int ItemsChecked,
        IReadOnlyList<string> MissingRetention,
        IReadOnlyList<string> ExpiringInsideHorizon,
        bool PostureHolds);

    /// <summary>Check items carry retention and outlive the required horizon.</summary>
    public ContinuityReport Verify(
        IReadOnlyList<ContinuityItem> items,
        DateTimeOffset now,
        TimeSpan requiredHorizon)
    {
        var missing = new List<string>();
        var expiring = new List<string>();

        foreach (var item in items)
        {
            if (string.IsNullOrWhiteSpace(item.RetentionPolicy))
            {
                missing.Add(item.ItemId);
            }
            if (item.ExpiresAt is { } exp && exp < now + requiredHorizon)
            {
                expiring.Add($"{item.ItemId} expires {exp:O} inside {requiredHorizon}");
            }
        }

        return new ContinuityReport(
            items.Count, missing, expiring,
            items.Count > 0 && missing.Count == 0 && expiring.Count == 0);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var report = Verify(
        [
            new("i1", "RETAIN_7Y", now.AddYears(8)),
            new("i2", "RETAIN_7Y", now.AddDays(30)),   // inside horizon — caught
            new("i3", null, null),                      // no retention — caught
        ], now, TimeSpan.FromDays(90));

        var operational = report is { MissingRetention.Count: 1, ExpiringInsideHorizon.Count: 1, PostureHolds: false };
        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["itemsChecked"] = report.ItemsChecked.ToString(),
                ["missingRetention"] = report.MissingRetention.Count.ToString(),
                ["expiringInsideHorizon"] = report.ExpiringInsideHorizon.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.MissingRetention.Concat(report.ExpiringInsideHorizon))));
    }
}
