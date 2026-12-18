using System.ComponentModel.DataAnnotations;
using Fabric.Data.Data.Models;

namespace Block07.Module.Models;

/// <summary>Request to extinguish a sovereign debt obligation.</summary>
public sealed record ExtinguishmentRequest
{
    [Required] public string RequestId { get; init; } = string.Empty;
    [Required] public string ObligationId { get; init; } = string.Empty;
    [Required] public string ObligationHolder { get; init; } = string.Empty;
    [Required] public string ObligationDebtor { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal AmountToExtinguish { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    [Required] public string ExtinguishmentMethod { get; init; } = string.Empty; // PAYMENT, NOVATION, SET_OFF, WRITE_OFF, TREATY
    public string? SettlementProofRef { get; init; }
    public string? TreatyRef { get; init; }
    public string? AuthorisingOperatorId { get; init; }
}

// ExtinguishmentRecord moved to Fabric.Data.Data.Models alongside the persistence entities.

/// <summary>Block07 audit summary.</summary>
public sealed record Block07AuditSummary
{
    public long TotalRecords { get; init; }
    public decimal TotalExtinguishedUsd { get; init; }
    public DateTimeOffset OldestRecord { get; init; }
    public DateTimeOffset LatestRecord { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset GeneratedAt { get; init; } = DateTimeOffset.UtcNow;
}
