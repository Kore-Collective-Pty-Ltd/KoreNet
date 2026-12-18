using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Automatic route engine (handoff routeEngine). Selects an enabled + certified
/// route, executes via the unified adapter, and fails over to an equivalent
/// route on external rejection or network failure. Failover may change rail or
/// provider — NEVER beneficiary or approved destination. No silent fallback:
/// every attempt is recorded in the transfer's attempt ledger.
/// </summary>
public sealed class RouteEngine
{
    private readonly IRouteRegistry _registry;
    private readonly IReadOnlyList<IRouteAdapter> _adapters;

    public RouteEngine(IRouteRegistry registry, IEnumerable<IRouteAdapter> adapters)
    {
        _registry = registry;
        _adapters = adapters.ToList();
    }

    private IRouteAdapter? AdapterFor(string rail, string provider) =>
        _adapters.FirstOrDefault(a =>
            string.Equals(a.Rail, rail, StringComparison.OrdinalIgnoreCase) &&
            string.Equals(a.Provider, provider, StringComparison.OrdinalIgnoreCase))
        ?? _adapters.FirstOrDefault(a =>
            string.Equals(a.Rail, rail, StringComparison.OrdinalIgnoreCase));

    /// <summary>
    /// Candidate routes for the transfer: enabled, certified, eligible, and
    /// currency-compatible — ordered preferred-rail-first then failover priority.
    /// Uncertified/disabled routes are simply never candidates (route disabled),
    /// never a per-transfer hold.
    /// </summary>
    public IReadOnlyList<(RouteEntry Route, IRouteAdapter Adapter)> Candidates(CanonicalTransfer t)
    {
        var candidates = new List<(RouteEntry, IRouteAdapter)>();

        foreach (var route in _registry.GetRoutes())
        {
            if (!route.StpPermitted)
                continue;
            if (route.SupportedCurrencies.Count > 0 && !route.SupportedCurrencies.Contains(t.Currency))
                continue;
            var adapter = AdapterFor(route.Rail, route.Provider);
            if (adapter is null || !adapter.IsEligible(t))
                continue;
            candidates.Add((route, adapter));
        }

        return candidates
            .OrderBy(c => c.Item1.Rail == t.PreferredRail ? 0 : 1)
            .ThenBy(c => c.Item1.Priority)
            .ToList();
    }

    /// <summary>
    /// Route and submit with automatic equivalent-route failover.
    /// Returns the submission plus the winning route. Throws deterministic
    /// StpException when no route can complete — never holds.
    /// </summary>
    public async Task<RouteExecution> ExecuteAsync(
        CanonicalTransfer transfer,
        Func<string, string, Task> recordRouteAttempt,
        CancellationToken ct)
    {
        var candidates = Candidates(transfer);
        if (candidates.Count == 0)
            throw StpException.NoRoute(
                $"no enabled+certified route can serve {transfer.Currency} transfer to {transfer.Destination.Kind}");

        AdapterOutcome lastOutcome = AdapterOutcome.Rejected;
        string? lastDetail = null;
        var routingErrors = new List<string>();
        var attempted = false;

        foreach (var (route, adapter) in candidates)
        {
            // Mandatory routing data is validated inside the adapter before
            // anything goes on the wire; a data-poor route is skipped for an
            // equivalent route rather than rejecting the transfer outright.
            var missing = adapter.RequiredRoutingAttributes
                .Where(a => !transfer.RoutingAttributes.TryGetValue(a, out var v) || string.IsNullOrWhiteSpace(v))
                .ToList();
            if (missing.Count > 0)
            {
                routingErrors.Add($"{route.Rail}/{route.Provider}: missing {string.Join(", ", missing)}");
                continue;
            }

            attempted = true;
            await recordRouteAttempt(route.Rail, route.Provider);
            // In-memory attempt evidence — the persistence callback above
            // records to SQL but does not touch the transfer object; the
            // engine owns the in-memory mirror used for outcome annotation.
            transfer.RouteAttempts.Add(new RouteAttempt { Rail = route.Rail, Provider = route.Provider });

            AdapterSubmissionResult submission;
            try
            {
                submission = await adapter.SubmitAsync(transfer, ct);
            }
            catch (StpException ex) when (ex.Code == StpExceptionStates.REJECT_ROUTING_DATA)
            {
                routingErrors.Add($"{route.Rail}/{route.Provider}: {ex.Message}");
                continue;
            }

            switch (submission.Outcome)
            {
                case AdapterOutcome.Accepted:
                    return new RouteExecution
                    {
                        Rail = route.Rail,
                        Provider = route.Provider,
                        Submission = submission
                    };

                case AdapterOutcome.Rejected:
                    // Authenticated reject on this route — try an equivalent
                    // route. Rail/provider may change; beneficiary and approved
                    // destination never do.
                    lastOutcome = AdapterOutcome.Rejected;
                    lastDetail = submission.Error;
                    transfer.RouteAttempts.Last().Outcome = nameof(AdapterOutcome.Rejected);
                    continue;

                case AdapterOutcome.Unknown:
                    // Never blind-resend: hand off to RECONCILING resolution.
                    return new RouteExecution
                    {
                        Rail = route.Rail,
                        Provider = route.Provider,
                        Submission = submission
                    };
            }
        }

        if (!attempted && routingErrors.Count > 0)
            throw StpException.RoutingData(string.Join("; ", routingErrors));
        if (lastOutcome == AdapterOutcome.Rejected)
            throw StpException.ExternalRejected(lastDetail ?? "all candidate routes rejected the instruction");
        throw StpException.RoutingData(string.Join("; ", routingErrors));
    }
}

public sealed class RouteExecution
{
    public required string Rail { get; init; }
    public required string Provider { get; init; }
    public required AdapterSubmissionResult Submission { get; init; }
}
