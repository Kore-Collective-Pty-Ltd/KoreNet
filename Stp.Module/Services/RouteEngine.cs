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
    private readonly IReadOnlyDictionary<string, IStpRouteAdapter> _adapters;

    public RouteEngine(IRouteRegistry registry, IEnumerable<IStpRouteAdapter> adapters)
    {
        _registry = registry;
        _adapters = adapters.ToDictionary(
            a => AdapterKey(a.Rail, a.Provider), StringComparer.OrdinalIgnoreCase);
    }

    private static string AdapterKey(string rail, string provider) => $"{rail}/{provider}";

    /// <summary>
    /// Candidate routes for the transfer: enabled, certified, eligible, and
    /// currency-compatible — ordered by failover priority. Preferred rail first.
    /// </summary>
    public IReadOnlyList<(RouteEntry Route, IStpRouteAdapter Adapter)> Candidates(CanonicalTransfer t)
    {
        var candidates = new List<(RouteEntry, IStpRouteAdapter)>();

        foreach (var route in _registry.GetRoutes())
        {
            if (!route.StpPermitted)
                continue; // uncertified/disabled routes are skipped, never held
            if (route.SupportedCurrencies.Count > 0 && !route.SupportedCurrencies.Contains(t.Currency))
                continue;
            if (!_adapters.TryGetValue(AdapterKey(route.Rail, route.Provider), out var adapter))
                continue;
            if (!adapter.IsEligible(t))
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
    /// Returns the submission plus the winning route; throws StpException
    /// (REJECT_NO_ROUTE / REJECT_ROUTING_DATA / FAILED_EXTERNAL / FAILED_NETWORK /
    /// RECONCILING via UnknownOutcomeException) when no route can complete.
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

        AdapterOutcomeKind lastOutcome = AdapterOutcomeKind.Rejected;
        string? lastDetail = null;
        var routingErrors = new List<string>();

        foreach (var (route, adapter) in candidates)
        {
            AdapterSubmission submission;
            try
            {
                adapter.ValidateRoutingData(transfer);
            }
            catch (StpException ex) when (ex.Code == StpExceptionStates.REJECT_ROUTING_DATA)
            {
                // Route lacks mandatory data for this rail — try the next
                // equivalent route rather than rejecting the transfer outright.
                routingErrors.Add($"{route.Rail}/{route.Provider}: {ex.Message}");
                continue;
            }

            await recordRouteAttempt(route.Rail, route.Provider);
            submission = await adapter.SubmitAsync(transfer, ct);

            switch (submission.Outcome)
            {
                case AdapterOutcomeKind.Accepted:
                    return new RouteExecution
                    {
                        Rail = route.Rail,
                        Provider = route.Provider,
                        Submission = submission
                    };

                case AdapterOutcomeKind.Rejected:
                case AdapterOutcomeKind.NetworkFailure:
                    // Authenticated reject/failure on this route — try an
                    // equivalent route (rail/provider may change; the economic
                    // instruction is untouched).
                    lastOutcome = submission.Outcome;
                    lastDetail = submission.Detail;
                    transfer.RouteAttempts.Last().Outcome = submission.Outcome.ToString();
                    continue;

                case AdapterOutcomeKind.Unknown:
                    // Never blind-resend: hand the submission to
                    // unknown-outcome resolution on THIS route.
                    return new RouteExecution
                    {
                        Rail = route.Rail,
                        Provider = route.Provider,
                        Submission = submission
                    };
            }
        }

        if (lastOutcome == AdapterOutcomeKind.NetworkFailure)
            throw StpException.NetworkFailed(lastDetail ?? "all candidate routes failed at network level");
        if (lastOutcome == AdapterOutcomeKind.Rejected)
            throw StpException.ExternalRejected(lastDetail ?? "all candidate routes rejected the instruction");
        throw StpException.RoutingData(string.Join("; ", routingErrors));
    }
}

public sealed class RouteExecution
{
    public required string Rail { get; init; }
    public required string Provider { get; init; }
    public required AdapterSubmission Submission { get; init; }
}
