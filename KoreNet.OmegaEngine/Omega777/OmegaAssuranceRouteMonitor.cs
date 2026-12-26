namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// OmegaAssurance — route-critical condition monitoring. Observations of a
/// route's live conditions are compared with the RouteApprovalConditions
/// recorded at activation; every divergence is a finding carrying route,
/// failed condition, observation time and evidence reference, published to
/// Sentinel. A route with an open finding is suspended; reactivation is
/// refused while findings are open. Inbound evidence ingestion never
/// consults route state.
/// </summary>
public sealed record RouteApprovalConditions(
    string Route,
    string CertificateIdentity,
    string HostKeyFingerprint,
    string MandateStatus,
    string RouteHealth);

public sealed record RouteObservation(
    string CertificateIdentity,
    string HostKeyFingerprint,
    string MandateStatus,
    string RouteHealth,
    string EvidenceRef);

public sealed record RouteFinding(
    string FindingId,
    string Route,
    string FailedCondition,
    DateTimeOffset ObservedAt,
    string EvidenceRef,
    bool Open);

/// <summary>Store of route findings.</summary>
public interface IRouteFindingStore
{
    Task RecordAsync(RouteFinding finding, CancellationToken ct);
    Task<IReadOnlyList<RouteFinding>> OpenFindingsAsync(string route, CancellationToken ct);
    Task CloseAsync(string findingId, string resolutionEvidenceRef, CancellationToken ct);
}

/// <summary>Publication sink for Sentinel escalation (sentinel-escalations).</summary>
public interface ISentinelFindingSink
{
    Task PublishAsync(RouteFinding finding, CancellationToken ct);
}

/// <summary>In-memory findings store.</summary>
public sealed class InMemoryRouteFindingStore : IRouteFindingStore
{
    private readonly object _gate = new();
    private readonly List<RouteFinding> _findings = new();

    public Task RecordAsync(RouteFinding finding, CancellationToken ct)
    {
        lock (_gate) _findings.Add(finding);
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<RouteFinding>> OpenFindingsAsync(string route, CancellationToken ct)
    {
        lock (_gate)
            return Task.FromResult<IReadOnlyList<RouteFinding>>(
                _findings.Where(f => f.Route == route && f.Open).ToList());
    }

    public Task CloseAsync(string findingId, string resolutionEvidenceRef, CancellationToken ct)
    {
        lock (_gate)
        {
            var idx = _findings.FindIndex(f => f.FindingId == findingId && f.Open);
            if (idx >= 0)
                _findings[idx] = _findings[idx] with { Open = false };
        }
        return Task.CompletedTask;
    }
}

/// <summary>
/// Compares route observations with the conditions approved at activation.
/// </summary>
public sealed class RouteAssuranceMonitor
{
    private readonly IRouteFindingStore _store;
    private readonly ISentinelFindingSink _sink;
    private readonly Dictionary<string, bool> _suspended = new(StringComparer.Ordinal);

    public RouteAssuranceMonitor(IRouteFindingStore store, ISentinelFindingSink sink)
    {
        _store = store;
        _sink = sink;
    }

    public bool IsSuspended(string route) => _suspended.TryGetValue(route, out var s) && s;

    /// <summary>
    /// Observe a route's live conditions. Every condition that diverges from
    /// the approved conditions produces a finding published to Sentinel and
    /// suspends the route. Returns the findings raised (empty = clean).
    /// </summary>
    public async Task<IReadOnlyList<RouteFinding>> ObserveAsync(
        RouteApprovalConditions approved,
        RouteObservation observed,
        DateTimeOffset observedAt,
        CancellationToken ct = default)
    {
        var failures = new List<(string condition, string detail)>();
        if (!string.Equals(approved.CertificateIdentity, observed.CertificateIdentity, StringComparison.Ordinal))
            failures.Add(("certificate-identity", $"approved '{approved.CertificateIdentity}' observed '{observed.CertificateIdentity}'"));
        if (!string.Equals(approved.HostKeyFingerprint, observed.HostKeyFingerprint, StringComparison.OrdinalIgnoreCase))
            failures.Add(("host-key", "host key fingerprint diverges from approved pin"));
        if (!string.Equals(approved.MandateStatus, observed.MandateStatus, StringComparison.OrdinalIgnoreCase))
            failures.Add(("mandate-status", $"approved '{approved.MandateStatus}' observed '{observed.MandateStatus}'"));
        if (!string.Equals(approved.RouteHealth, observed.RouteHealth, StringComparison.OrdinalIgnoreCase))
            failures.Add(("route-health", $"approved '{approved.RouteHealth}' observed '{observed.RouteHealth}'"));

        var findings = new List<RouteFinding>();
        foreach (var (condition, detail) in failures)
        {
            var finding = new RouteFinding(
                FindingId: $"rf-{Guid.NewGuid():N}",
                Route: approved.Route,
                FailedCondition: $"{condition}: {detail}",
                ObservedAt: observedAt,
                EvidenceRef: observed.EvidenceRef,
                Open: true);
            await _store.RecordAsync(finding, ct);
            await _sink.PublishAsync(finding, ct);
            findings.Add(finding);
        }

        if (findings.Count > 0)
            _suspended[approved.Route] = true;

        return findings;
    }

    /// <summary>
    /// Mandate-status-only observation path — a mandate status change suspends
    /// the route when it diverges from the approved status.
    /// </summary>
    public Task<IReadOnlyList<RouteFinding>> ObserveMandateAsync(
        RouteApprovalConditions approved,
        string observedMandateStatus,
        string evidenceRef,
        DateTimeOffset observedAt,
        CancellationToken ct = default) =>
        ObserveAsync(approved,
            new RouteObservation(
                approved.CertificateIdentity, approved.HostKeyFingerprint,
                observedMandateStatus, approved.RouteHealth, evidenceRef),
            observedAt, ct);

    /// <summary>Lift the suspension only when no open findings remain.</summary>
    public async Task<bool> TryUnsuspendAsync(string route, CancellationToken ct = default)
    {
        var open = await _store.OpenFindingsAsync(route, ct);
        if (open.Count > 0) return false;
        _suspended[route] = false;
        return true;
    }
}
