using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Messaging;
using ControlPlaneEvents;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using FleetToolsClient;
using FleetToolsClient.Models;
using KoreAegis.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreAegis.Module.Services;

/// <summary>
/// KoreAegis — Liquidity Shock Absorber.
/// Triage plans are deterministic: identical inputs produce identical PLC ordering and caps.
/// No random tie-breaking; ordering is by corridor priority rank (ascending), then corridor ID lexicographic.
/// </summary>
public sealed class AegisService : IAegisService
{
    private readonly IMessageBus _bus;
    private readonly IControlPlaneEventPublisher _cpEvents;
    private readonly IFleetToolsClient _fleet;
    private readonly ILogger<AegisService> _logger;

    // In-memory triage state per correlation window. Production: backed by distributed cache.
    private readonly Dictionary<string, TriagePlan> _plans = new();
    private readonly object _lock = new();

    public AegisService(
        IMessageBus bus,
        IControlPlaneEventPublisher cpEvents,
        IFleetToolsClient fleet,
        ILogger<AegisService> logger)
    {
        _bus = bus;
        _cpEvents = cpEvents;
        _fleet = fleet;
        _logger = logger;
    }

    public async Task<TriagePlan> ReceiveStressEventAsync(StressEvent stressEvent, CancellationToken ct = default)
    {
        _logger.LogWarning(
            "Aegis: stress event received type={StressType} severity={Severity} correlationId={CorrelationId}",
            stressEvent.StressType, stressEvent.Severity, stressEvent.CorrelationId);

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.LiquidityStressReceived,
            stressEvent.CorrelationId,
            "KoreAegis",
            stressEvent.Severity,
            new { stressEvent.StressType, stressEvent.CorridorId, stressEvent.AffectedAmount, stressEvent.Currency },
            stressEvent.EvidenceRefs,
            ct).ConfigureAwait(false);

        var plan = ComputeTriagePlan(stressEvent);

        lock (_lock)
        {
            _plans[stressEvent.CorrelationId] = plan;
        }

        return plan;
    }

    public async Task<TriagePlan> EmitTriagePlanAsync(string correlationId, CancellationToken ct = default)
    {
        TriagePlan plan;
        lock (_lock)
        {
            if (!_plans.TryGetValue(correlationId, out plan!))
                throw new InvalidOperationException($"No triage plan for correlationId={correlationId}.");
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.TriagePlanEmitted,
            correlationId,
            "KoreAegis",
            "HIGH",
            new { plan.PlanId, plan.PlanHash, CorridorCount = plan.PlcCorridors.Count, plan.SettlementPaused },
            ct: ct).ConfigureAwait(false);

        _logger.LogInformation(
            "Aegis: triage plan emitted planId={PlanId} hash={PlanHash} correlationId={CorrelationId}",
            plan.PlanId, plan.PlanHash, correlationId);

        return plan;
    }

    public async Task ApproveAsync(AegisApproveRequest request, CancellationToken ct = default)
    {
        TriagePlan plan;
        lock (_lock)
        {
            if (!_plans.TryGetValue(request.CorrelationId, out plan!))
                throw new InvalidOperationException($"No triage plan for correlationId={request.CorrelationId}.");
        }

        // Fail closed: plan hash must match exactly.
        if (!string.Equals(plan.PlanHash, request.PlanHash, StringComparison.Ordinal))
        {
            await _fleet.PublishErrorAsync(new PublishErrorRequest
            {
                CorrelationId = request.CorrelationId,
                Severity = "CRITICAL",
                Topic = "korenet-settlement-errors",
                Source = "KoreAegis",
                AgentId = "korenet-aegis",
                SenderAgentId = "korenet-aegis",
                Error = new ErrorPayload
                {
                    Code = "AEGIS_PLAN_HASH_MISMATCH",
                    Message = $"Plan hash mismatch: expected {plan.PlanHash}, got {request.PlanHash}",
                    Category = "settlement"
                },
                Context = new { request.PlanId }
            }, ct).ConfigureAwait(false);

            throw new InvalidOperationException(
                $"Aegis: triage plan hash mismatch for planId={request.PlanId}. Approval rejected.");
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.AegisPlanApproved,
            request.CorrelationId,
            "KoreAegis",
            "INFO",
            new { request.PlanId, request.Approver, request.PlanHash },
            ct: ct).ConfigureAwait(false);

        _logger.LogInformation(
            "Aegis: plan approved planId={PlanId} approver={Approver} correlationId={CorrelationId}",
            request.PlanId, request.Approver, request.CorrelationId);
    }

    /// <summary>Exposed for unit testing: deterministic plan computation with no side-effects.</summary>
    public TriagePlan CreateTriagePlan(StressEvent stressEvent) => ComputeTriagePlan(stressEvent);

    /// <summary>
    /// Deterministic triage plan computation.
    /// PLC ordering: ascending priority rank, then lexicographic corridor ID.
    /// No random elements — same inputs always yield same plan.
    /// </summary>
    private static TriagePlan ComputeTriagePlan(StressEvent stressEvent)
    {
        // Deterministic PLC ordering: fixed corridors sorted by priority rank asc, corridor ID asc.
        var corridors = GetDefaultPlcCorridors(stressEvent)
            .OrderBy(c => c.PriorityRank)
            .ThenBy(c => c.CorridorId, StringComparer.Ordinal)
            .Select((c, i) => c with { PriorityRank = i + 1 })
            .ToList();

        bool settlementPaused = stressEvent.StressType is StressType.SentinelHalt or StressType.VaultIlliquidity;
        decimal totalLiquidity = corridors.Sum(c => c.MaxCap - c.ReservedAmount);

        var planData = new
        {
            stressEvent.CorrelationId,
            stressEvent.StressType,
            Corridors = corridors.Select(c => new { c.PriorityRank, c.CorridorId, c.MaxCap })
        };

        string planHash = ComputeSha256(JsonSerializer.Serialize(planData));

        return new TriagePlan
        {
            CorrelationId = stressEvent.CorrelationId,
            StressEventId = stressEvent.EventId,
            PlcCorridors = corridors,
            TotalAvailableLiquidity = totalLiquidity,
            SettlementPaused = settlementPaused,
            PlanHash = planHash,
            LickSignable = true
        };
    }

    private static IEnumerable<PriorityLiquidityCorridor> GetDefaultPlcCorridors(StressEvent stressEvent)
    {
        // Default PLC set — production: loaded from KoreNation entitlement store.
        yield return new PriorityLiquidityCorridor { PriorityRank = 1, CorridorId = "ZA-USD", MaxCap = 5_000_000m, ReservedAmount = 500_000m };
        yield return new PriorityLiquidityCorridor { PriorityRank = 2, CorridorId = "ZA-EUR", MaxCap = 3_000_000m, ReservedAmount = 300_000m };
        yield return new PriorityLiquidityCorridor { PriorityRank = 3, CorridorId = "ZA-GBP", MaxCap = 2_000_000m, ReservedAmount = 200_000m };
        yield return new PriorityLiquidityCorridor { PriorityRank = 4, CorridorId = "ZA-ZAR", MaxCap = 10_000_000m, ReservedAmount = 1_000_000m };

        // Freeze the affected corridor if specified.
        if (!string.IsNullOrWhiteSpace(stressEvent.CorridorId))
            yield return new PriorityLiquidityCorridor
            {
                PriorityRank = 99,
                CorridorId = stressEvent.CorridorId,
                MaxCap = 0m,
                ReservedAmount = 0m,
                Status = "frozen"
            };
    }

    private static string ComputeSha256(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
