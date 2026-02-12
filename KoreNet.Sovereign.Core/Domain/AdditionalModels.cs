using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Alias for TitleRegistration to support service interfaces.
/// </summary>
public class TitleRecord : TitleRegistration { }

/// <summary>
/// Alias for NetworkMember to support service interfaces.
/// </summary>
public class MemberBank : NetworkMember
{
    public MemberBankStatus Status { get; set; } = MemberBankStatus.PENDING;
    public DateTime? RegisteredAtUtc { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public new string? SuspensionReason { get; set; }
    public new string? TerminationReason { get; set; }
    public List<ServiceSubscription> ServiceSubscriptions { get; set; } = new();
}

/// <summary>
/// Beneficial owner record for custodial trust.
/// </summary>
public class BeneficialOwner
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TitleId { get; set; }
    public string OwnerId { get; set; } = string.Empty;
    public string OwnerName { get; set; } = string.Empty;
    public decimal OwnershipPercentage { get; set; }
    public bool IsActive { get; set; } = true;
    public string? TerminationReason { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Liquidity backstop for reserve management.
/// </summary>
public class LiquidityBackstop
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string Name { get; set; } = string.Empty;
    public decimal TotalCapacity { get; set; }
    public decimal AvailableCapacity { get; set; }
    public decimal UtilizedAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Backstop drawdown record.
/// </summary>
public class BackstopDrawdown
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid BackstopId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Purpose { get; set; } = string.Empty;
    public BackstopDrawdownStatus Status { get; set; } = BackstopDrawdownStatus.Requested;
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? DisbursedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Backstop replenishment record.
/// </summary>
public class BackstopReplenishment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid BackstopId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Source { get; set; } = string.Empty;
    public DateTime ReplenishedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Currency backing record for reserve.
/// </summary>
public class CurrencyBacking
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal BackingRatio { get; set; }
    public decimal TotalBacked { get; set; }
    public decimal TotalIssued { get; set; }
    public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Rebalancing event for reserve.
/// </summary>
public class RebalancingEvent
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string Reason { get; set; } = string.Empty;
    public RebalancingStatus Status { get; set; } = RebalancingStatus.Initiated;
    public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic evidence for audit investigations.
/// </summary>
public class ForensicEvidence
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InvestigationId { get; set; }
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ContentHash { get; set; } = string.Empty;
    public string? StorageLocation { get; set; }
    public bool IsCertifiedForCourt { get; set; }
    public string? CertifiedBy { get; set; }
    public DateTime? CertifiedAtUtc { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Public audit report.
/// </summary>
public class PublicAuditReport
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AuthorityId { get; set; }
    public Guid? EngagementId { get; set; }
    public string Title { get; set; } = string.Empty;
    public string Summary { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Coverage rule for insurance fund.
/// </summary>
public class CoverageRule
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FundId { get; set; }
    public string CoveredEntityId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public decimal CoverageLimit { get; set; }
    public decimal Deductible { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Waterfall tier record for insurance fund.
/// Named WaterfallTierRecord to avoid conflict with the WaterfallTier enum.
/// </summary>
public class WaterfallTierRecord
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FundId { get; set; }
    public string Name { get; set; } = string.Empty;
    public int TierOrder { get; set; }
    public decimal AllocationPercentage { get; set; }
    public decimal MaxAbsorption { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance payout record.
/// </summary>
public class InsurancePayout
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ClaimId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public PayoutStatus Status { get; set; } = PayoutStatus.PENDING;
    public DateTime? ProcessedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Default event for insurance fund.
/// </summary>
public class DefaultEvent
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FundId { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public decimal TotalLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime OccurredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Service subscription for member bank.
/// </summary>
public class ServiceSubscription
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid MemberBankId { get; set; }
    public Guid ServiceId { get; set; }
    public SubscriptionStatus Status { get; set; } = SubscriptionStatus.ACTIVE;
    public DateTime SubscribedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CancelledAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}
