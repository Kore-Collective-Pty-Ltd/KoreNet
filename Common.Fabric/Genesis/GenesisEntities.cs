using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Common.Fabric.Genesis
{
    /// <summary>
    /// Entity Framework entities for KoreNet Phases 1-5
    /// Version: 7.7.7
    /// 
    /// All tables are append-only (INSERT-only) for forensic integrity.
    /// No UPDATE or DELETE operations are permitted on these entities.
    /// </summary>

    #region Phase 1: Genesis Anchoring Entities

    [Table("genesis_anchors")]
    public class GenesisAnchorEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("epoch_id")]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [Column("genesis_hash")]
        [MaxLength(128)]
        public string GenesisHash { get; set; } = string.Empty;

        [Required]
        [Column("merkle_root")]
        [MaxLength(128)]
        public string MerkleRoot { get; set; } = string.Empty;

        [Required]
        [Column("ruleset_checksum")]
        [MaxLength(128)]
        public string RulesetChecksum { get; set; } = string.Empty;

        [Required]
        [Column("state")]
        [MaxLength(32)]
        public string State { get; set; } = "PENDING";

        [Column("created_at_utc")]
        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

        [Column("anchored_at_utc")]
        public DateTime? AnchoredAtUtc { get; set; }

        [Column("created_by")]
        [MaxLength(256)]
        public string CreatedBy { get; set; } = string.Empty;

        // Shares the column written by SqlGenesisAnchorRepository; not duplicated.
        [Column("anchor_json", TypeName = "text")]
        public string CanonicalJson { get; set; } = string.Empty;

        [Column("kore_id_count")]
        public int KoreIdCount { get; set; }

        [Column("vault_count")]
        public int VaultCount { get; set; }

        [Column("total_opening_balance", TypeName = "decimal(28,8)")]
        public decimal TotalOpeningBalance { get; set; }

        [Column("opening_balance_currency")]
        [MaxLength(8)]
        public string OpeningBalanceCurrency { get; set; } = "USD";

        [Column("previous_epoch_id")]
        [MaxLength(64)]
        public string? PreviousEpochId { get; set; }

        [Column("previous_genesis_hash")]
        [MaxLength(128)]
        public string? PreviousGenesisHash { get; set; }

        [Column("lick_signature")]
        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [Column("lick_timestamp")]
        [MaxLength(32)]
        public string LickTimestamp { get; set; } = string.Empty;
    }

    [Table("genesis_audit_logs")]
    public class GenesisAuditLogEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("audit_id")]
        [MaxLength(64)]
        public string AuditId { get; set; } = string.Empty;

        [Required]
        [Column("epoch_id")]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [Column("operation_type")]
        [MaxLength(64)]
        public string OperationType { get; set; } = string.Empty;

        [Column("operator_id")]
        [MaxLength(256)]
        public string OperatorId { get; set; } = string.Empty;

        [Column("timestamp_utc")]
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;

        // Shares the column written by the raw-SQL audit path; not duplicated.
        [Column("entry_json", TypeName = "text")]
        public string Details { get; set; } = string.Empty;

        [Column("hash")]
        [MaxLength(128)]
        public string Hash { get; set; } = string.Empty;

        [Column("previous_audit_hash")]
        [MaxLength(128)]
        public string? PreviousAuditHash { get; set; }
    }

    #endregion

    #region Phase 2: Activation Entities

    [Table("activation_records")]
    public class ActivationRecordEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ActivationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string CurrentState { get; set; } = "GENESIS_LOCKED";

        [MaxLength(32)]
        public string? PreviousState { get; set; }

        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? ActivatedAtUtc { get; set; }

        public DateTime? LastTransitionAtUtc { get; set; }

        [MaxLength(256)]
        public string TransitionedBy { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string TransitionReason { get; set; } = string.Empty;

        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [MaxLength(32)]
        public string LickTimestamp { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string? Metadata { get; set; }
    }

    [Table("vault_postings")]
    public class VaultPostingEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string PostingId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Type { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal Amount { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        [Column(TypeName = "decimal(28,8)")]
        public decimal BalanceBefore { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal BalanceAfter { get; set; }

        [MaxLength(32)]
        public string Admissibility { get; set; } = string.Empty;

        public DateTime PostedAtUtc { get; set; } = DateTime.UtcNow;

        [MaxLength(256)]
        public string PostedBy { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Narrative { get; set; } = string.Empty;

        [MaxLength(64)]
        public string? CounterpartyVaultId { get; set; }

        [MaxLength(128)]
        public string? ExternalReference { get; set; }

        [Required]
        [MaxLength(128)]
        public string Hash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? PreviousPostingHash { get; set; }
    }

    [Table("vault_balance_snapshots")]
    public class VaultBalanceSnapshotEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal LedgerBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal AvailableBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal PendingDebits { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal PendingCredits { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal HeldAmount { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        public DateTime SnapshotAtUtc { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string LastPostingId { get; set; } = string.Empty;

        [MaxLength(128)]
        public string BalanceHash { get; set; } = string.Empty;
    }

    [Table("sentinel_observer_alerts")]
    public class SentinelObserverAlertEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string AlertId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Mode { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AlertType { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Description { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal? DriftAmount { get; set; }

        public long? PostingDelaySeconds { get; set; }

        public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? ResolvedAtUtc { get; set; }

        [MaxLength(256)]
        public string? ResolvedBy { get; set; }

        [MaxLength(1024)]
        public string? Resolution { get; set; }

        public bool IsActive { get; set; } = true;

        public int EscalationLevel { get; set; } = 0;

        [Column(TypeName = "nvarchar(max)")]
        public string? Evidence { get; set; }
    }

    #endregion

    #region Phase 3: Recognition Entities

    [Table("ledger_mappings")]
    public class LedgerMappingEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string MappingId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Type { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string InternalId { get; set; } = string.Empty;

        [MaxLength(256)]
        public string InternalName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ExternalId { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ExternalName { get; set; } = string.Empty;

        [MaxLength(16)]
        public string BankCode { get; set; } = string.Empty;

        [MaxLength(256)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        [MaxLength(32)]
        public string AccountType { get; set; } = string.Empty;

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? LastVerifiedAtUtc { get; set; }

        [MaxLength(32)]
        public string VerificationStatus { get; set; } = "PENDING";

        [Column(TypeName = "nvarchar(max)")]
        public string? Metadata { get; set; }
    }

    [Table("posting_instructions")]
    public class PostingInstructionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string InstructionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [MaxLength(128)]
        public string GenesisHash { get; set; } = string.Empty;

        public int SequenceNumber { get; set; }

        [MaxLength(64)]
        public string SourceAccount { get; set; } = string.Empty;

        [MaxLength(256)]
        public string SourceAccountName { get; set; } = string.Empty;

        [MaxLength(64)]
        public string TargetAccount { get; set; } = string.Empty;

        [MaxLength(256)]
        public string TargetAccountName { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal Amount { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        public DateTime ValueDate { get; set; }

        [MaxLength(1024)]
        public string Narrative { get; set; } = string.Empty;

        [MaxLength(64)]
        public string InternalReference { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? ExternalReference { get; set; }

        [MaxLength(32)]
        public string Status { get; set; } = "PENDING";

        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? ExecutedAtUtc { get; set; }

        [MaxLength(256)]
        public string? ExecutedBy { get; set; }

        [MaxLength(128)]
        public string? BankReference { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? RequiredApprovals { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? Approvals { get; set; }
    }

    #endregion

    #region Phase 4: Liquidity Entities

    [Table("liquidity_states")]
    public class LiquidityStateEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string StateId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string BankAccountId { get; set; } = string.Empty;

        public int Flags { get; set; } = 0;

        [Column(TypeName = "decimal(28,8)")]
        public decimal TotalBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal VisibleBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal PostedBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal SpendableBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal RestrictedBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal HeldBalance { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        public DateTime StateAsOfUtc { get; set; } = DateTime.UtcNow;

        public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;

        [MaxLength(256)]
        public string LastUpdatedBy { get; set; } = string.Empty;

        [MaxLength(128)]
        public string StateHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? PreviousStateHash { get; set; }
    }

    [Table("bank_vault_mirrors")]
    public class BankVaultMirrorEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string MirrorId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string BankAccountId { get; set; } = string.Empty;

        [MaxLength(16)]
        public string BankCode { get; set; } = string.Empty;

        [MaxLength(256)]
        public string BankName { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal VaultBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal BankBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal Drift { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        [MaxLength(32)]
        public string SyncStatus { get; set; } = "PENDING";

        public DateTime VaultBalanceAsOf { get; set; }

        public DateTime BankBalanceAsOf { get; set; }

        public DateTime LastSyncAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? NextScheduledSyncUtc { get; set; }

        public int ConsecutiveDriftCount { get; set; } = 0;

        [MaxLength(64)]
        public string? LastDriftAlertId { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? Metadata { get; set; }
    }

    [Table("drift_detections")]
    public class DriftDetectionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string DriftId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string MirrorId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string BankAccountId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal VaultBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal BankBalance { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal DriftAmount { get; set; }

        [Column(TypeName = "decimal(10,4)")]
        public decimal DriftPercentage { get; set; }

        [MaxLength(8)]
        public string Currency { get; set; } = "USD";

        [MaxLength(32)]
        public string Type { get; set; } = string.Empty;

        [MaxLength(16)]
        public string Severity { get; set; } = string.Empty;

        public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? ResolvedAtUtc { get; set; }

        [MaxLength(256)]
        public string? ResolvedBy { get; set; }

        [MaxLength(1024)]
        public string? ResolutionNotes { get; set; }

        public bool IsActive { get; set; } = true;

        public int EscalationLevel { get; set; } = 0;

        [MaxLength(64)]
        public string? SentinelAlertId { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? Evidence { get; set; }
    }

    [Table("sentinel_active_triggers")]
    public class SentinelActiveTriggerEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TriggerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string? BankAccountId { get; set; }

        [MaxLength(64)]
        public string TriggerType { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Description { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal? Amount { get; set; }

        [MaxLength(8)]
        public string? Currency { get; set; }

        public long? DurationSeconds { get; set; }

        public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? AcknowledgedAtUtc { get; set; }

        [MaxLength(256)]
        public string? AcknowledgedBy { get; set; }

        public DateTime? ResolvedAtUtc { get; set; }

        [MaxLength(256)]
        public string? ResolvedBy { get; set; }

        [MaxLength(1024)]
        public string? Resolution { get; set; }

        public bool IsActive { get; set; } = true;

        public int EscalationLevel { get; set; } = 0;

        [MaxLength(256)]
        public string? EscalationChain { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? Evidence { get; set; }

        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Phase 5: Forensics Entities

    [Table("forensic_ledger")]
    public class ForensicLedgerEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string? BankAccountId { get; set; }

        [MaxLength(64)]
        public string EventType { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string EventDescription { get; set; } = string.Empty;

        public DateTime ArrivalTimestampUtc { get; set; }

        public DateTime? PostingTimestampUtc { get; set; }

        public DateTime? VisibilityTimestampUtc { get; set; }

        public DateTime? SpendableTimestampUtc { get; set; }

        public long? PostingDelaySeconds { get; set; }

        [MaxLength(128)]
        public string? SourceSystem { get; set; }

        [MaxLength(128)]
        public string? TargetSystem { get; set; }

        public bool IsInternalMovement { get; set; }

        [MaxLength(512)]
        public string? MovementPath { get; set; }

        [Column(TypeName = "decimal(28,8)")]
        public decimal? Amount { get; set; }

        [MaxLength(8)]
        public string? Currency { get; set; }

        [MaxLength(64)]
        public string? UETR { get; set; }

        [MaxLength(128)]
        public string? ExternalReference { get; set; }

        [Required]
        [MaxLength(128)]
        public string EntryHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? PreviousEntryHash { get; set; }

        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [MaxLength(32)]
        public string LickTimestamp { get; set; } = string.Empty;

        public DateTime RecordedAtUtc { get; set; } = DateTime.UtcNow;

        [MaxLength(256)]
        public string RecordedBy { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string? Evidence { get; set; }
    }

    [Table("evidence_bundles")]
    public class EvidenceBundleEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string BundleId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [MaxLength(128)]
        public string GenesisHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string CaseReference { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Subject { get; set; } = string.Empty;

        [MaxLength(2048)]
        public string Description { get; set; } = string.Empty;

        public DateTime BundleCreatedAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime EvidenceFromUtc { get; set; }

        public DateTime EvidenceToUtc { get; set; }

        [MaxLength(256)]
        public string TimestampAuthority { get; set; } = string.Empty;

        [MaxLength(512)]
        public string TimestampSignature { get; set; } = string.Empty;

        [MaxLength(128)]
        public string BundleHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string MerkleRoot { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string? IncludedEntryHashes { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? Timeline { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string? HashProof { get; set; }

        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [MaxLength(32)]
        public string LickTimestamp { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string? Signatories { get; set; }

        public byte[]? ForensicsReportPdf { get; set; }

        public byte[]? EventTimelineJson { get; set; }

        public byte[]? HashProofTxt { get; set; }

        [MaxLength(256)]
        public string GeneratedBy { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Purpose { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? RegulatorReference { get; set; }

        [MaxLength(128)]
        public string? CourtReference { get; set; }
    }

    [Table("sentinel_forensic_triggers")]
    public class SentinelForensicTriggerEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TriggerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string VaultId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string? BankAccountId { get; set; }

        [MaxLength(64)]
        public string TriggerType { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Description { get; set; } = string.Empty;

        [MaxLength(16)]
        public string Severity { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AnomalyType { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string AnomalyDescription { get; set; } = string.Empty;

        [Column(TypeName = "decimal(28,8)")]
        public decimal? AnomalyValue { get; set; }

        [MaxLength(256)]
        public string? ExpectedValue { get; set; }

        [MaxLength(256)]
        public string? ActualValue { get; set; }

        public bool AutoCaptureEnabled { get; set; } = true;

        public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;

        public DateTime? CaptureStartedAtUtc { get; set; }

        public DateTime? CaptureCompletedAtUtc { get; set; }

        [MaxLength(64)]
        public string? EvidenceBundleId { get; set; }

        [MaxLength(32)]
        public string Status { get; set; } = "TRIGGERED";

        public DateTime? AcknowledgedAtUtc { get; set; }

        [MaxLength(256)]
        public string? AcknowledgedBy { get; set; }

        public DateTime? ResolvedAtUtc { get; set; }

        [MaxLength(256)]
        public string? ResolvedBy { get; set; }

        [MaxLength(1024)]
        public string? Resolution { get; set; }

        public int EscalationLevel { get; set; } = 0;

        [MaxLength(256)]
        public string? EscalationChain { get; set; }

        public bool RequiresHumanAck { get; set; } = true;

        [Column(TypeName = "nvarchar(max)")]
        public string? Evidence { get; set; }

        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion
}
