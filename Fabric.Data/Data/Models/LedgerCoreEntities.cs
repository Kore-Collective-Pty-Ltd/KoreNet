// Migrated from KoreNet.Ledger.Core/Domain/*.cs into the shared Fabric store.
// The original namespace (KoreNet.Ledger.Core.Domain) is intentionally preserved
// so every consumer of KoreNet.Ledger.Core keeps compiling unchanged — the
// module resolves these types transitively via Common.Fabric -> Fabric.Data.
// Merge sources:
//   Domain/LedgerEntry.cs          -> LedgerEntry, PromotionHistoryEntry, EntryApproval,
//                                     AuditRecord, CapitalImpact, StressTestResult
//   Domain/LiquidityFacility.cs    -> LiquidityFacility, FacilityPricing, FacilityAgeing,
//                                     AgeingBucket, RecognizedLiquidityDeposit,
//                                     DrawdownStatus, FacilityDrawdown, CounterpartyExposure
//   Domain/InstitutionalIdentity.cs-> InstitutionalIdentity, AuthorizedSignatory,
//                                     SigningMandate, RoleAssignment, SigningSession,
//                                     SigningSessionStatus, SignatureRecord
//   Domain/AuditHashChain.cs       -> AuditHashChain, AuditBlock, AuditEntry,
//                                     ChainCheckpoint, LegalReplayRequest, LegalReplayStatus,
//                                     LegalReplayResult, SovereignRepositoryEntry,
//                                     HashChainUtility
//   Domain/SentinelAlert.cs        -> SentinelAlert, AlertSeverity, AlertStatus,
//                                     AlertEvidence, SoarAction, SoarActionStatus,
//                                     SentinelDetectionRule
#nullable enable

using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Base ledger entry for the Three-Layer Ledger Model.
/// Represents a single financial event that flows through Operational -> Recognition -> Settlement layers.
/// </summary>
public class LedgerEntry
{
    /// <summary>Unique identifier for this entry</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>KoreID following the display specification (34-character pattern)</summary>
    public string KoreId { get; set; } = string.Empty;

    /// <summary>Parent entry ID if this is a derived entry</summary>
    public Guid? ParentEntryId { get; set; }

    /// <summary>Correlation ID for tracking related entries</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>UETR for SWIFT tracking</summary>
    public string? Uetr { get; set; }

    /// <summary>Current ledger layer</summary>
    public LedgerLayer Layer { get; set; } = LedgerLayer.OPERATIONAL;

    /// <summary>Legal status of this entry</summary>
    public LegalStatus LegalStatus { get; set; } = LegalStatus.DRAFT;

    /// <summary>Promotion state in the financial state machine</summary>
    public PromotionState PromotionState { get; set; } = PromotionState.EVENT;

    /// <summary>Recognition state</summary>
    public RecognitionState RecognitionState { get; set; } = RecognitionState.UNRECOGNIZED;

    /// <summary>Entry type (DEBIT, CREDIT, MEMO)</summary>
    public string EntryType { get; set; } = string.Empty;

    /// <summary>Amount in base currency</summary>
    public decimal Amount { get; set; }

    /// <summary>Original amount before conversion</summary>
    public decimal? OriginalAmount { get; set; }

    /// <summary>Exchange rate used for conversion</summary>
    public decimal? ExchangeRate { get; set; }

    /// <summary>Currency code (ISO 4217)</summary>
    public string Currency { get; set; } = "USD";

    /// <summary>Source account/vault ID</summary>
    public string SourceAccountId { get; set; } = string.Empty;

    /// <summary>Target account/vault ID</summary>
    public string TargetAccountId { get; set; } = string.Empty;

    /// <summary>Value date for the entry</summary>
    public DateTime ValueDate { get; set; }

    /// <summary>Booking date for the entry</summary>
    public DateTime BookingDate { get; set; }

    /// <summary>Narrative/description</summary>
    public string Narrative { get; set; } = string.Empty;

    /// <summary>External reference (bank reference, SWIFT reference, etc.)</summary>
    public string? ExternalReference { get; set; }

    /// <summary>Internal reference</summary>
    public string InternalReference { get; set; } = string.Empty;

    /// <summary>Timestamp when entry was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Timestamp when entry was last modified</summary>
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Timestamp when entry was recognized</summary>
    public DateTime? RecognizedAtUtc { get; set; }

    /// <summary>Timestamp when entry was promoted</summary>
    public DateTime? PromotedAtUtc { get; set; }

    /// <summary>Timestamp when entry was settled</summary>
    public DateTime? SettledAtUtc { get; set; }

    /// <summary>Timestamp when entry became immutable</summary>
    public DateTime? ImmutableAtUtc { get; set; }

    /// <summary>User/system that created the entry</summary>
    public string CreatedBy { get; set; } = string.Empty;

    /// <summary>User/system that last modified the entry</summary>
    public string ModifiedBy { get; set; } = string.Empty;

    /// <summary>Hash of this entry for audit chain</summary>
    public string EntryHash { get; set; } = string.Empty;

    /// <summary>Hash of the previous entry in the chain</summary>
    public string? PreviousEntryHash { get; set; }

    /// <summary>Merkle root for this entry's subtree</summary>
    public string? MerkleRoot { get; set; }

    /// <summary>LICK signature for authentication</summary>
    public string? LickSignature { get; set; }

    /// <summary>Sequence number within the ledger</summary>
    public long SequenceNumber { get; set; }

    /// <summary>Version for optimistic concurrency</summary>
    public int Version { get; set; } = 1;

    /// <summary>Additional metadata as JSON</summary>
    public string? Metadata { get; set; }

    /// <summary>Source vault ID for vault-to-vault transfers</summary>
    public string? SourceVaultId { get; set; }

    /// <summary>Destination vault ID for vault-to-vault transfers</summary>
    public string? DestinationVaultId { get; set; }

    /// <summary>Soft delete flag</summary>
    public bool IsDeleted { get; set; }

    /// <summary>Timestamp when entry was soft deleted</summary>
    public DateTime? DeletedAtUtc { get; set; }

