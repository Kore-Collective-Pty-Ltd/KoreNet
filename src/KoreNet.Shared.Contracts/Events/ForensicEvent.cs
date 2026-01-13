namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when forensic operations occur (evidence collection, bundle creation, etc.).
/// Published to: forensic-events topic
/// This event type is APPEND-ONLY - no updates or deletes permitted.
/// </summary>
public class ForensicEvent : BaseEvent
{
    public override string EventType => "ForensicEvent";

    /// <summary>
    /// Unique forensic event ID.
    /// </summary>
    public string ForensicEventId { get; set; } = $"FORENSIC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..44];

    /// <summary>
    /// Type of forensic operation.
    /// </summary>
    public ForensicOperationType OperationType { get; set; }

    /// <summary>
    /// Related alert ID that triggered the forensic investigation.
    /// </summary>
    public string? RelatedAlertId { get; set; }

    /// <summary>
    /// Related transaction reference.
    /// </summary>
    public string? TransactionReference { get; set; }

    /// <summary>
    /// UETR if applicable.
    /// </summary>
    public string? UETR { get; set; }

    /// <summary>
    /// Investigation ID for grouping related forensic events.
    /// </summary>
    public string? InvestigationId { get; set; }

    /// <summary>
    /// Evidence bundle ID if a bundle was created.
    /// </summary>
    public string? EvidenceBundleId { get; set; }

    /// <summary>
    /// Evidence bundle path.
    /// </summary>
    public string? EvidenceBundlePath { get; set; }

    /// <summary>
    /// Evidence bundle hash for integrity verification.
    /// </summary>
    public string? EvidenceBundleHash { get; set; }

    /// <summary>
    /// List of evidence items collected.
    /// </summary>
    public List<ForensicEvidenceItem> EvidenceItems { get; set; } = new();

    /// <summary>
    /// Investigator who initiated the forensic operation.
    /// </summary>
    public string? InvestigatorId { get; set; }

    /// <summary>
    /// Investigation status.
    /// </summary>
    public ForensicInvestigationStatus Status { get; set; }

    /// <summary>
    /// Findings summary.
    /// </summary>
    public string? FindingsSummary { get; set; }

    /// <summary>
    /// Severity assessment.
    /// </summary>
    public ForensicSeverity? Severity { get; set; }

    /// <summary>
    /// Recommended actions.
    /// </summary>
    public List<string> RecommendedActions { get; set; } = new();

    /// <summary>
    /// Chain of custody records.
    /// </summary>
    public List<ChainOfCustodyRecord> ChainOfCustody { get; set; } = new();

    /// <summary>
    /// Regulatory reporting required.
    /// </summary>
    public bool RegulatoryReportingRequired { get; set; }

    /// <summary>
    /// Regulatory bodies to notify.
    /// </summary>
    public List<string> RegulatoryBodies { get; set; } = new();

    /// <summary>
    /// Tamper-proof hash for immutability verification.
    /// </summary>
    public string? TamperProofHash { get; set; }

    /// <summary>
    /// Blockchain anchor transaction hash.
    /// </summary>
    public string? BlockchainAnchorHash { get; set; }
}

public enum ForensicOperationType
{
    EvidenceCollectionStarted,
    EvidenceCollected,
    EvidenceBundleCreated,
    InvestigationOpened,
    InvestigationUpdated,
    InvestigationClosed,
    ChainOfCustodyTransfer,
    RegulatoryReportGenerated,
    BlockchainAnchored
}

public enum ForensicInvestigationStatus
{
    Open,
    InProgress,
    PendingReview,
    Closed,
    Archived
}

public enum ForensicSeverity
{
    Informational,
    Low,
    Medium,
    High,
    Critical
}

public class ForensicEvidenceItem
{
    public string ItemId { get; set; } = Guid.NewGuid().ToString("N");
    public string ItemType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string? SourceSystem { get; set; }
    public string? FilePath { get; set; }
    public string? ContentHash { get; set; }
    public long? SizeBytes { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public string? CollectedBy { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class ChainOfCustodyRecord
{
    public string RecordId { get; set; } = Guid.NewGuid().ToString("N");
    public string Action { get; set; } = string.Empty;
    public string PerformedBy { get; set; } = string.Empty;
    public DateTime PerformedAtUtc { get; set; } = DateTime.UtcNow;
    public string? FromLocation { get; set; }
    public string? ToLocation { get; set; }
    public string? Notes { get; set; }
    public string? Signature { get; set; }
}
