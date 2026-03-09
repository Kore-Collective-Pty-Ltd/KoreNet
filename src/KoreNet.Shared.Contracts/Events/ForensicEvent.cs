using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Domain event for forensic evidence collection.
/// Published to the 'forensic-events' topic. APPEND-ONLY - cannot be modified or deleted.
/// </summary>
public class ForensicEvent : BaseEvent
{
    /// <summary>
    /// Type of forensic event.
    /// </summary>
    public ForensicEventType EventCategory { get; set; }

    /// <summary>
    /// Unique evidence bundle ID.
    /// </summary>
    public string EvidenceBundleId { get; set; } = $"EVD-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..40];

    /// <summary>
    /// Related transaction ID.
    /// </summary>
    public string? TransactionId { get; set; }

    /// <summary>
    /// Related KoreID.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Related Vault ID.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// Related UETR.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Related Sentinel alert ID.
    /// </summary>
    public string? SentinelAlertId { get; set; }

    /// <summary>
    /// Escalation tier at time of evidence collection.
    /// </summary>
    public int? EscalationTier { get; set; }

    /// <summary>
    /// Evidence description.
    /// </summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>
    /// Evidence artifacts (paths to files).
    /// </summary>
    public List<ForensicArtifact> Artifacts { get; set; } = new();

    /// <summary>
    /// Ledger hash at time of evidence collection.
    /// </summary>
    public string? LedgerHash { get; set; }

    /// <summary>
    /// Genesis hash for audit trail.
    /// </summary>
    public string? GenesisHash { get; set; }

    /// <summary>
    /// Posting timestamp (if applicable).
    /// </summary>
    public DateTimeOffset? PostingTimestamp { get; set; }

    /// <summary>
    /// Absence of ACK proof (if applicable).
    /// </summary>
    public string? AbsenceOfAckProof { get; set; }

    /// <summary>
    /// LICK signature hash.
    /// </summary>
    public string? LickSignatureHash { get; set; }

    /// <summary>
    /// UV event chain reference.
    /// </summary>
    public string? UvEventChain { get; set; }

    /// <summary>
    /// Chain of custody entries.
    /// </summary>
    public List<ChainOfCustodyEntry> ChainOfCustody { get; set; } = new();

    /// <summary>
    /// Whether the evidence is sealed (immutable).
    /// </summary>
    public bool IsSealed { get; set; }

    /// <summary>
    /// Sealed at timestamp.
    /// </summary>
    public DateTimeOffset? SealedAt { get; set; }

    /// <summary>
    /// Sealed by.
    /// </summary>
    public string? SealedBy { get; set; }

    /// <summary>
    /// Seal hash (SHA-256 of all evidence).
    /// </summary>
    public string? SealHash { get; set; }
}

public class ForensicArtifact
{
    public string ArtifactId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    public string Name { get; set; } = string.Empty;
    public string Path { get; set; } = string.Empty;
    public string ContentType { get; set; } = "application/octet-stream";
    public long SizeBytes { get; set; }
    public string ContentHash { get; set; } = string.Empty;
    public DateTimeOffset CollectedAt { get; set; } = DateTimeOffset.UtcNow;
}

public class ChainOfCustodyEntry
{
    public string EntryId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    public DateTimeOffset Timestamp { get; set; } = DateTimeOffset.UtcNow;
    public string Action { get; set; } = string.Empty;
    public string Actor { get; set; } = string.Empty;
    public string? Notes { get; set; }
    public string Hash { get; set; } = string.Empty;
}

public enum ForensicEventType
{
    EvidenceCollection,
    EvidenceSealing,
    ChainOfCustodyTransfer,
    RegulatoryPackAssembly,
    AuditTrailSnapshot,
    ComplianceInvestigation,
    DisputeResolution,
    FraudInvestigation
}