    /// <summary>User who soft deleted the entry</summary>
    public string? DeletedBy { get; set; }

    /// <summary>Reason for soft deletion</summary>
    public string? DeletionReason { get; set; }

    /// <summary>Capital impact assessment</summary>
    [JsonIgnore]
    public CapitalImpact? CapitalImpact { get; set; }

    /// <summary>List of approvals for this entry</summary>
    public List<EntryApproval> Approvals { get; set; } = new();

    /// <summary>Audit trail for this entry</summary>
    public List<AuditRecord> AuditTrail { get; set; } = new();

    /// <summary>Promotion history for this entry</summary>
    public List<PromotionHistoryEntry> PromotionHistory { get; set; } = new();
}

/// <summary>
/// Records a state transition in the promotion state machine.
/// </summary>
public class PromotionHistoryEntry
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntryId { get; set; }
    public PromotionState PreviousState { get; set; }
    public PromotionState NewState { get; set; }
    public PromotionState FromState { get => PreviousState; set => PreviousState = value; }
    public PromotionState ToState { get => NewState; set => NewState = value; }
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
    public string ActorId { get; set; } = string.Empty;
    public string ActorName { get; set; } = string.Empty;
    public string PerformedBy { get; set; } = string.Empty;
    public string? Reason { get; set; }
    public string? Comments { get; set; }
    public string TransitionHash { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
}

/// <summary>
/// Approval record for a ledger entry.
/// </summary>
public class EntryApproval
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntryId { get; set; }
    public string ApproverId { get; set; } = string.Empty;
    public string ApproverName { get; set; } = string.Empty;
    public InstitutionalRole ApproverRole { get; set; }
    public DateTime ApprovedAtUtc { get; set; } = DateTime.UtcNow;
    public string? Comments { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public bool IsApproved { get; set; }
    public string? RejectionReason { get; set; }
}

/// <summary>
/// Audit record for tracking all changes to a ledger entry.
/// </summary>
public class AuditRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntryId { get; set; }
    public AuditEventType EventType { get; set; }
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
    public string ActorId { get; set; } = string.Empty;
    public string ActorName { get; set; } = string.Empty;
    public InstitutionalRole ActorRole { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? OldValue { get; set; }
    public string? NewValue { get; set; }
    public string RecordHash { get; set; } = string.Empty;
    public string? PreviousRecordHash { get; set; }
    public string? IpAddress { get; set; }
    public string? UserAgent { get; set; }
}

/// <summary>
/// Capital impact assessment for a ledger entry.
/// </summary>
public class CapitalImpact
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntryId { get; set; }

    /// <summary>Risk-Weighted Asset amount</summary>
    public decimal RwaAmount { get; set; }

    /// <summary>Risk weight percentage (0-150%+)</summary>
    public decimal RiskWeight { get; set; }

    /// <summary>Capital impact classification</summary>
    public CapitalImpactClass ImpactClass { get; set; }

    /// <summary>Liquidity usage amount</summary>
    public decimal LiquidityUsage { get; set; }

    /// <summary>Liquidity coverage ratio impact</summary>
    public decimal LcrImpact { get; set; }

    /// <summary>Net stable funding ratio impact</summary>
    public decimal NsfrImpact { get; set; }

    /// <summary>Exposure amount</summary>
    public decimal ExposureAmount { get; set; }

    /// <summary>Exposure at default</summary>
    public decimal ExposureAtDefault { get; set; }

    /// <summary>Probability of default</summary>
    public decimal ProbabilityOfDefault { get; set; }

    /// <summary>Loss given default</summary>
    public decimal LossGivenDefault { get; set; }

    /// <summary>Expected loss</summary>
    public decimal ExpectedLoss { get; set; }

    /// <summary>Unexpected loss</summary>
    public decimal UnexpectedLoss { get; set; }

    /// <summary>Stress test results</summary>
    public List<StressTestResult> StressTestResults { get; set; } = new();

    /// <summary>Timestamp of assessment</summary>
    public DateTime AssessedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Assessor ID</summary>
    public string AssessedBy { get; set; } = string.Empty;
}

/// <summary>
/// Stress test result for capital impact assessment.
/// </summary>
public class StressTestResult
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public StressScenarioType ScenarioType { get; set; }
    public string ScenarioName { get; set; } = string.Empty;
    public decimal StressedRwa { get; set; }
    public decimal StressedExposure { get; set; }
    public decimal StressedLoss { get; set; }
    public decimal CapitalShortfall { get; set; }
    public decimal LiquidityShortfall { get; set; }
    public bool PassesThreshold { get; set; }
    public string? Notes { get; set; }
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Liquidity facility representing Infinity/Omega as balance-sheet principals.
/// Manages exposure limits, pricing, and ageing for recognized liquidity deposits.
/// </summary>
public class LiquidityFacility
{
    /// <summary>Unique identifier for this facility</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Facility code (e.g., INFINITY-001, OMEGA-SOVEREIGN-001)</summary>
    public string FacilityCode { get; set; } = string.Empty;

    /// <summary>Facility name</summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>Facility type</summary>
    public LiquidityFacilityType FacilityType { get; set; }

    /// <summary>Principal institution ID</summary>
    public string PrincipalInstitutionId { get; set; } = string.Empty;

    /// <summary>Principal institution name</summary>
    public string PrincipalInstitutionName { get; set; } = string.Empty;

    /// <summary>Currency of the facility</summary>
    public string Currency { get; set; } = "USD";

    /// <summary>Total facility limit</summary>
    public decimal TotalLimit { get; set; }

    /// <summary>Current utilized amount</summary>
    public decimal UtilizedAmount { get; set; }

    /// <summary>Available amount (TotalLimit - UtilizedAmount)</summary>
    public decimal AvailableAmount => TotalLimit - UtilizedAmount;

    /// <summary>Utilization percentage</summary>
    public decimal UtilizationPercentage => TotalLimit > 0 ? (UtilizedAmount / TotalLimit) * 100 : 0;

    /// <summary>Exposure limit for single counterparty</summary>
    public decimal SingleCounterpartyLimit { get; set; }

