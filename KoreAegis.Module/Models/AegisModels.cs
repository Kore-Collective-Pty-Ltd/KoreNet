using System.Text.Json.Serialization;

namespace KoreAegis.Module.Models;

/// <summary>
/// Stress event input to Aegis — triggers liquidity triage calculation.
/// Sources: rail freeze, correspondent failure, vault illiquidity, drift breach, Sentinel halt.
/// </summary>
public sealed record StressEvent
{
    [JsonPropertyName("event_id")]
    public string EventId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("stress_type")]
    public required StressType StressType { get; init; }

    [JsonPropertyName("severity")]
    public required string Severity { get; init; }

    [JsonPropertyName("corridor_id")]
    public string? CorridorId { get; init; }

    [JsonPropertyName("affected_amount")]
    public decimal? AffectedAmount { get; init; }

    [JsonPropertyName("currency")]
    public string? Currency { get; init; }

    [JsonPropertyName("source")]
    public required string Source { get; init; }

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("received_at")]
    public DateTimeOffset ReceivedAt { get; init; } = DateTimeOffset.UtcNow;
}

public enum StressType
{
    RailFreeze,
    CorrespondentFailure,
    VaultIlliquidity,
    DriftBreach,
    SentinelHalt,
    SettlementTimeout,
    LiquidityShortfall
}

/// <summary>
/// Deterministic triage plan produced by Aegis.
/// Ordering is deterministic — same inputs always produce same plan (no random tie-breaking).
/// </summary>
public sealed record TriagePlan
{
    [JsonPropertyName("plan_id")]
    public string PlanId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("stress_event_id")]
    public required string StressEventId { get; init; }

    [JsonPropertyName("plc_corridors")]
    public IReadOnlyList<PriorityLiquidityCorridor> PlcCorridors { get; init; } = [];

    [JsonPropertyName("total_available_liquidity")]
    public decimal TotalAvailableLiquidity { get; init; }

    [JsonPropertyName("settlement_paused")]
    public bool SettlementPaused { get; init; }

    [JsonPropertyName("plan_hash")]
    public string PlanHash { get; init; } = string.Empty;

    [JsonPropertyName("created_at")]
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;

    [JsonPropertyName("lick_signable")]
    public bool LickSignable { get; init; }
}

/// <summary>Priority Liquidity Corridor — deterministic ordering by priority rank.</summary>
public sealed record PriorityLiquidityCorridor
{
    [JsonPropertyName("priority_rank")]
    public required int PriorityRank { get; init; }

    [JsonPropertyName("corridor_id")]
    public required string CorridorId { get; init; }

    [JsonPropertyName("max_cap")]
    public decimal MaxCap { get; init; }

    [JsonPropertyName("reserved_amount")]
    public decimal ReservedAmount { get; init; }

    [JsonPropertyName("status")]
    public string Status { get; init; } = "active";
}

public sealed record AegisApproveRequest
{
    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("plan_id")]
    public required string PlanId { get; init; }

    [JsonPropertyName("plan_hash")]
    public required string PlanHash { get; init; }

    [JsonPropertyName("approver")]
    public required string Approver { get; init; }
}
