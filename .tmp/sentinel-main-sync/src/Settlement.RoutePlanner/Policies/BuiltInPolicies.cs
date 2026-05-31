using KoreNet.Settlement.RoutePlanner.Models;
using KoreNet.Settlement.RoutePlanner.Policies;

namespace KoreNet.Settlement.RoutePlanner.Policies;

/// <summary>Rejects routes where the provider health score is below threshold.</summary>
public sealed class ProviderHealthPolicy : IRoutingPolicy
{
    public string Name  => "ProviderHealth";
    public int    Order => 10;

    private readonly double _minHealthScore;

    public ProviderHealthPolicy(double minHealthScore = 0.75)
        => _minHealthScore = minHealthScore;

    public Task<IReadOnlyList<RouteCandidate>> ApplyAsync(
        TxIntent intent,
        IReadOnlyList<RouteCandidate> candidates,
        CancellationToken ct = default)
    {
        var filtered = candidates
            .Where(c => c.Score >= _minHealthScore)
            .ToList();

        if (filtered.Count == 0)
            throw new RoutingPolicyException(
                KoreNet.Common.Eventing.ErrorCodes.RoutingNoEligibleRoute,
                $"No provider with health score >= {_minHealthScore} for {intent.SourceNet}->{intent.DestNet}");

        return Task.FromResult<IReadOnlyList<RouteCandidate>>(filtered);
    }
}

/// <summary>Applies sanctions/risk-tier gate: blocks High risk on restricted rails.</summary>
public sealed class SanctionsRiskTierPolicy : IRoutingPolicy
{
    public string Name  => "SanctionsRiskTier";
    public int    Order => 5;

    private static readonly HashSet<string> RestrictedRails =
        ["SWIFT", "SEPA", "ACH"];

    public Task<IReadOnlyList<RouteCandidate>> ApplyAsync(
        TxIntent intent,
        IReadOnlyList<RouteCandidate> candidates,
        CancellationToken ct = default)
    {
        if (intent.RiskTier.Equals("BLOCKED", StringComparison.OrdinalIgnoreCase))
            throw new RoutingPolicyException(
                KoreNet.Common.Eventing.ErrorCodes.RoutingPolicyConflict,
                $"Client {intent.ClientId} is BLOCKED — routing rejected.");

        if (intent.RiskTier.Equals("HIGH", StringComparison.OrdinalIgnoreCase))
        {
            var filtered = candidates
                .Where(c => !c.Steps.Any(s => RestrictedRails.Contains(s.Rail)))
                .ToList();
            return Task.FromResult<IReadOnlyList<RouteCandidate>>(filtered);
        }

        return Task.FromResult(candidates);
    }
}

/// <summary>Rejects routes that cannot settle before the deadline.</summary>
public sealed class CutoffWindowPolicy : IRoutingPolicy
{
    public string Name  => "CutoffWindow";
    public int    Order => 20;

    public Task<IReadOnlyList<RouteCandidate>> ApplyAsync(
        TxIntent intent,
        IReadOnlyList<RouteCandidate> candidates,
        CancellationToken ct = default)
    {
        var filtered = candidates
            .Where(c => c.EstimatedSettlementUtc <= intent.DeadlineUtc)
            .ToList();

        if (filtered.Count == 0)
            throw new RoutingPolicyException(
                KoreNet.Common.Eventing.ErrorCodes.RoutingNoEligibleRoute,
                $"No route can settle before deadline {intent.DeadlineUtc:O}");

        return Task.FromResult<IReadOnlyList<RouteCandidate>>(filtered);
    }
}