    /// <summary>Exposure limit for connected counterparties</summary>
    public decimal ConnectedCounterpartyLimit { get; set; }

    /// <summary>Daily drawdown limit</summary>
    public decimal DailyDrawdownLimit { get; set; }

    /// <summary>Current daily drawdown</summary>
    public decimal CurrentDailyDrawdown { get; set; }

    /// <summary>Pricing model</summary>
    public FacilityPricing Pricing { get; set; } = new();

    /// <summary>Ageing configuration</summary>
    public FacilityAgeing Ageing { get; set; } = new();

    /// <summary>Whether the facility is active</summary>
    public bool IsActive { get; set; } = true;

    /// <summary>Whether the facility is frozen</summary>
    public bool IsFrozen { get; set; }

    /// <summary>Reason for freeze if frozen</summary>
    public string? FreezeReason { get; set; }

    /// <summary>Timestamp when facility was frozen</summary>
    public DateTime? FrozenAtUtc { get; set; }

    /// <summary>User who froze the facility</summary>
    public string? FrozenBy { get; set; }

    /// <summary>Effective date of the facility</summary>
    public DateTime EffectiveDate { get; set; }

    /// <summary>Expiry date of the facility</summary>
    public DateTime? ExpiryDate { get; set; }

    /// <summary>Timestamp when facility was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Timestamp when facility was last modified</summary>
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>User/system that created the facility</summary>
    public string CreatedBy { get; set; } = string.Empty;

    /// <summary>User/system that last modified the facility</summary>
    public string ModifiedBy { get; set; } = string.Empty;

    /// <summary>List of recognized liquidity deposits</summary>
    public List<RecognizedLiquidityDeposit> Deposits { get; set; } = new();

    /// <summary>List of drawdowns from this facility</summary>
    public List<FacilityDrawdown> Drawdowns { get; set; } = new();

    /// <summary>Exposure tracking</summary>
    public List<CounterpartyExposure> Exposures { get; set; } = new();
}

/// <summary>
/// Pricing model for a liquidity facility.
/// </summary>
public class FacilityPricing
{
    /// <summary>Base rate (e.g., SOFR, EURIBOR)</summary>
    public string BaseRate { get; set; } = "SOFR";

    /// <summary>Current base rate value</summary>
    public decimal BaseRateValue { get; set; }

    /// <summary>Spread over base rate (basis points)</summary>
    public decimal SpreadBps { get; set; }

    /// <summary>Commitment fee (basis points on undrawn)</summary>
    public decimal CommitmentFeeBps { get; set; }

    /// <summary>Utilization fee (basis points when utilization > threshold)</summary>
    public decimal UtilizationFeeBps { get; set; }

    /// <summary>Utilization threshold for fee</summary>
    public decimal UtilizationFeeThreshold { get; set; } = 50;

    /// <summary>Arrangement fee (one-time)</summary>
    public decimal ArrangementFee { get; set; }

    /// <summary>Annual facility fee</summary>
    public decimal AnnualFacilityFee { get; set; }

    /// <summary>Day count convention (ACT/360, ACT/365, 30/360)</summary>
    public string DayCountConvention { get; set; } = "ACT/360";

    /// <summary>Interest calculation frequency</summary>
    public string InterestFrequency { get; set; } = "MONTHLY";

    /// <summary>Effective all-in rate</summary>
    public decimal EffectiveRate => BaseRateValue + (SpreadBps / 10000);
}

/// <summary>
/// Ageing configuration for a liquidity facility.
/// </summary>
public class FacilityAgeing
{
    /// <summary>Maximum tenor in days</summary>
    public int MaxTenorDays { get; set; } = 365;

    /// <summary>Grace period in days</summary>
    public int GracePeriodDays { get; set; } = 5;

    /// <summary>Penalty rate for overdue (basis points)</summary>
    public decimal OverduePenaltyBps { get; set; } = 200;

    /// <summary>Ageing buckets for reporting</summary>
    public List<AgeingBucket> Buckets { get; set; } = new()
    {
        new AgeingBucket { Name = "Current", MinDays = 0, MaxDays = 30 },
        new AgeingBucket { Name = "30-60 Days", MinDays = 31, MaxDays = 60 },
        new AgeingBucket { Name = "60-90 Days", MinDays = 61, MaxDays = 90 },
        new AgeingBucket { Name = "90-180 Days", MinDays = 91, MaxDays = 180 },
        new AgeingBucket { Name = "180+ Days", MinDays = 181, MaxDays = int.MaxValue }
    };
}

/// <summary>
/// Ageing bucket for facility reporting.
/// </summary>
public class AgeingBucket
{
    public string Name { get; set; } = string.Empty;
    public string BucketName { get => Name; set => Name = value; }
    public int MinDays { get; set; }
    public int MaxDays { get; set; }
    public int FromDays { get => MinDays; set => MinDays = value; }
    public int ToDays { get => MaxDays; set => MaxDays = value; }
    public decimal Amount { get; set; }
    public int Count { get; set; }
}

