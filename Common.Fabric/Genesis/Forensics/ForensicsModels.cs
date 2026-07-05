using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Forensics
{
    /// <summary>
    /// Phase 5: Forensics & Immunity Models
    /// Provides append-only forensic ledger, evidence bundles, and Sentinel forensic triggers.
    /// </summary>

    /// <summary>
    /// Forensic ledger entry - append-only, immutable.
    /// </summary>
    public class ForensicLedgerEntry
    {
        public long Id { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string? BankAccountId { get; set; }
        public ForensicEventType EventType { get; set; }
        public string EventDescription { get; set; } = string.Empty;
        
        // Timestamps - critical for proving arrival vs posting
        public DateTime ArrivalTimestampUtc { get; set; }
        public DateTime? PostingTimestampUtc { get; set; }
        public DateTime? VisibilityTimestampUtc { get; set; }
        public DateTime? SpendableTimestampUtc { get; set; }
        public TimeSpan? PostingDelay { get; set; }
        
        // Movement detection
        public string? SourceSystem { get; set; }
        public string? TargetSystem { get; set; }
        public bool IsInternalMovement { get; set; }
        public string? MovementPath { get; set; }
        
        // Financial details
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? UETR { get; set; }
        public string? ExternalReference { get; set; }
        
        // Cryptographic proof
        public string EntryHash { get; set; } = string.Empty;
        public string? PreviousEntryHash { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        
        // Metadata
        public DateTime RecordedAtUtc { get; set; } = DateTime.UtcNow;
        public string RecordedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Evidence { get; set; } = new();
    }

    /// <summary>
    /// Types of forensic events.
    /// </summary>
    public enum ForensicEventType
    {
        FUND_ARRIVAL,
        FUND_POSTING,
        FUND_VISIBILITY_CHANGE,
        FUND_SPENDABLE_CHANGE,
        INTERNAL_MOVEMENT,
        EXTERNAL_TRANSFER,
        POSTING_DELAY_DETECTED,
        NON_POSTING_DETECTED,
        SOFT_LOCK_APPLIED,
        SOFT_LOCK_REMOVED,
        AVAILABILITY_SUPPRESSED,
        AVAILABILITY_RESTORED,
        COMPLIANCE_HOLD,
        COMPLIANCE_RELEASE,
        ANOMALY_DETECTED,
        MANUAL_INTERVENTION
    }

    /// <summary>
    /// Evidence bundle for regulatory/court submission.
    /// Time-sealed, hash-sealed, regulator readable.
    /// </summary>
    public class EvidenceBundle
    {
        public string BundleId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public string CaseReference { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        
        // Time sealing
        public DateTime BundleCreatedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime EvidenceFromUtc { get; set; }
        public DateTime EvidenceToUtc { get; set; }
        public string TimestampAuthority { get; set; } = "KoreNet Forensic Authority";
        public string TimestampSignature { get; set; } = string.Empty;
        
        // Hash sealing
        public string BundleHash { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public List<string> IncludedEntryHashes { get; set; } = new();
        
        // Content
        public List<ForensicLedgerEntry> LedgerEntries { get; set; } = new();
        public List<ForensicArtifact> Artifacts { get; set; } = new();
        public EventTimeline Timeline { get; set; } = new();
        public HashProof HashProof { get; set; } = new();
        
        // Authentication
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        public List<BundleSignatory> Signatories { get; set; } = new();
        
        // Output files
        public byte[] ForensicsReportPdf { get; set; } = Array.Empty<byte>();
        public byte[] EventTimelineJson { get; set; } = Array.Empty<byte>();
        public byte[] HashProofTxt { get; set; } = Array.Empty<byte>();
        
        // Metadata
        public string GeneratedBy { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string? RegulatorReference { get; set; }
        public string? CourtReference { get; set; }
    }

    /// <summary>
    /// Forensic artifact included in evidence bundle.
    /// </summary>
    public class ForensicArtifact
    {
        public string ArtifactId { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string MimeType { get; set; } = string.Empty;
        public byte[] Content { get; set; } = Array.Empty<byte>();
        public string ContentHash { get; set; } = string.Empty;
        public DateTime CollectedAtUtc { get; set; }
        public string CollectedBy { get; set; } = string.Empty;
        public string? Description { get; set; }
    }

    /// <summary>
    /// Event timeline for forensic analysis.
    /// </summary>
    public class EventTimeline
    {
        public string TimelineId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public DateTime FromUtc { get; set; }
        public DateTime ToUtc { get; set; }
        public List<TimelineEvent> Events { get; set; } = new();
        public string TimelineHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Individual event in the timeline.
    /// </summary>
    public class TimelineEvent
    {
        public int SequenceNumber { get; set; }
        public DateTime TimestampUtc { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public string? VaultId { get; set; }
        public string? BankAccountId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Actor { get; set; }
        public string? System { get; set; }
        public string EntryHash { get; set; } = string.Empty;
        public Dictionary<string, object> Details { get; set; } = new();
    }

    /// <summary>
    /// Hash proof for cryptographic verification.
    /// </summary>
    public class HashProof
    {
        public string ProofId { get; set; } = string.Empty;
        public string Algorithm { get; set; } = "SHA-256";
        public string RootHash { get; set; } = string.Empty;
        public List<HashProofEntry> Entries { get; set; } = new();
        public string VerificationInstructions { get; set; } = string.Empty;
        public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Individual entry in hash proof.
    /// </summary>
    public class HashProofEntry
    {
        public int Index { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public string DataHash { get; set; } = string.Empty;
        public string? PreviousHash { get; set; }
        public string ChainHash { get; set; } = string.Empty;
        public List<string> MerkleProofPath { get; set; } = new();
    }

    /// <summary>
    /// Signatory of evidence bundle.
    /// </summary>
    public class BundleSignatory
    {
        public string SignatoryId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string Organization { get; set; } = string.Empty;
        public DateTime SignedAtUtc { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string? Certificate { get; set; }
    }

    /// <summary>
    /// Sentinel forensic trigger for auto-capture on anomaly.
    /// </summary>
    public class SentinelForensicTrigger
    {
        public long Id { get; set; }
        public string TriggerId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string? BankAccountId { get; set; }
        public ForensicTriggerType TriggerType { get; set; }
        public string Description { get; set; } = string.Empty;
        public ForensicTriggerSeverity Severity { get; set; }
        
        // Anomaly details
        public string AnomalyType { get; set; } = string.Empty;
        public string AnomalyDescription { get; set; } = string.Empty;
        public decimal? AnomalyValue { get; set; }
        public string? ExpectedValue { get; set; }
        public string? ActualValue { get; set; }
        
        // Auto-capture
        public bool AutoCaptureEnabled { get; set; } = true;
        public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? CaptureStartedAtUtc { get; set; }
        public DateTime? CaptureCompletedAtUtc { get; set; }
        public string? EvidenceBundleId { get; set; }
        
        // Status
        public ForensicTriggerStatus Status { get; set; } = ForensicTriggerStatus.TRIGGERED;
        public DateTime? AcknowledgedAtUtc { get; set; }
        public string? AcknowledgedBy { get; set; }
        public DateTime? ResolvedAtUtc { get; set; }
        public string? ResolvedBy { get; set; }
        public string? Resolution { get; set; }
        
        // Escalation
        public int EscalationLevel { get; set; } = 0;
        public string? EscalationChain { get; set; }
        public bool RequiresHumanAck { get; set; } = true;
        
        // Evidence
        public Dictionary<string, object> Evidence { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Types of forensic triggers.
    /// </summary>
    public enum ForensicTriggerType
    {
        POSTING_DELAY_ANOMALY,
        NON_POSTING_ANOMALY,
        VISIBILITY_ANOMALY,
        BALANCE_ANOMALY,
        MOVEMENT_ANOMALY,
        TIMING_ANOMALY,
        SEQUENCE_ANOMALY,
        AUTHORIZATION_ANOMALY,
        COMPLIANCE_ANOMALY,
        SYSTEM_ANOMALY
    }

    /// <summary>
    /// Severity of forensic trigger.
    /// </summary>
    public enum ForensicTriggerSeverity
    {
        INFO,
        LOW,
        MEDIUM,
        HIGH,
        CRITICAL
    }

    /// <summary>
    /// Status of forensic trigger.
    /// </summary>
    public enum ForensicTriggerStatus
    {
        TRIGGERED,
        CAPTURING,
        CAPTURED,
        ACKNOWLEDGED,
        INVESTIGATING,
        RESOLVED,
        ESCALATED,
        CLOSED
    }

    /// <summary>
    /// Request to create forensic ledger entry.
    /// </summary>
    public class CreateForensicEntryRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string? BankAccountId { get; set; }
        public ForensicEventType EventType { get; set; }
        public string EventDescription { get; set; } = string.Empty;
        public DateTime ArrivalTimestampUtc { get; set; }
        public DateTime? PostingTimestampUtc { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? UETR { get; set; }
        public string RecordedBy { get; set; } = string.Empty;
        public Dictionary<string, object>? Evidence { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of forensic entry creation.
    /// </summary>
    public class CreateForensicEntryResult
    {
        public bool Success { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public string EntryHash { get; set; } = string.Empty;
        public SentinelForensicTrigger? TriggeredAlert { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Request to generate evidence bundle.
    /// </summary>
    public class GenerateEvidenceBundleRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public string CaseReference { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime EvidenceFromUtc { get; set; }
        public DateTime EvidenceToUtc { get; set; }
        public List<string>? TransactionIds { get; set; }
        public List<string>? VaultIds { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string? RegulatorReference { get; set; }
        public string? CourtReference { get; set; }
        public List<BundleSignatory>? Signatories { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of evidence bundle generation.
    /// </summary>
    public class GenerateEvidenceBundleResult
    {
        public bool Success { get; set; }
        public EvidenceBundle? Bundle { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Forensic configuration.
    /// </summary>
    public class ForensicConfig
    {
        public TimeSpan PostingDelayAnomalyThreshold { get; set; } = TimeSpan.FromHours(24);
        public TimeSpan NonPostingAnomalyThreshold { get; set; } = TimeSpan.FromHours(48);
        public bool AutoCaptureOnAnomaly { get; set; } = true;
        public bool RequireHumanAckForCapture { get; set; } = true;
        public int RetentionYears { get; set; } = 7;
        public string TimestampAuthority { get; set; } = "KoreNet Forensic Authority";
        public List<string> NotificationRecipients { get; set; } = new();
    }

    /// <summary>
    /// Forensic audit log - append-only.
    /// </summary>
    public class ForensicAuditLog
    {
        public long Id { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string EntryId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
        public string Details { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string? PreviousAuditHash { get; set; }
    }
}
