using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Audit hash chain for append-only audit logs with Merkle tree support.
/// Provides legal replay engine capabilities for court evidence.
/// </summary>
public class AuditHashChain
{
    /// <summary>Unique identifier for this chain</summary>
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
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