/// <summary>
/// Recognized liquidity deposit in a facility.
/// </summary>
public class RecognizedLiquidityDeposit
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FacilityId { get; set; }
    public string DepositReference { get; set; } = string.Empty;
    public string DepositorId { get; set; } = string.Empty;
    public string DepositorName { get; set; } = string.Empty;
    public string SourceAccountId { get; set; } = string.Empty;
    public string SourceAccountName { get; set; } = string.Empty;
    public string? ExternalReference { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime DepositDate { get; set; }
    public DateTime? ValueDate { get; set; }
    public DateTime MaturityDate { get; set; }
    public RecognitionState RecognitionState { get; set; } = RecognitionState.PENDING;
    public DateTime? RecognizedAtUtc { get; set; }
    public string? RecognizedBy { get; set; }
    public decimal InterestRate { get; set; }
    public decimal AccruedInterest { get; set; }
    public bool IsRollover { get; set; }
    public bool IsActive { get; set; } = true;
    public Guid? PreviousDepositId { get; set; }
    public string? LickSignature { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Drawdown status for tracking lifecycle.
/// </summary>
public enum DrawdownStatus
{
    PENDING = 0,
    ACTIVE = 1,
    PARTIALLY_REPAID = 2,
    REPAID = 3,
    DEFAULTED = 4,
    WRITTEN_OFF = 5
}

/// <summary>
/// Drawdown from a liquidity facility.
/// </summary>
public class FacilityDrawdown
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FacilityId { get; set; }
    public string DrawdownReference { get; set; } = string.Empty;
    public string BorrowerId { get; set; } = string.Empty;
    public string BorrowerName { get; set; } = string.Empty;
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime DrawdownDate { get; set; }
    public DateTime RepaymentDate { get; set; }
    public DateTime? ExpectedRepaymentDate { get; set; }
    public DateTime? ActualRepaymentDate { get; set; }
    public DateTime? LastRepaymentDate { get; set; }
    public int TenorDays { get; set; }
    public decimal InterestRate { get; set; }
    public decimal AccruedInterest { get; set; }
    public decimal RepaidAmount { get; set; }
    public decimal OutstandingAmount { get; set; }
    public DrawdownStatus Status { get; set; } = DrawdownStatus.PENDING;
    public bool IsRepaid { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    public string Purpose { get; set; } = string.Empty;
    public string? DrawnBy { get; set; }
    public Guid? LinkedEntryId { get; set; }
    public string? LickSignature { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? MaturityDate { get; set; }
}

/// <summary>
/// Counterparty exposure tracking.
/// </summary>
public class CounterpartyExposure
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FacilityId { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public string CounterpartyType { get; set; } = string.Empty;
    public string Currency { get; set; } = "USD";
    public decimal CurrentExposure { get; set; }
    public decimal PotentialExposure { get; set; }
    public decimal ExposureLimit { get; set; }
    public decimal UtilizationPercentage { get; set; }
    public bool IsBreached => CurrentExposure > ExposureLimit;
    public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;
    public string? RiskRating { get; set; }
    public List<string> ConnectedCounterpartyIds { get; set; } = new();
}

/// <summary>
/// Institutional identity for the Identity & Mandates system.
/// Manages roles, dual control, and signing thresholds.
/// </summary>
public class InstitutionalIdentity
{
    /// <summary>Unique identifier for this identity</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Institution code</summary>
    public string InstitutionCode { get; set; } = string.Empty;

    /// <summary>Institution name</summary>
    public string InstitutionName { get; set; } = string.Empty;

    /// <summary>Institution type (BANK, CORPORATE, SOVEREIGN, etc.)</summary>
    public string InstitutionType { get; set; } = string.Empty;

    /// <summary>LEI (Legal Entity Identifier)</summary>
    public string? Lei { get; set; }

    /// <summary>BIC/SWIFT code</summary>
    public string? BicCode { get; set; }

    /// <summary>Jurisdiction</summary>
    public string Jurisdiction { get; set; } = string.Empty;

    /// <summary>Regulatory status</summary>
    public string RegulatoryStatus { get; set; } = string.Empty;

    /// <summary>Whether the institution is active</summary>
    public bool IsActive { get; set; } = true;

    /// <summary>Whether the institution is suspended</summary>
    public bool IsSuspended { get; set; }

    /// <summary>Suspension reason if suspended</summary>
    public string? SuspensionReason { get; set; }

    /// <summary>Suspended at timestamp</summary>
    public DateTime? SuspendedAtUtc { get; set; }

    /// <summary>Suspended by user</summary>
    public string? SuspendedBy { get; set; }

    /// <summary>Country of the institution</summary>
    public string? Country { get; set; }

    /// <summary>Timestamp when identity was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Timestamp when identity was last modified</summary>
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>User/system that created the identity</summary>
    public string CreatedBy { get; set; } = string.Empty;

    /// <summary>User/system that last modified the identity</summary>
    public string ModifiedBy { get; set; } = string.Empty;

    /// <summary>List of authorized signatories</summary>
    public List<AuthorizedSignatory> Signatories { get; set; } = new();

    /// <summary>Signing mandates for different operation types</summary>
    public List<SigningMandate> Mandates { get; set; } = new();

    /// <summary>Role assignments for users</summary>
    public List<RoleAssignment> RoleAssignments { get; set; } = new();
}

/// <summary>
/// Authorized signatory for an institution.
/// </summary>
public class AuthorizedSignatory
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InstitutionId { get; set; }
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public InstitutionalRole Role { get; set; }
    public string SigningAuthority { get; set; } = string.Empty;
    public decimal? SigningLimit { get; set; }
    public string? SigningLimitCurrency { get; set; }
    public bool IsActive { get; set; } = true;
    public bool IsSuspended { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspendedBy { get; set; }
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? PublicKeyFingerprint { get; set; }
    public string? LickPublicKey { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Signing mandate defining dual control and threshold requirements.
/// </summary>
public class SigningMandate
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InstitutionId { get; set; }
    public string MandateCode { get; set; } = string.Empty;
    public string MandateName { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public SigningThresholdType ThresholdType { get; set; }
    public int RequiredSignatures { get; set; } = 1;
    public int TotalSignatories { get; set; } = 1;
    public decimal? AmountThreshold { get; set; }
    public string? AmountThresholdCurrency { get; set; }
    public List<InstitutionalRole> RequiredRoles { get; set; } = new();
    public bool RequiresDualControl { get; set; }
    public bool RequiresSegregationOfDuties { get; set; }
    public int? TimeoutMinutes { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Role assignment for a user within an institution.
/// </summary>
public class RoleAssignment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InstitutionId { get; set; }
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public InstitutionalRole Role { get; set; }
    public List<string> Permissions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? AssignedBy { get; set; }
    public DateTime? AssignedAtUtc { get; set; }
    public string? RevokedBy { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Signing session for collecting signatures under a mandate.
/// </summary>
public class SigningSession
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MandateId { get; set; }
    public Guid EntryId { get; set; }
    public Guid InstitutionId { get; set; }
    public string SessionReference { get; set; } = string.Empty;
    public SigningSessionStatus Status { get; set; } = SigningSessionStatus.PENDING;
    public int RequiredSignatures { get; set; }
    public int CollectedSignatures { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    public string InitiatedBy { get; set; } = string.Empty;
    public List<SignatureRecord> Signatures { get; set; } = new();
    public string? RejectionReason { get; set; }
}

/// <summary>
/// Status of a signing session.
/// </summary>
public enum SigningSessionStatus
{
    PENDING = 0,
    IN_PROGRESS = 1,
    COMPLETED = 2,
    REJECTED = 3,
    EXPIRED = 4,
    CANCELLED = 5
}

/// <summary>
/// Individual signature record within a signing session.
/// </summary>
public class SignatureRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid SessionId { get; set; }
    public Guid SignatoryId { get; set; }
    public string SignatoryUserId { get; set; } = string.Empty;
    public string SignatoryName { get; set; } = string.Empty;
    public InstitutionalRole SignatoryRole { get; set; }
    public DateTime SignedAtUtc { get; set; } = DateTime.UtcNow;
    public string LickSignature { get; set; } = string.Empty;
    public string SignatureHash { get; set; } = string.Empty;
    public string? Comments { get; set; }
    public string? IpAddress { get; set; }
    public string? DeviceFingerprint { get; set; }
    public bool IsValid { get; set; } = true;
    public string? ValidationError { get; set; }
}

/// <summary>
/// Audit hash chain for append-only audit logs with Merkle tree support.
/// Provides legal replay engine capabilities for court evidence.
/// </summary>
public class AuditHashChain
{
    /// <summary>Unique identifier for this chain</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Chain identifier (e.g., OPERATIONAL-2024, SETTLEMENT-2024)</summary>
    public string ChainId { get; set; } = string.Empty;

    /// <summary>Chain name</summary>
    public string ChainName { get; set; } = string.Empty;

    /// <summary>Ledger layer this chain belongs to</summary>
    public LedgerLayer Layer { get; set; }

    /// <summary>Genesis block hash</summary>
    public string GenesisHash { get; set; } = string.Empty;

    /// <summary>Current head hash</summary>
    public string HeadHash { get; set; } = string.Empty;

    /// <summary>Current Merkle root</summary>
    public string MerkleRoot { get; set; } = string.Empty;

    /// <summary>Total number of blocks in the chain</summary>
    public long BlockCount { get; set; }

    /// <summary>Last block number</summary>
    public long LastBlockNumber { get; set; }

    /// <summary>Whether the chain is active</summary>
    public bool IsActive { get; set; } = true;

    /// <summary>Whether the chain is sealed (no more blocks can be added)</summary>
    public bool IsSealed { get; set; }

    /// <summary>Sealed at timestamp</summary>
    public DateTime? SealedAtUtc { get; set; }

    /// <summary>Sealed by</summary>
    public string? SealedBy { get; set; }

    /// <summary>Seal signature</summary>
    public string? SealSignature { get; set; }

    /// <summary>Seal reason</summary>
    public string? SealReason { get; set; }

    /// <summary>Chain creation timestamp</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Last block timestamp</summary>
    public DateTime LastBlockAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Chain creator</summary>
    public string CreatedBy { get; set; } = string.Empty;

    /// <summary>Hash algorithm used</summary>
    public string HashAlgorithm { get; set; } = "SHA256";

    /// <summary>Blocks in this chain</summary>
    public List<AuditBlock> Blocks { get; set; } = new();

    /// <summary>Verification checkpoints</summary>
    public List<ChainCheckpoint> Checkpoints { get; set; } = new();
}

/// <summary>
/// Individual block in the audit hash chain.
/// </summary>
public class AuditBlock
{
    /// <summary>Unique identifier for this block</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Chain ID this block belongs to</summary>
    public Guid ChainId { get; set; }

    /// <summary>Block number (sequential)</summary>
    public long BlockNumber { get; set; }

    /// <summary>Block hash</summary>
    public string BlockHash { get; set; } = string.Empty;

    /// <summary>Previous block hash</summary>
    public string PreviousBlockHash { get; set; } = string.Empty;

    /// <summary>Merkle root of entries in this block</summary>
    public string MerkleRoot { get; set; } = string.Empty;

    /// <summary>Block timestamp</summary>
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Block creation timestamp</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Number of entries in this block</summary>
    public int EntryCount { get; set; }

    /// <summary>Block size in bytes</summary>
    public long BlockSizeBytes { get; set; }

    /// <summary>Block creator</summary>
    public string CreatedBy { get; set; } = string.Empty;

    /// <summary>LICK signature for the block</summary>
    public string? LickSignature { get; set; }

    /// <summary>Nonce used for block creation</summary>
    public long Nonce { get; set; }

    /// <summary>Entries in this block</summary>
    public List<AuditEntry> Entries { get; set; } = new();

    /// <summary>Whether this block has been verified</summary>
    public bool IsVerified { get; set; }

    /// <summary>Last verification timestamp</summary>
    public DateTime? LastVerifiedAtUtc { get; set; }

    /// <summary>Verification result</summary>
    public string? VerificationResult { get; set; }
}

/// <summary>
/// Individual audit entry within a block.
/// </summary>
public class AuditEntry
{
    /// <summary>Unique identifier for this entry</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Block ID this entry belongs to</summary>
    public Guid BlockId { get; set; }

    /// <summary>Entry sequence within the block</summary>
    public int Sequence { get; set; }

    /// <summary>Entry hash</summary>
    public string EntryHash { get; set; } = string.Empty;

    /// <summary>Previous entry hash</summary>
    public string? PreviousEntryHash { get; set; }

    /// <summary>Event type</summary>
    public AuditEventType EventType { get; set; }

    /// <summary>Related entity type</summary>
    public string EntityType { get; set; } = string.Empty;

    /// <summary>Related entity ID</summary>
    public Guid? EntityId { get; set; }

    /// <summary>Related KoreID</summary>
    public string? KoreId { get; set; }

    /// <summary>Actor ID</summary>
    public string ActorId { get; set; } = string.Empty;

    /// <summary>Actor name</summary>
    public string ActorName { get; set; } = string.Empty;

    /// <summary>Actor role</summary>
    public InstitutionalRole ActorRole { get; set; }

    /// <summary>Action performed</summary>
    public string Action { get; set; } = string.Empty;

    /// <summary>Action description</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Old value (for modifications)</summary>
    public string? OldValue { get; set; }

    /// <summary>New value (for modifications)</summary>
    public string? NewValue { get; set; }

    /// <summary>Entry timestamp</summary>
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;

    /// <summary>IP address</summary>
    public string? IpAddress { get; set; }

    /// <summary>User agent</summary>
    public string? UserAgent { get; set; }

    /// <summary>Session ID</summary>
    public string? SessionId { get; set; }

    /// <summary>Correlation ID</summary>
    public string? CorrelationId { get; set; }

    /// <summary>Additional metadata</summary>
    public string? Metadata { get; set; }

    /// <summary>LICK signature</summary>
    public string? LickSignature { get; set; }
}

/// <summary>
/// Verification checkpoint for the audit chain.
/// </summary>
public class ChainCheckpoint
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ChainId { get; set; }
    public long BlockNumber { get; set; }
    public string BlockHash { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CheckpointAtUtc { get; set; } = DateTime.UtcNow;
    public string CheckpointedBy { get; set; } = string.Empty;
    public string? ExternalAnchor { get; set; }
    public string? ExternalAnchorType { get; set; }
    public string? ExternalAnchorTxHash { get; set; }
    public bool IsVerified { get; set; }
    public DateTime? VerifiedAtUtc { get; set; }
    public string? VerifiedBy { get; set; }
}

/// <summary>
/// Legal replay request for court evidence.
/// </summary>
public class LegalReplayRequest
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string RequestReference { get; set; } = string.Empty;
    public Guid ChainId { get; set; }
    public long? FromBlockNumber { get; set; }
    public long? ToBlockNumber { get; set; }
    public DateTime? FromTimestamp { get; set; }
    public DateTime? ToTimestamp { get; set; }
    public Guid? EntityId { get; set; }
    public string? KoreId { get; set; }
    public string? ActorId { get; set; }
    public List<AuditEventType>? EventTypes { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
    public string RequestedByRole { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public string? LegalReference { get; set; }
    public string? CourtReference { get; set; }
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public LegalReplayStatus Status { get; set; } = LegalReplayStatus.PENDING;
    public DateTime? CompletedAtUtc { get; set; }
    public string? OutputPath { get; set; }
    public string? OutputHash { get; set; }
}

/// <summary>
/// Legal replay status.
/// </summary>
public enum LegalReplayStatus
{
    PENDING = 0,
    APPROVED = 1,
    IN_PROGRESS = 2,
    COMPLETED = 3,
    REJECTED = 4,
    FAILED = 5
}

/// <summary>
/// Legal replay result.
/// </summary>
public class LegalReplayResult
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RequestId { get; set; }
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
    public long TotalEntries { get; set; }
    public long TotalBlocks { get; set; }
    public DateTime FromTimestamp { get; set; }
    public DateTime ToTimestamp { get; set; }
    public string OutputFormat { get; set; } = "JSON";
    public byte[]? OutputData { get; set; }
    public string OutputHash { get; set; } = string.Empty;
    public string? OutputPath { get; set; }
    public bool ChainIntegrityVerified { get; set; }
    public List<string>? IntegrityIssues { get; set; }
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
    public string GeneratedBy { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
    public string? NotarizationReference { get; set; }
}

/// <summary>
/// Public sovereign repository entry.
/// </summary>
public class SovereignRepositoryEntry
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string RepositoryId { get; set; } = string.Empty;
    public string EntryReference { get; set; } = string.Empty;
    public string EntryType { get; set; } = string.Empty;
    public Guid? SourceChainId { get; set; }
    public long? SourceBlockNumber { get; set; }
    public string SourceBlockHash { get; set; } = string.Empty;
    public string ContentHash { get; set; } = string.Empty;
    public string? ContentSummary { get; set; }
    public DateTime PublishedAtUtc { get; set; } = DateTime.UtcNow;
    public string PublishedBy { get; set; } = string.Empty;
    public bool IsPublic { get; set; } = true;
    public string? AccessRestrictions { get; set; }
    public string? ExternalUrl { get; set; }
    public string? IpfsHash { get; set; }
    public string? BlockchainAnchor { get; set; }
    public string? LickSignature { get; set; }
    public List<string> Tags { get; set; } = new();
}

/// <summary>
/// Utility class for hash chain operations.
/// </summary>
public static class HashChainUtility
{
    /// <summary>
    /// Computes SHA256 hash of the input string.
    /// </summary>
    public static string ComputeSha256Hash(string input)
    {
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    /// <summary>
    /// Computes the hash of an audit entry.
    /// </summary>
    public static string ComputeEntryHash(AuditEntry entry)
    {
        var data = new
        {
            entry.Id,
            entry.BlockId,
            entry.Sequence,
            entry.PreviousEntryHash,
            entry.EventType,
            entry.EntityType,
            entry.EntityId,
            entry.KoreId,
            entry.ActorId,
            entry.Action,
            entry.Description,
            entry.OldValue,
            entry.NewValue,
            entry.TimestampUtc
        };

        var json = JsonSerializer.Serialize(data);
        return ComputeSha256Hash(json);
    }

    /// <summary>
    /// Computes the hash of an audit block.
    /// </summary>
    public static string ComputeBlockHash(AuditBlock block)
    {
        var data = new
        {
            block.BlockNumber,
            block.PreviousBlockHash,
            block.MerkleRoot,
            block.TimestampUtc,
            block.EntryCount,
            block.Nonce
        };

        var json = JsonSerializer.Serialize(data);
        return ComputeSha256Hash(json);
    }

    /// <summary>
    /// Computes the Merkle root of a list of hashes.
    /// </summary>
    public static string ComputeMerkleRoot(List<string> hashes)
    {
        if (hashes.Count == 0)
            return ComputeSha256Hash(string.Empty);

        if (hashes.Count == 1)
            return hashes[0];

        var currentLevel = new List<string>(hashes);

        while (currentLevel.Count > 1)
        {
            var nextLevel = new List<string>();

            for (int i = 0; i < currentLevel.Count; i += 2)
            {
                if (i + 1 < currentLevel.Count)
                {
                    var combined = currentLevel[i] + currentLevel[i + 1];
                    nextLevel.Add(ComputeSha256Hash(combined));
                }
                else
                {
                    var combined = currentLevel[i] + currentLevel[i];
                    nextLevel.Add(ComputeSha256Hash(combined));
                }
            }

            currentLevel = nextLevel;
        }

        return currentLevel[0];
    }

    /// <summary>
    /// Verifies the integrity of a block.
    /// </summary>
    public static bool VerifyBlockIntegrity(AuditBlock block)
    {
        var entryHashes = block.Entries.Select(e => e.EntryHash).ToList();
        var computedMerkleRoot = ComputeMerkleRoot(entryHashes);

        if (computedMerkleRoot != block.MerkleRoot)
            return false;

        var computedBlockHash = ComputeBlockHash(block);
        return computedBlockHash == block.BlockHash;
    }

    /// <summary>
    /// Verifies the integrity of a chain.
    /// </summary>
    public static (bool IsValid, List<string> Issues) VerifyChainIntegrity(AuditHashChain chain)
    {
        var issues = new List<string>();

        if (chain.Blocks.Count == 0)
        {
            return (true, issues);
        }

        var sortedBlocks = chain.Blocks.OrderBy(b => b.BlockNumber).ToList();

        if (sortedBlocks[0].PreviousBlockHash != chain.GenesisHash)
        {
            issues.Add($"First block does not reference genesis hash");
        }

        for (int i = 0; i < sortedBlocks.Count; i++)
        {
            var block = sortedBlocks[i];

            if (!VerifyBlockIntegrity(block))
            {
                issues.Add($"Block {block.BlockNumber} failed integrity check");
            }

            if (i > 0)
            {
                var previousBlock = sortedBlocks[i - 1];
                if (block.PreviousBlockHash != previousBlock.BlockHash)
                {
                    issues.Add($"Block {block.BlockNumber} does not correctly reference previous block");
                }
            }

            var sortedEntries = block.Entries.OrderBy(e => e.Sequence).ToList();
            for (int j = 1; j < sortedEntries.Count; j++)
            {
                if (sortedEntries[j].PreviousEntryHash != sortedEntries[j - 1].EntryHash)
                {
                    issues.Add($"Entry {sortedEntries[j].Sequence} in block {block.BlockNumber} has broken chain");
                }
            }
        }

        return (issues.Count == 0, issues);
    }
}

/// <summary>
/// Sentinel SIEM alert for security monitoring.
/// Detects: illegal promotion, recognition bypass, stuck backlog, privileged override, capital shock, hash break.
/// </summary>
public class SentinelAlert
{
    /// <summary>Unique identifier for this alert</summary>
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>Alert reference number</summary>
    public string AlertReference { get; set; } = string.Empty;

    /// <summary>Alert type</summary>
    public SentinelAlertType AlertType { get; set; }

    /// <summary>Severity level</summary>
    public AlertSeverity Severity { get; set; }

    /// <summary>Alert title</summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>Alert description</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Amount involved in the alert</summary>
    public decimal? Amount { get; set; }

    /// <summary>Affected KoreIDs</summary>
    public List<string> AffectedKoreIds { get; set; } = new();

    /// <summary>Tags for categorization</summary>
    public List<string> Tags { get; set; } = new();

    /// <summary>Related entry ID if applicable</summary>
    public Guid? RelatedEntryId { get; set; }

    /// <summary>Related KoreID if applicable</summary>
    public string? RelatedKoreId { get; set; }

    /// <summary>Related facility ID if applicable</summary>
    public Guid? RelatedFacilityId { get; set; }

    /// <summary>Related institution ID if applicable</summary>
    public Guid? RelatedInstitutionId { get; set; }

    /// <summary>Actor who triggered the alert (if known)</summary>
    public string? ActorId { get; set; }

    /// <summary>Actor name</summary>
    public string? ActorName { get; set; }

    /// <summary>IP address of the actor</summary>
    public string? ActorIpAddress { get; set; }

    /// <summary>Alert status</summary>
    public AlertStatus Status { get; set; } = AlertStatus.NEW;

    /// <summary>Whether the alert is acknowledged</summary>
    public bool IsAcknowledged { get; set; }

    /// <summary>Acknowledged by</summary>
    public string? AcknowledgedBy { get; set; }

    /// <summary>Acknowledged at</summary>
    public DateTime? AcknowledgedAtUtc { get; set; }

    /// <summary>Whether the alert is resolved</summary>
    public bool IsResolved { get; set; }

    /// <summary>Resolved by</summary>
    public string? ResolvedBy { get; set; }

    /// <summary>Resolved at</summary>
    public DateTime? ResolvedAtUtc { get; set; }

    /// <summary>Resolution notes</summary>
    public string? ResolutionNotes { get; set; }

    /// <summary>Whether the alert is a false positive</summary>
    public bool IsFalsePositive { get; set; }

    /// <summary>False positive reason</summary>
    public string? FalsePositiveReason { get; set; }

    /// <summary>User who marked as false positive</summary>
    public string? FalsePositiveMarkedBy { get; set; }

    /// <summary>Timestamp when marked as false positive</summary>
    public DateTime? FalsePositiveMarkedAtUtc { get; set; }

    /// <summary>Assigned to user</summary>
    public string? AssignedTo { get; set; }

    /// <summary>Assigned by user</summary>
    public string? AssignedBy { get; set; }

    /// <summary>Timestamp when assigned</summary>
    public DateTime? AssignedAtUtc { get; set; }

    /// <summary>Escalation tier (0-5 for 6-tier system)</summary>
    public int EscalationTier { get; set; }

    /// <summary>Escalated by user</summary>
    public string? EscalatedBy { get; set; }

    /// <summary>Timestamp when escalated</summary>
    public DateTime? EscalatedAtUtc { get; set; }

    /// <summary>Escalation reason</summary>
    public string? EscalationReason { get; set; }

    /// <summary>Resolution description</summary>
    public string? Resolution { get; set; }

    /// <summary>Closed by user</summary>
    public string? ClosedBy { get; set; }

    /// <summary>Timestamp when closed</summary>
    public DateTime? ClosedAtUtc { get; set; }

    /// <summary>Close reason</summary>
    public string? CloseReason { get; set; }

    /// <summary>Detection rule that triggered the alert</summary>
    public string DetectionRule { get; set; } = string.Empty;

    /// <summary>Detection rule version</summary>
    public string DetectionRuleVersion { get; set; } = string.Empty;

    /// <summary>Evidence collected for this alert</summary>
    public List<AlertEvidence> Evidence { get; set; } = new();

    /// <summary>SOAR actions triggered by this alert</summary>
    public List<SoarAction> SoarActions { get; set; } = new();

    /// <summary>Timestamp when alert was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Timestamp when alert was last updated</summary>
    public DateTime UpdatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>Alert hash for integrity</summary>
    public string AlertHash { get; set; } = string.Empty;

    /// <summary>Additional metadata as JSON</summary>
    public string? Metadata { get; set; }
}

/// <summary>
/// Alert severity levels.
/// NOTE: KoreNet.Ledger.Core.Domain.AlertSeverity (Ledger Core SIEM) is distinct
/// from Fabric.Data.Data.Models.AlertSeverity (BlockchainMonitor). Namespaces keep
/// them unambiguous — qualify if both namespaces are imported in one file.
/// </summary>
public enum AlertSeverity
{
    /// <summary>Informational alert</summary>
    INFO = 0,

    /// <summary>Low severity - monitor</summary>
    LOW = 1,

    /// <summary>Medium severity - investigate</summary>
    MEDIUM = 2,

    /// <summary>High severity - action required</summary>
    HIGH = 3,

    /// <summary>Critical severity - immediate action</summary>
    CRITICAL = 4
}

/// <summary>
/// Alert status.
/// </summary>
public enum AlertStatus
{
    /// <summary>New alert - not yet reviewed</summary>
    NEW = 0,

    /// <summary>Alert is open and active</summary>
    OPEN = 1,

    /// <summary>Alert is acknowledged</summary>
    ACKNOWLEDGED = 2,

    /// <summary>Alert is being investigated</summary>
    INVESTIGATING = 3,

    /// <summary>Alert is pending action</summary>
    PENDING_ACTION = 4,

    /// <summary>Alert is escalated</summary>
    ESCALATED = 5,

    /// <summary>Alert is resolved</summary>
    RESOLVED = 6,

    /// <summary>Alert is closed</summary>
    CLOSED = 7,

    /// <summary>Alert is marked as false positive</summary>
    FALSE_POSITIVE = 8,

    /// <summary>Alert is dismissed</summary>
    DISMISSED = 9
}

/// <summary>
/// Evidence collected for an alert.
/// </summary>
public class AlertEvidence
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AlertId { get; set; }
    public string EvidenceType { get; set; } = string.Empty;
    public string EvidenceDescription { get; set; } = string.Empty;
    public string? EvidenceData { get; set; }
    public string? EvidenceHash { get; set; }
    public string? FilePath { get; set; }
    public string? FileHash { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public string CollectedBy { get; set; } = string.Empty;
    public bool IsPreserved { get; set; }
    public DateTime? PreservedAtUtc { get; set; }
}

/// <summary>
/// SOAR (Security Orchestration, Automation and Response) action.
/// </summary>
public class SoarAction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AlertId { get; set; }
    public SoarActionType ActionType { get; set; }
    public string ActionName { get; set; } = string.Empty;
    public string ActionDescription { get; set; } = string.Empty;
    public SoarActionStatus Status { get; set; } = SoarActionStatus.PENDING;
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public string InitiatedBy { get; set; } = string.Empty;
    public string? CompletedBy { get; set; }
    public string? ActionResult { get; set; }
    public string? ErrorMessage { get; set; }
    public int RetryCount { get; set; }
    public int MaxRetries { get; set; } = 3;
    public string? PlaybookId { get; set; }
    public string? PlaybookVersion { get; set; }
    public string? InputParameters { get; set; }
    public string? OutputParameters { get; set; }
}

/// <summary>
/// SOAR action status.
/// </summary>
public enum SoarActionStatus
{
    /// <summary>Action is pending execution</summary>
    PENDING = 0,

    /// <summary>Action is in progress</summary>
    IN_PROGRESS = 1,

    /// <summary>Action completed successfully</summary>
    COMPLETED = 2,

    /// <summary>Action failed</summary>
    FAILED = 3,

    /// <summary>Action was cancelled</summary>
    CANCELLED = 4,

    /// <summary>Action requires approval</summary>
    AWAITING_APPROVAL = 5,

    /// <summary>Action was skipped</summary>
    SKIPPED = 6
}

/// <summary>
/// Sentinel detection rule for SIEM.
/// </summary>
public class SentinelDetectionRule
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string RuleId { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string RuleDescription { get; set; } = string.Empty;
    public string RuleVersion { get; set; } = "1.0.0";
    public SentinelAlertType AlertType { get; set; }
    public AlertSeverity DefaultSeverity { get; set; }
    public string DetectionLogic { get; set; } = string.Empty;
    public string? QueryLanguage { get; set; }
    public string? Query { get; set; }
    public int ThresholdCount { get; set; } = 1;
    public int ThresholdWindowMinutes { get; set; } = 5;
    public bool IsEnabled { get; set; } = true;
    public bool RequiresApproval { get; set; }
    public List<SoarActionType> AutomatedActions { get; set; } = new();
    public List<string> NotificationChannels { get; set; } = new();
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;

    /// <summary>User who enabled the rule</summary>
    public string? EnabledBy { get; set; }

    /// <summary>Timestamp when rule was enabled</summary>
    public DateTime? EnabledAtUtc { get; set; }

    /// <summary>User who disabled the rule</summary>
    public string? DisabledBy { get; set; }

    /// <summary>Timestamp when rule was disabled</summary>
    public DateTime? DisabledAtUtc { get; set; }

    /// <summary>Reason for disabling the rule</summary>
    public string? DisabledReason { get; set; }
}
