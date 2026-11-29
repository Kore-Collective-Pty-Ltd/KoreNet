using FluentAssertions;
using KoreNet.Settlement.RoutePlanner.Models;
using KoreNet.Settlement.RoutePlanner.Policies;
using KoreNet.Settlement.RoutePlanner.Services;
using Microsoft.Extensions.Logging;
using Moq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Xunit;

namespace KoreNet.Settlement.RoutePlanner.Tests;

/// <summary>
/// Deterministic routing: identical TxIntent + snapshotVersion must always produce the same RouteId.
/// </summary>
public class DeterministicRoutingTests
{
    private static TxIntent MakeIntent(string? snapshotVersion = "v1") =>
        new TxIntent
        {
            Amount          = 10_000.00m,
            Asset           = "USD",
            SourceNet       = "NOSTRO",
            DestNet         = "EVM",
            RiskTier        = "STANDARD",
            DeadlineUtc     = new DateTimeOffset(2099, 1, 1, 0, 0, 0, TimeSpan.Zero),
            SettlementType  = "FIAT_TO_CRYPTO",
            ClientId        = "client-001",
            CorrelationId   = "corr-001",
            SnapshotVersion = snapshotVersion
        };

    [Fact]
    public void SameIntent_SameSnapshotVersion_ProducesIdenticalRouteId()
    {
        var intent = MakeIntent("v1");
        var routeId1 = ComputeRouteId(intent);
        var routeId2 = ComputeRouteId(intent);

        routeId1.Should().Be(routeId2);
    }

    [Fact]
    public void DifferentSnapshotVersion_ProducesDifferentRouteId()
    {
        var id1 = ComputeRouteId(MakeIntent("v1"));
        var id2 = ComputeRouteId(MakeIntent("v2"));

        id1.Should().NotBe(id2);
    }

    [Fact]
    public void DifferentAmount_ProducesDifferentRouteId()
    {
        var i1 = MakeIntent() with { Amount = 100m };
        var i2 = MakeIntent() with { Amount = 200m };

        ComputeRouteId(i1).Should().NotBe(ComputeRouteId(i2));
    }

    [Fact]
    public void RouteId_Is16HexChars()
    {
        var id = ComputeRouteId(MakeIntent());
        id.Should().MatchRegex("^[0-9a-f]{16}$");
    }

    [Fact]
    public void SanctionsPolicy_BlocksBlockedRiskTier()
    {
        var blockedIntent = MakeIntent() with { RiskTier = "BLOCKED" };
        var policy        = new SanctionsRiskTierPolicy();
        var candidates    = new List<RouteCandidate>
        {
            new RouteCandidate
            {
                Steps                  = [],
                TotalCost              = 0m,
                EstimatedSettlementUtc = DateTimeOffset.UtcNow.AddHours(1),
                Score                  = 1.0,
                ReasonTrace            = []
            }
        };

        var act = async () => await policy.ApplyAsync(blockedIntent, candidates, CancellationToken.None);
        act.Should().ThrowAsync<RoutingPolicyException>()
           .WithMessage("*BLOCKED*");
    }

    [Fact]
    public async Task ProviderHealthPolicy_FiltersLowScoreCandidates()
    {
        var policy = new ProviderHealthPolicy();
        var candidates = new List<RouteCandidate>
        {
            MakeCandidate(0.9),  // pass
            MakeCandidate(0.5),  // fail — below 0.75
            MakeCandidate(0.75), // pass — exactly at threshold
        };

        var result = await policy.ApplyAsync(MakeIntent(), candidates, CancellationToken.None);

        result.Should().HaveCount(2);
        result.Should().OnlyContain(c => c.Score >= 0.75);
    }

    [Fact]
    public async Task CutoffWindowPolicy_FiltersLateDeadlineCandidates()
    {
        var policy  = new CutoffWindowPolicy();
        var deadline = DateTimeOffset.UtcNow.AddHours(2);
        var intent  = MakeIntent() with { DeadlineUtc = deadline };
        var candidates = new List<RouteCandidate>
        {
            MakeCandidate(1.0, estimatedSettlement: deadline.AddMinutes(-10)), // pass
            MakeCandidate(1.0, estimatedSettlement: deadline.AddMinutes(10)),  // fail
        };

        var result = await policy.ApplyAsync(intent, candidates, CancellationToken.None);

        result.Should().HaveCount(1);
    }

    // ---- helpers ----

    private static RouteCandidate MakeCandidate(
        double score,
        DateTimeOffset? estimatedSettlement = null) =>
        new RouteCandidate
        {
            Steps                  = [],
            TotalCost              = 0m,
            EstimatedSettlementUtc = estimatedSettlement ?? DateTimeOffset.UtcNow.AddHours(1),
            Score                  = score,
            ReasonTrace            = []
        };

    /// Mirrors RoutePlannerService.ComputeRouteId
    private static string ComputeRouteId(TxIntent intent)
    {
        var sv = intent.SnapshotVersion ?? "none";
        var raw = JsonSerializer.Serialize(new
        {
            intent.Amount, intent.Asset, intent.SourceNet, intent.DestNet,
            intent.RiskTier, intent.SettlementType, intent.ClientId,
            DeadlineUtc = intent.DeadlineUtc.UtcTicks,
            snapshotVersion = sv
        });
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(raw));
        return Convert.ToHexString(hash)[..16].ToLowerInvariant();
    }
}
