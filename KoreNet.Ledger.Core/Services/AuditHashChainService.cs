using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// Audit Hash Chain service implementation for append-only audit logs and Merkle hash chains.
/// Provides legal replay engine and sovereign repository publishing.
/// </summary>
public class AuditHashChainService : IAuditHashChainService
{
    private readonly ILogger<AuditHashChainService> _logger;
    private readonly IAuditHashChainRepository _chainRepository;
    private readonly ISigningService _signingService;
    
    private const int EntriesPerBlock = 100;
    
    public AuditHashChainService(
        ILogger<AuditHashChainService> logger,
        IAuditHashChainRepository chainRepository,
        ISigningService signingService)
    {
        _logger = logger;
        _chainRepository = chainRepository;
        _signingService = signingService;
    }
    
    public async Task<AuditHashChain> CreateChainAsync(CreateChainRequest request)
    {
        _logger.LogInformation("Creating audit hash chain: {ChainName} for layer {Layer}", request.ChainName, request.Layer);
        
        var genesisHash = ComputeGenesisHash(request.ChainName, request.Layer, DateTime.UtcNow);
        
        var chain = new AuditHashChain
        {
            ChainId = $"CHAIN-{request.Layer}-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}",
            ChainName = request.ChainName,
            Layer = request.Layer,
            GenesisHash = genesisHash,
            HeadHash = genesisHash,
            MerkleRoot = genesisHash,
            BlockCount = 0,
            LastBlockNumber = 0,
            IsSealed = false,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = request.CreatedBy,
            HashAlgorithm = request.HashAlgorithm
        };
        
        var createdChain = await _chainRepository.CreateChainAsync(chain);
        
        _logger.LogInformation("Audit hash chain created: {ChainId}", createdChain.ChainId);
        
        return createdChain;
    }
    
    public async Task<AuditHashChain?> GetChainAsync(Guid chainId)
    {
        return await _chainRepository.GetChainAsync(chainId);
    }
    
