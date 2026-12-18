using KoreNet.Forensics.Enums;

namespace KoreNet.Forensics.Models;

/// <summary>
/// Represents an entry in the append-only forensic ledger.
/// Once created, entries cannot be modified or deleted.
/// </summary>
public class ForensicLedgerEntry
{
    public long Id { get; set; }
    public string EntryId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public string? KoreId { get; set; }
    public string? AnomalyId { get; set; }
    public ForensicEventType EventType { get; set; }
    public ForensicSeverity Severity { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? ExpectedState { get; set; }
    public string? ActualState { get; set; }
    public decimal? ExpectedValue { get; set; }
    public decimal? ActualValue { get; set; }
    public string? Currency { get; set; }
    public DateTime EventTimestampUtc { get; set; }
    public DateTime RecordedAtUtc { get; set; }
    public string RecordedBy { get; set; } = string.Empty;
    public string? PreviousEntryHash { get; set; }
    public string EntryHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public long LickTimestamp { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
    public Dictionary<string, string> Evidence { get; set; } = new();
}

/// <summary>
/// Represents an evidence bundle containing forensics-report.pdf, event-timeline.json, and hash-proof.txt.
/// </summary>
public class EvidenceBundle
{
    public long Id { get; set; }
    public string BundleId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string? CaseId { get; set; }
    public string? AnomalyId { get; set; }
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public EvidenceBundleType BundleType { get; set; }
    public EvidenceBundleStatus Status { get; set; }
    public string Subject { get; set; } = string.Empty;
    public string Summary { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; }
    public DateTime? SealedAtUtc { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
    public string? SealedBy { get; set; }
    public byte[] ForensicsReportPdf { get; set; } = Array.Empty<byte>();
    public byte[] EventTimelineJson { get; set; } = Array.Empty<byte>();
    public byte[] HashProofTxt { get; set; } = Array.Empty<byte>();
    public string BundleHash { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public long LickTimestamp { get; set; }
    public List<string> IncludedEntryIds { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Represents a hash proof for cryptographic verification.
/// </summary>
public class HashProof
{
    public string ProofId { get; set; } = string.Empty;
    public HashProofType ProofType { get; set; }
    public string TargetId { get; set; } = string.Empty;
    public string TargetType { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
    public string? PreviousHash { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public string Algorithm { get; set; } = "SHA256";
    public List<string> MerkleProofPath { get; set; } = new();
}

/// <summary>
/// Represents an event in the timeline.
/// </summary>
public class TimelineEvent
{
    public string EventId { get; set; } = string.Empty;
    public DateTime TimestampUtc { get; set; }
    public ForensicEventType EventType { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? Actor { get; set; }
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public Dictionary<string, object> Details { get; set; } = new();
}

/// <summary>
/// Request to create a forensic ledger entry.
/// </summary>
public class CreateLedgerEntryRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public string? KoreId { get; set; }
    public string? AnomalyId { get; set; }
    public ForensicEventType EventType { get; set; }
    public ForensicSeverity Severity { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? ExpectedState { get; set; }
    public string? ActualState { get; set; }
    public decimal? ExpectedValue { get; set; }
    public decimal? ActualValue { get; set; }
    public string? Currency { get; set; }
    public DateTime? EventTimestampUtc { get; set; }
    public string RecordedBy { get; set; } = string.Empty;
    public Dictionary<string, string>? Metadata { get; set; }
    public Dictionary<string, string>? Evidence { get; set; }
}

/// <summary>
/// Result of creating a forensic ledger entry.
/// </summary>
public class CreateLedgerEntryResult
{
    public bool Success { get; set; }
    public string? EntryId { get; set; }
    public string? EntryHash { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Request to generate an evidence bundle.
/// </summary>
public class GenerateEvidenceBundleRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string? CaseId { get; set; }
    public string? AnomalyId { get; set; }
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public EvidenceBundleType BundleType { get; set; }
    public string Subject { get; set; } = string.Empty;
    public DateTime? StartTimeUtc { get; set; }
    public DateTime? EndTimeUtc { get; set; }
    public string GeneratedBy { get; set; } = string.Empty;
    public Dictionary<string, string>? Metadata { get; set; }
}

/// <summary>
/// Result of generating an evidence bundle.
/// </summary>
public class GenerateEvidenceBundleResult
{
    public bool Success { get; set; }
    public string? BundleId { get; set; }
    public string? BundleHash { get; set; }
    public string? MerkleRoot { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public EvidenceBundle? Bundle { get; set; }
}

/// <summary>
/// Forensics report section for PDF generation.
/// </summary>
public class ForensicsReportSection
{
    public int Order { get; set; }
    public string Title { get; set; } = string.Empty;
    public string SectionType { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public List<ForensicLedgerEntry>? RelatedEntries { get; set; }
}

/// <summary>
/// Forensics report for PDF generation.
/// </summary>
public class ForensicsReport
{
    public string ReportId { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Summary { get; set; } = string.Empty;
    public DateTime GeneratedAtUtc { get; set; }
    public string GeneratedBy { get; set; } = string.Empty;
    public List<ForensicsReportSection> Sections { get; set; } = new();
    public List<ForensicLedgerEntry> Entries { get; set; } = new();
    public List<TimelineEvent> Timeline { get; set; } = new();
    public string MerkleRoot { get; set; } = string.Empty;
    public string ReportHash { get; set; } = string.Empty;
}

/// <summary>
/// Event timeline for JSON generation.
/// </summary>
public class EventTimeline
{
    public string TimelineId { get; set; } = string.Empty;
    public string Subject { get; set; } = string.Empty;
    public DateTime StartTimeUtc { get; set; }
    public DateTime EndTimeUtc { get; set; }
    public DateTime GeneratedAtUtc { get; set; }
    public string GeneratedBy { get; set; } = string.Empty;
    public List<TimelineEvent> Events { get; set; } = new();
    public string TimelineHash { get; set; } = string.Empty;
}

/// <summary>
/// Hash proof document for TXT generation.
/// </summary>
public class HashProofDocument
{
    public string DocumentId { get; set; } = string.Empty;
    public string Subject { get; set; } = string.Empty;
    public DateTime GeneratedAtUtc { get; set; }
    public string GeneratedBy { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public List<HashProof> Proofs { get; set; } = new();
    public string DocumentHash { get; set; } = string.Empty;
}
