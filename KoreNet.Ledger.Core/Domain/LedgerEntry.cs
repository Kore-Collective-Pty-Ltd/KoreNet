using System.Text.Json.Serialization;
using KoreNet.Ledger.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Base ledger entry for the Three-Layer Ledger Model.
/// Represents a single financial event that flows through Operational -> Recognition -> Settlement layers.
/// </summary>
public class LedgerEntry
{
    /// <summary>Unique identifier for this entry</summary>
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