    public async Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer)
    {
        return await _chainRepository.GetActiveChainForLayerAsync(layer);
    }
    
    public async Task<AuditEntry> AppendEntryAsync(Guid chainId, AppendEntryRequest request)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        if (chain.IsSealed)
        {
            throw new InvalidOperationException($"Chain {chainId} is sealed and cannot accept new entries");
        }
        
        var currentBlock = chain.Blocks.LastOrDefault();
        if (currentBlock == null || currentBlock.EntryCount >= EntriesPerBlock)
        {
            currentBlock = await CreateNewBlockAsync(chain);
        }
        
        var previousEntry = currentBlock.Entries.LastOrDefault();
        var previousEntryHash = previousEntry?.EntryHash ?? currentBlock.PreviousBlockHash;
        
        var entry = new AuditEntry
        {
            BlockId = currentBlock.Id,
            Sequence = currentBlock.EntryCount + 1,
            EventType = request.EventType,
            EntityType = request.EntityType,
            EntityId = request.EntityId,
            KoreId = request.KoreId,
            ActorId = request.ActorId,
            ActorName = request.ActorName,
            ActorRole = request.ActorRole ?? InstitutionalRole.VIEWER,
            Action = request.Action,
            Description = request.Description,
            OldValue = request.OldValue,
            NewValue = request.NewValue,
            TimestampUtc = DateTime.UtcNow,
            IpAddress = request.IpAddress,
            UserAgent = request.UserAgent,
            SessionId = request.SessionId,
            CorrelationId = request.CorrelationId,
            Metadata = request.Metadata != null ? JsonSerializer.Serialize(request.Metadata) : null,
            PreviousEntryHash = previousEntryHash
        };
        
        entry.EntryHash = HashChainUtility.ComputeEntryHash(entry);
        entry.LickSignature = await _signingService.SignAsync(entry.EntryHash);
        
        await _chainRepository.AddEntryAsync(entry);
        
        currentBlock.EntryCount++;
        currentBlock.Entries.Add(entry);
        
        chain.HeadHash = entry.EntryHash;
        await _chainRepository.UpdateChainAsync(chain);
        
        _logger.LogDebug("Audit entry appended to chain {ChainId}: {EventType}", chainId, request.EventType);
        
        return entry;
    }
    
    public async Task<AuditBlock> FinalizeBlockAsync(Guid chainId, string finalizedBy)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        var currentBlock = chain.Blocks.LastOrDefault();
        if (currentBlock == null)
        {
            throw new InvalidOperationException($"No blocks found in chain {chainId}");
        }
        
        if (currentBlock.IsVerified)
        {
            throw new InvalidOperationException($"Block {currentBlock.BlockNumber} is already finalized");
        }
        
        var entryHashes = currentBlock.Entries.Select(e => e.EntryHash).ToList();
        currentBlock.MerkleRoot = HashChainUtility.ComputeMerkleRoot(entryHashes);
        currentBlock.BlockHash = HashChainUtility.ComputeBlockHash(currentBlock);
        currentBlock.LickSignature = await _signingService.SignAsync(currentBlock.BlockHash);
        currentBlock.IsVerified = true;
        currentBlock.LastVerifiedAtUtc = DateTime.UtcNow;
        currentBlock.VerificationResult = "FINALIZED";
        
        chain.MerkleRoot = currentBlock.MerkleRoot;
        chain.HeadHash = currentBlock.BlockHash;
        chain.LastBlockAtUtc = DateTime.UtcNow;
        
        await _chainRepository.UpdateChainAsync(chain);
        
        _logger.LogInformation("Block {BlockNumber} finalized in chain {ChainId}", currentBlock.BlockNumber, chainId);
        
        return currentBlock;
    }
    
    public async Task<bool> VerifyBlockIntegrityAsync(Guid blockId)
    {
        var block = await _chainRepository.GetBlockAsync(blockId);
        if (block == null)
        {
            return false;
        }
        
        return HashChainUtility.VerifyBlockIntegrity(block);
    }
    
    public async Task<ChainIntegrityResult> VerifyChainIntegrityAsync(Guid chainId)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        var result = new ChainIntegrityResult
        {
            ChainId = chainId,
            TotalBlocks = chain.BlockCount,
            IsValid = true
        };
        
        string? previousBlockHash = chain.GenesisHash;
        
        foreach (var block in chain.Blocks.OrderBy(b => b.BlockNumber))
        {
            if (block.PreviousBlockHash != previousBlockHash)
            {
                result.IsValid = false;
                result.InvalidBlocks++;
                result.Issues.Add(new IntegrityIssue
                {
                    BlockNumber = block.BlockNumber,
                    IssueType = "PREVIOUS_HASH_MISMATCH",
                    Description = "Block's previous hash does not match the actual previous block hash",
                    ExpectedHash = previousBlockHash ?? "GENESIS",
                    ActualHash = block.PreviousBlockHash
                });
            }
            else
            {
                result.ValidBlocks++;
            }
            
            if (!HashChainUtility.VerifyBlockIntegrity(block))
            {
                result.IsValid = false;
                result.Issues.Add(new IntegrityIssue
                {
                    BlockNumber = block.BlockNumber,
                    IssueType = "BLOCK_HASH_INVALID",
                    Description = "Block hash does not match computed hash",
                    ExpectedHash = HashChainUtility.ComputeBlockHash(block),
                    ActualHash = block.BlockHash
                });
            }
            
            string? previousEntryHash = block.PreviousBlockHash;
            foreach (var entry in block.Entries.OrderBy(e => e.Sequence))
            {
                if (entry.PreviousEntryHash != previousEntryHash)
                {
                    result.IsValid = false;
                    result.Issues.Add(new IntegrityIssue
                    {
                        BlockNumber = block.BlockNumber,
                        EntryId = entry.Id,
                        IssueType = "ENTRY_CHAIN_BREAK",
                        Description = "Entry's previous hash does not match",
                        ExpectedHash = previousEntryHash ?? "BLOCK_START",
                        ActualHash = entry.PreviousEntryHash
                    });
                }
                
                var computedEntryHash = HashChainUtility.ComputeEntryHash(entry);
                if (entry.EntryHash != computedEntryHash)
                {
                    result.IsValid = false;
                    result.Issues.Add(new IntegrityIssue
                    {
                        BlockNumber = block.BlockNumber,
                        EntryId = entry.Id,
                        IssueType = "ENTRY_HASH_INVALID",
                        Description = "Entry hash does not match computed hash",
                        ExpectedHash = computedEntryHash,
                        ActualHash = entry.EntryHash
                    });
                }
                
                previousEntryHash = entry.EntryHash;
            }
            
            previousBlockHash = block.BlockHash;
        }
        
        _logger.LogInformation("Chain integrity verification completed for {ChainId}: Valid={IsValid}, Issues={IssueCount}", 
            chainId, result.IsValid, result.Issues.Count);
        
        return result;
    }
    
    public async Task<ChainCheckpoint> CreateCheckpointAsync(Guid chainId, string checkpointedBy, string? externalAnchor = null)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        var latestBlock = chain.Blocks.OrderByDescending(b => b.BlockNumber).FirstOrDefault();
        if (latestBlock == null)
        {
            throw new InvalidOperationException($"No blocks found in chain {chainId}");
        }
        
        var checkpoint = new ChainCheckpoint
        {
            ChainId = chainId,
            BlockNumber = latestBlock.BlockNumber,
            BlockHash = latestBlock.BlockHash,
            MerkleRoot = latestBlock.MerkleRoot,
            CheckpointAtUtc = DateTime.UtcNow,
            CheckpointedBy = checkpointedBy,
            ExternalAnchor = externalAnchor,
            IsVerified = true,
            VerifiedAtUtc = DateTime.UtcNow,
            VerifiedBy = checkpointedBy
        };
        
        await _chainRepository.AddCheckpointAsync(checkpoint);
        
        _logger.LogInformation("Checkpoint created for chain {ChainId} at block {BlockNumber}", chainId, latestBlock.BlockNumber);
        
        return checkpoint;
    }
    
    public async Task<AuditHashChain> SealChainAsync(Guid chainId, string sealedBy)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        if (chain.IsSealed)
        {
            throw new InvalidOperationException($"Chain {chainId} is already sealed");
        }
        
        var currentBlock = chain.Blocks.LastOrDefault();
        if (currentBlock != null && !currentBlock.IsVerified)
        {
            await FinalizeBlockAsync(chainId, sealedBy);
        }
        
        chain.IsSealed = true;
        chain.SealedAtUtc = DateTime.UtcNow;
        chain.SealedBy = sealedBy;
        chain.SealSignature = await _signingService.SignAsync($"{chain.ChainId}|{chain.HeadHash}|{chain.SealedAtUtc:O}");
        
        var updatedChain = await _chainRepository.UpdateChainAsync(chain);
        
        _logger.LogInformation("Chain {ChainId} sealed by {SealedBy}", chainId, sealedBy);
        
        return updatedChain;
    }
    
    public async Task<LegalReplayResult> ExecuteLegalReplayAsync(LegalReplayRequest request)
    {
        _logger.LogInformation("Executing legal replay for chain {ChainId}", request.ChainId);
        
        var entries = await _chainRepository.QueryEntriesAsync(request);
        
        var result = new LegalReplayResult
        {
            RequestId = request.Id,
            Success = true,
            TotalEntries = entries.Count,
            TotalBlocks = entries.Select(e => e.BlockId).Distinct().Count(),
            FromTimestamp = entries.Min(e => e.TimestampUtc),
            ToTimestamp = entries.Max(e => e.TimestampUtc),
            OutputFormat = "JSON",
            OutputData = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(entries, new JsonSerializerOptions { WriteIndented = true })),
            GeneratedAtUtc = DateTime.UtcNow,
            GeneratedBy = request.RequestedBy
        };
        
        var outputDataString = Encoding.UTF8.GetString(result.OutputData);
        result.OutputHash = ComputeHash(outputDataString);
        result.LickSignature = await _signingService.SignAsync(result.OutputHash);
        
        var integrityResult = await VerifyChainIntegrityAsync(request.ChainId);
        result.ChainIntegrityVerified = integrityResult.IsValid;
        result.IntegrityIssues = integrityResult.Issues.Select(i => i.Description).ToList();
        
        _logger.LogInformation("Legal replay completed: {EntryCount} entries, Integrity={IsValid}", 
            result.TotalEntries, result.ChainIntegrityVerified);
        
        return result;
    }
    
    public async Task<SovereignRepositoryEntry> PublishToSovereignRepositoryAsync(Guid chainId, long blockNumber, string publishedBy)
    {
        var chain = await _chainRepository.GetChainAsync(chainId);
        if (chain == null)
        {
            throw new InvalidOperationException($"Chain {chainId} not found");
        }
        
        var block = await _chainRepository.GetBlockByNumberAsync(chainId, blockNumber);
        if (block == null)
        {
            throw new InvalidOperationException($"Block {blockNumber} not found in chain {chainId}");
        }
        
        var entry = new SovereignRepositoryEntry
        {
            RepositoryId = "KORE-SOVEREIGN-REPO",
            EntryReference = $"SOV-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}",
            EntryType = "AUDIT_BLOCK",
            SourceChainId = chain.Id,
            SourceBlockNumber = blockNumber,
            SourceBlockHash = block.BlockHash,
            ContentHash = block.MerkleRoot,
            ContentSummary = $"Block {blockNumber} from {chain.ChainName} containing {block.EntryCount} entries",
            PublishedAtUtc = DateTime.UtcNow,
            PublishedBy = publishedBy,
            IsPublic = true,
            Tags = new List<string> { chain.Layer.ToString(), "AUDIT", "IMMUTABLE" }
        };
        
        entry.LickSignature = await _signingService.SignAsync($"{entry.EntryReference}|{entry.ContentHash}");
        
        var publishedEntry = await _chainRepository.PublishToRepositoryAsync(entry);
        
        _logger.LogInformation("Block {BlockNumber} published to sovereign repository: {EntryReference}", 
            blockNumber, entry.EntryReference);
        
        return publishedEntry;
    }
    
    public async Task<List<SovereignRepositoryEntry>> GetSovereignRepositoryEntriesAsync(string repositoryId)
    {
        return await _chainRepository.GetRepositoryEntriesAsync(repositoryId);
    }
    
    public async Task<string> ComputeMerkleRootAsync(Guid blockId)
    {
        var entries = await _chainRepository.GetEntriesForBlockAsync(blockId);
        var hashes = entries.Select(e => e.EntryHash).ToList();
        return HashChainUtility.ComputeMerkleRoot(hashes);
    }
    
    public async Task<MerkleProof> GenerateMerkleProofAsync(Guid blockId, Guid entryId)
    {
        var entries = await _chainRepository.GetEntriesForBlockAsync(blockId);
        var targetEntry = entries.FirstOrDefault(e => e.Id == entryId);
        
        if (targetEntry == null)
        {
            throw new InvalidOperationException($"Entry {entryId} not found in block {blockId}");
        }
        
        var hashes = entries.Select(e => e.EntryHash).ToList();
        var targetIndex = entries.IndexOf(targetEntry);
        
        var proof = new MerkleProof
        {
            BlockId = blockId,
            EntryId = entryId,
            EntryHash = targetEntry.EntryHash,
            MerkleRoot = HashChainUtility.ComputeMerkleRoot(hashes)
        };
        
        proof.ProofPath = BuildMerkleProofPath(hashes, targetIndex);
        
        return proof;
    }
    
    public Task<bool> VerifyMerkleProofAsync(MerkleProof proof)
    {
        var currentHash = proof.EntryHash;
        
        foreach (var node in proof.ProofPath)
        {
            currentHash = node.IsLeft 
                ? ComputeHash(node.Hash + currentHash)
                : ComputeHash(currentHash + node.Hash);
        }
        
        return Task.FromResult(currentHash == proof.MerkleRoot); // Production: sync result wrapped
    }
    
    private async Task<AuditBlock> CreateNewBlockAsync(AuditHashChain chain)
    {
        var previousBlock = chain.Blocks.LastOrDefault();
        var previousBlockHash = previousBlock?.BlockHash ?? chain.GenesisHash;
        
        var block = new AuditBlock
        {
            ChainId = chain.Id,
            BlockNumber = chain.LastBlockNumber + 1,
            PreviousBlockHash = previousBlockHash,
            TimestampUtc = DateTime.UtcNow,
            EntryCount = 0,
            CreatedBy = "SYSTEM"
        };
        
        var createdBlock = await _chainRepository.AddBlockAsync(block);
        
        chain.BlockCount++;
        chain.LastBlockNumber = block.BlockNumber;
        chain.Blocks.Add(createdBlock);
        
        await _chainRepository.UpdateChainAsync(chain);
        
        _logger.LogDebug("New block {BlockNumber} created in chain {ChainId}", block.BlockNumber, chain.ChainId);
        
        return createdBlock;
    }
    
    private static List<MerkleProofNode> BuildMerkleProofPath(List<string> hashes, int targetIndex)
    {
        var path = new List<MerkleProofNode>();
        var level = 0;
        
        while (hashes.Count > 1)
        {
            var newHashes = new List<string>();
            var siblingIndex = targetIndex % 2 == 0 ? targetIndex + 1 : targetIndex - 1;
            
            if (siblingIndex < hashes.Count)
            {
                path.Add(new MerkleProofNode
                {
                    Hash = hashes[siblingIndex],
                    IsLeft = siblingIndex < targetIndex,
                    Level = level
                });
            }
            
            for (int i = 0; i < hashes.Count; i += 2)
            {
                if (i + 1 < hashes.Count)
                {
                    newHashes.Add(ComputeHash(hashes[i] + hashes[i + 1]));
                }
                else
                {
                    newHashes.Add(hashes[i]);
                }
            }
            
            hashes = newHashes;
            targetIndex /= 2;
            level++;
        }
        
        return path;
    }
    
    private static string ComputeGenesisHash(string chainName, LedgerLayer layer, DateTime timestamp)
    {
        var data = $"GENESIS|{chainName}|{layer}|{timestamp:O}";
        return ComputeHash(data);
    }
    
    private static string ComputeHash(string input)
    {
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
