using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Audit Hash Chain service interface for append-only audit logs and Merkle hash chains.
/// </summary>
public interface IAuditHashChainService
{
    Task<AuditHashChain> CreateChainAsync(CreateChainRequest request);
    Task<AuditHashChain?> GetChainAsync(Guid chainId);
    Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer);
    Task<AuditEntry> AppendEntryAsync(Guid chainId, AppendEntryRequest request);
    Task<AuditBlock> FinalizeBlockAsync(Guid chainId, string finalizedBy);
    Task<bool> VerifyBlockIntegrityAsync(Guid blockId);
    Task<ChainIntegrityResult> VerifyChainIntegrityAsync(Guid chainId);
    Task<ChainCheckpoint> CreateCheckpointAsync(Guid chainId, string checkpointedBy, string? externalAnchor = null);
    Task<AuditHashChain> SealChainAsync(Guid chainId, string sealedBy);
    Task<LegalReplayResult> ExecuteLegalReplayAsync(LegalReplayRequest request);
    Task<SovereignRepositoryEntry> PublishToSovereignRepositoryAsync(Guid chainId, long blockNumber, string publishedBy);
    Task<List<SovereignRepositoryEntry>> GetSovereignRepositoryEntriesAsync(string repositoryId);
    Task<string> ComputeMerkleRootAsync(Guid blockId);
    Task<MerkleProof> GenerateMerkleProofAsync(Guid blockId, Guid entryId);
    Task<bool> VerifyMerkleProofAsync(MerkleProof proof);
}

/// <summary>
/// Request to create a new audit hash chain.
/// </summary>
public class CreateChainRequest
{
    public string ChainName { get; set; } = string.Empty;
    public LedgerLayer Layer { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
    public string HashAlgorithm { get; set; } = "SHA256";
}

/// <summary>
/// Request to append an entry to the audit chain.
/// </summary>
public class AppendEntryRequest
{
    public AuditEventType EventType { get; set; }
    public string EntityType { get; set; } = string.Empty;
    public Guid? EntityId { get; set; }
    public string? KoreId { get; set; }
    public string ActorId { get; set; } = string.Empty;
    public string ActorName { get; set; } = string.Empty;
    public InstitutionalRole? ActorRole { get; set; }
    public string Action { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string? OldValue { get; set; }
    public string? NewValue { get; set; }
    public string? IpAddress { get; set; }
    public string? UserAgent { get; set; }
    public string? SessionId { get; set; }
    public string? CorrelationId { get; set; }
    public Dictionary<string, string>? Metadata { get; set; }
}

/// <summary>
/// Result of chain integrity verification.
/// </summary>
public class ChainIntegrityResult
{
    public Guid ChainId { get; set; }
    public bool IsValid { get; set; }
    public long TotalBlocks { get; set; }
    public long ValidBlocks { get; set; }
    public long InvalidBlocks { get; set; }
    public List<IntegrityIssue> Issues { get; set; } = new();
    public DateTime VerifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string VerifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Integrity issue found during verification.
/// </summary>
public class IntegrityIssue
{
    public long BlockNumber { get; set; }
    public Guid? EntryId { get; set; }
    public string IssueType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ExpectedHash { get; set; } = string.Empty;
    public string ActualHash { get; set; } = string.Empty;
}

/// <summary>
/// Merkle proof for an entry.
/// </summary>
public class MerkleProof
{
    public Guid BlockId { get; set; }
    public Guid EntryId { get; set; }
    public string EntryHash { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public List<MerkleProofNode> ProofPath { get; set; } = new();
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Node in a Merkle proof path.
/// </summary>
public class MerkleProofNode
{
    public string Hash { get; set; } = string.Empty;
    public bool IsLeft { get; set; }
    public int Level { get; set; }
}
