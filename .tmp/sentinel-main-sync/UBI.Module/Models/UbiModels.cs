using System.ComponentModel.DataAnnotations;

namespace UBI.Module.Models;

/// <summary>UBI recipient — verified sovereign identity holder eligible for distribution.</summary>
public sealed record UbiRecipient
{
    [Required] public string RecipientId { get; init; } = string.Empty;
    [Required] public string KoreIdRef { get; init; } = string.Empty; // Link to KoreID.Module identity
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string WalletAddress { get; init; } = string.Empty;
    public string Status { get; init; } = "PENDING_VERIFICATION";
    public string? BiometricRef { get; init; }
    public DateTimeOffset EnrolledAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? VerifiedAt { get; init; }
}

/// <summary>UBI distribution cycle — monthly, quarterly, annual.</summary>
public sealed record DistributionCycle
{
    [Required] public string CycleId { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string CycleType { get; init; } = string.Empty; // MONTHLY, QUARTERLY, ANNUAL
    [Required, Range(0.01, double.MaxValue)] public decimal AmountPerRecipient { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public int TotalRecipients { get; init; }
    public decimal TotalDistributed { get; init; }
    public string Status { get; init; } = "PENDING";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ScheduledAt { get; init; }
    public DateTimeOffset? CompletedAt { get; init; }
}

/// <summary>UBI smart contract registration — on-chain enforcement of distribution rules.</summary>
public sealed record UbiContract
{
    [Required] public string ContractId { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string ContractType { get; init; } = string.Empty; // FIXED, CONDITIONAL, PROGRESSIVE
    [Required, Range(0.01, double.MaxValue)] public decimal BaseAmount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string? Conditions { get; init; }
    public string ChainRef { get; init; } = string.Empty;
    public string Status { get; init; } = "DRAFT";
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Individual UBI payment disbursement record.</summary>
public sealed record UbiDisbursement
{
    public string DisbursementId { get; init; } = string.Empty;
    public string CycleId { get; init; } = string.Empty;
    public string RecipientId { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string PaymentRef { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset DisbursedAt { get; init; } = DateTimeOffset.UtcNow;
}
