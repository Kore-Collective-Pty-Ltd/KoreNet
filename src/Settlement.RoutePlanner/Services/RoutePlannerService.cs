using KoreNet.Common.Eventing;
using KoreNet.Settlement.RoutePlanner.Models;
using KoreNet.Settlement.RoutePlanner.Policies;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Settlement.RoutePlanner.Services;

/// <summary>
/// Deterministic, policy-driven route planner.
/// Same TxIntent + snapshotVersion always produces the same RouteDecision.
/// </summary>
public sealed class RoutePlannerService
{
    private readonly IEnumerable<IRoutingPolicy> _policies;
    private readonly ILiquiditySnapshotProvider _liquidityProvider;
    private readonly IEventPublisher _publisher;
    private readonly ILogger<RoutePlannerService> _log;
    private const string PolicyVersion = "v1.0.0";

    public RoutePlannerService(
        IEnumerable<IRoutingPolicy> policies,
        ILiquiditySnapshotProvider liquidityProvider,
        IEventPublisher publisher,
        ILogger<RoutePlannerService> log)
    {
        _policies         = policies.OrderBy(p => p.Order);
        _liquidityProvider = liquidityProvider;
        _publisher        = publisher;
        _log              = log;
    }

    public async Task<RouteDecision> PlanAsync(TxIntent intent, CancellationToken ct = default)
    {
        _log.LogInformation(
            "RoutePlanner: planning {CorrelationId} {Amount} {Asset} {SourceNet}->{DestNet}",
            intent.CorrelationId, intent.Amount, intent.Asset, intent.SourceNet, intent.DestNet);

        var snapshot        = await _liquidityProvider.GetSnapshotAsync(intent, ct);
        var snapshotVersion = intent.SnapshotVersion ?? snapshot.Version;
        var candidates      = await BuildCandidatesAsync(intent, snapshot, ct);

        // Apply policies in order — each may filter or throw
        try
        {
            foreach (var policy in _policies)
                candidates = (List<RouteCandidate>)await policy.ApplyAsync(intent, candidates, ct);
        }
        catch (RoutingPolicyException ex)
        {
            var errEvent = new ErrorEvent
            {
                ErrorCode     = ex.ErrorCode,
                Message       = ex.Message,
                Component     = "Settlement.RoutePlanner",
                Severity      = ErrorSeverity.Error,
                CorrelationId = intent.CorrelationId
            };
            await _publisher.PublishErrorAsync(errEvent, ServiceBusTopics.SettlementErrors, ct);
            throw;
        }

        var best = candidates.OrderByDescending(c => c.Score).ThenBy(c => c.TotalCost).First();

        var decision = new RouteDecision
        {
            RouteId              = DeterministicId(intent, snapshotVersion),
            Intent               = intent,
            Steps                = best.Steps,
            TotalCost            = best.TotalCost,
            ExpectedSettlementUtc= best.EstimatedSettlementUtc,
            PolicyVersion        = PolicyVersion,
            ReasonTrace          = best.ReasonTrace.ToArray(),
            SnapshotVersion      = snapshotVersion
        };

        // Publish RouteDecided event
        var envelope = EventEnvelope.Create(
            "settlement.route.decided",
            decision,
            correlationId: intent.CorrelationId);
        await _publisher.PublishAsync(envelope, ServiceBusTopics.SettlementErrors, ct);

        // Publish DecisionTrace
        var trace = EventEnvelope.Create(
            "settlement.route.decision_trace",
            new { decision.RouteId, decision.ReasonTrace, decision.PolicyVersion, decision.SnapshotVersion },
            correlationId: intent.CorrelationId);
        await _publisher.PublishAsync(trace, ServiceBusTopics.SettlementErrors, ct);

        _log.LogInformation(
            "RoutePlanner: decided RouteId={RouteId} for {CorrelationId}",
            decision.RouteId, intent.CorrelationId);

        return decision;
    }

    /// <summary>Deterministic ID: SHA-256 of intent + snapshotVersion, hex-encoded.</summary>
    private static string DeterministicId(TxIntent intent, string snapshotVersion)
    {
        var key = JsonSerializer.Serialize(new
        {
            intent.Amount, intent.Asset, intent.SourceNet, intent.DestNet,
            intent.RiskTier, intent.SettlementType, intent.ClientId,
            intent.DeadlineUtc, snapshotVersion
        });
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(key));
        return Convert.ToHexString(hash).ToLowerInvariant()[..16];
    }

    private async Task<List<RouteCandidate>> BuildCandidatesAsync(
        TxIntent intent,
        LiquiditySnapshot snapshot,
        CancellationToken ct)
    {
        // Build rail-candidates from snapshot availability
        var candidates = new List<RouteCandidate>();

        foreach (var rail in snapshot.AvailableRails)
        {
            if (snapshot.Available.TryGetValue(rail.Key, out var avail) && avail >= intent.Amount)
            {
                candidates.Add(new RouteCandidate
                {
                    Steps = new[]
                    {
                        new RouteStep
                        {
                            Rail      = rail.Key,
                            FromNet   = intent.SourceNet,
                            ToNet     = intent.DestNet,
                            Provider  = rail.Value,
                            EstimatedCost     = intent.Amount * 0.001m,
                            EstimatedDuration = TimeSpan.FromMinutes(30)
                        }
                    },
                    TotalCost            = intent.Amount * 0.001m,
                    EstimatedSettlementUtc = DateTimeOffset.UtcNow.AddMinutes(30),
                    Score                = snapshot.HealthScores.GetValueOrDefault(rail.Key, 1.0),
                    ReasonTrace          = [$"Rail {rail.Key} available {avail} >= {intent.Amount}"]
                });
            }
        }

        if (candidates.Count == 0)
        {
            var err = new ErrorEvent
            {
                ErrorCode     = ErrorCodes.RoutingNoEligibleRoute,
                Message       = $"No eligible route found for {intent.SourceNet}->{intent.DestNet} {intent.Amount} {intent.Asset}",
                Component     = "Settlement.RoutePlanner",
                Severity      = ErrorSeverity.Error,
                CorrelationId = intent.CorrelationId
            };
            await _publisher.PublishErrorAsync(err, ServiceBusTopics.SettlementErrors, ct);
            throw new RoutingPolicyException(ErrorCodes.RoutingNoEligibleRoute, err.Message);
        }

        return candidates;
    }
}

public interface ILiquiditySnapshotProvider
{
    Task<LiquiditySnapshot> GetSnapshotAsync(TxIntent intent, CancellationToken ct = default);
}

public sealed record LiquiditySnapshot
{
    public required string Version { get; init; }
    public Dictionary<string, decimal> Available      { get; init; } = [];
    public Dictionary<string, string>  AvailableRails { get; init; } = [];
    public Dictionary<string, double>  HealthScores   { get; init; } = [];
}
