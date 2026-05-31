using FluentAssertions;
using KoreAegis.Module.Models;
using KoreAegis.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreAegis.Module.Tests;

public sealed class TriagePlanDeterminismTests
{
    private static AegisService BuildService() =>
        new(null!, null!, null!, NullLogger<AegisService>.Instance);

    private static StressEvent BuildStressEvent(string? correlationId = null) => new()
    {
        EventId = "evt-001",
        CorrelationId = correlationId ?? "corr-det-001",
        StressType = StressType.LiquidityShortfall,
        Severity = "HIGH",
        Source = "test",
        EvidenceRefs = ["ev-001"],
        ReceivedAt = DateTimeOffset.Parse("2025-01-01T12:00:00Z")
    };

    [Fact]
    public void Same_stress_event_produces_same_plan_hash()
    {
        var svc = BuildService();
        var evt = BuildStressEvent();

        var plan1 = svc.CreateTriagePlan(evt);
        var plan2 = svc.CreateTriagePlan(evt);

        plan1.PlanHash.Should().Be(plan2.PlanHash);
    }

    [Fact]
    public void Plan_hash_differs_for_different_corridor_sets()
    {
        var svc = BuildService();
        var evt1 = BuildStressEvent("corr-a");
        var evt2 = BuildStressEvent("corr-b");

        var plan1 = svc.CreateTriagePlan(evt1);
        var plan2 = svc.CreateTriagePlan(evt2);

        // Different correlationIds → different events → different hashes.
        plan1.PlanHash.Should().NotBe(plan2.PlanHash);
    }

    [Fact]
    public void Priority_corridors_are_sorted_deterministically_by_rank_then_corridor_id()
    {
        var svc = BuildService();
        var plan = svc.CreateTriagePlan(BuildStressEvent());

        for (int i = 0; i < plan.PlcCorridors.Count - 1; i++)
        {
            var a = plan.PlcCorridors[i];
            var b = plan.PlcCorridors[i + 1];

            if (a.PriorityRank == b.PriorityRank)
            {
                string.Compare(a.CorridorId, b.CorridorId, StringComparison.Ordinal)
                    .Should().BeLessThanOrEqualTo(0,
                        $"same rank {a.PriorityRank}: {a.CorridorId} must come before {b.CorridorId}");
            }
            else
            {
                a.PriorityRank.Should().BeLessOrEqualTo(b.PriorityRank,
                    $"rank must be ascending: {a.PriorityRank} before {b.PriorityRank}");
            }
        }
    }

    [Fact]
    public void Sentinel_halt_stress_type_pauses_settlement()
    {
        var svc = BuildService();
        var plan = svc.CreateTriagePlan(new StressEvent
        {
            EventId = "evt-halt-001",
            CorrelationId = "corr-halt",
            StressType = StressType.SentinelHalt,
            Severity = "CRITICAL",
            Source = "sentinel",
            ReceivedAt = DateTimeOffset.UtcNow
        });

        plan.SettlementPaused.Should().BeTrue();
    }

    [Fact]
    public void VaultIlliquidity_stress_type_pauses_settlement()
    {
        var svc = BuildService();
        var plan = svc.CreateTriagePlan(new StressEvent
        {
            EventId = "evt-vault-001",
            CorrelationId = "corr-vault",
            StressType = StressType.VaultIlliquidity,
            Severity = "CRITICAL",
            Source = "vault",
            ReceivedAt = DateTimeOffset.UtcNow
        });

        plan.SettlementPaused.Should().BeTrue();
    }

    [Fact]
    public void LiquidityShortfall_does_not_pause_settlement()
    {
        var svc = BuildService();
        var plan = svc.CreateTriagePlan(BuildStressEvent());
        plan.SettlementPaused.Should().BeFalse();
    }
}
