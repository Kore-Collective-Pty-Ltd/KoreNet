using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Data.Repositories;

public class AuditHashChainRepository : IAuditHashChainRepository
{
    private readonly LedgerDbContext _context;
    private readonly ILogger<AuditHashChainRepository> _logger;

    public AuditHashChainRepository(LedgerDbContext context, ILogger<AuditHashChainRepository> logger)
    {
        _context = context;
        _logger = logger;
    }

    public async Task<AuditHashChain?> GetChainAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditHashChains
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .ThenInclude(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(c => c.Id == chainId, cancellationToken);
    }

    public async Task<AuditHashChain?> GetChainByIdAsync(string chainId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditHashChains
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .FirstOrDefaultAsync(c => c.ChainId == chainId, cancellationToken);
    }

    public async Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer, CancellationToken cancellationToken = default)
    {
        return await _context.AuditHashChains
            .Where(c => c.Layer == layer && c.IsActive && !c.IsSealed)
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .ThenInclude(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(cancellationToken);
    }

    public async Task<List<AuditHashChain>> GetAllChainsAsync(CancellationToken cancellationToken = default)
    {
        return await _context.AuditHashChains
            .OrderBy(c => c.Layer)
            .ThenByDescending(c => c.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<AuditHashChain>> GetChainsByLayerAsync(LedgerLayer layer, CancellationToken cancellationToken = default)
    {
        return await _context.AuditHashChains
            .Where(c => c.Layer == layer)
            .OrderByDescending(c => c.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<AuditHashChain> CreateChainAsync(AuditHashChain chain, CancellationToken cancellationToken = default)
    {
        chain.CreatedAtUtc = DateTime.UtcNow;
        _context.AuditHashChains.Add(chain);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created audit hash chain {ChainId} for layer {Layer}", chain.ChainId, chain.Layer);
        return chain;
    }

    public async Task<AuditHashChain> UpdateChainAsync(AuditHashChain chain, CancellationToken cancellationToken = default)
    {
        _context.AuditHashChains.Update(chain);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated audit hash chain {ChainId}", chain.ChainId);
        return chain;
    }

    public async Task SealChainAsync(Guid chainId, string sealedBy, string reason, CancellationToken cancellationToken = default)
    {
        var chain = await _context.AuditHashChains.FindAsync(new object[] { chainId }, cancellationToken);
        if (chain == null)
            throw new InvalidOperationException($"Chain {chainId} not found");

        chain.IsSealed = true;
        chain.SealedAtUtc = DateTime.UtcNow;
        chain.SealedBy = sealedBy;
        chain.SealReason = reason;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Sealed audit hash chain {ChainId} by {SealedBy}: {Reason}", 
            chain.ChainId, sealedBy, reason);
    }

    public async Task<AuditBlock> AddBlockAsync(AuditBlock block, CancellationToken cancellationToken = default)
    {
        block.CreatedAtUtc = DateTime.UtcNow;
        _context.AuditBlocks.Add(block);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added block {BlockNumber} to chain {ChainId}", block.BlockNumber, block.ChainId);
        return block;
    }

    public async Task<AuditBlock?> GetBlockAsync(Guid blockId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(b => b.Id == blockId, cancellationToken);
    }

    public async Task<AuditBlock?> GetBlockByHashAsync(string blockHash, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(b => b.BlockHash == blockHash, cancellationToken);
    }

    public async Task<AuditBlock?> GetBlockByNumberAsync(Guid chainId, long blockNumber, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(b => b.ChainId == chainId && b.BlockNumber == blockNumber, cancellationToken);
    }

    public async Task<AuditBlock?> GetLatestBlockAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Where(b => b.ChainId == chainId)
            .OrderByDescending(b => b.BlockNumber)
            .FirstOrDefaultAsync(cancellationToken);
    }

    public async Task<List<AuditBlock>> GetBlocksAsync(Guid chainId, long fromBlock, long toBlock, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Where(b => b.ChainId == chainId && b.BlockNumber >= fromBlock && b.BlockNumber <= toBlock)
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .OrderBy(b => b.BlockNumber)
            .ToListAsync(cancellationToken);
    }

    public async Task<long> GetBlockCountAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditBlocks
            .Where(b => b.ChainId == chainId)
            .CountAsync(cancellationToken);
    }

    public async Task AddEntryAsync(AuditEntry entry, CancellationToken cancellationToken = default)
    {
        entry.TimestampUtc = DateTime.UtcNow;
        _context.AuditEntries.Add(entry);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Added audit entry {EventType} to block {BlockId}", entry.EventType, entry.BlockId);
    }

    public async Task AddEntriesBatchAsync(List<AuditEntry> entries, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        foreach (var entry in entries)
        {
            entry.TimestampUtc = now;
        }
        
        await _context.AuditEntries.AddRangeAsync(entries, cancellationToken);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added batch of {Count} audit entries", entries.Count);
    }

    public async Task<List<AuditEntry>> GetEntriesForBlockAsync(Guid blockId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditEntries
            .Where(e => e.BlockId == blockId)
            .OrderBy(e => e.Sequence)
            .ToListAsync(cancellationToken);
    }

    public async Task<AuditEntry?> GetEntryAsync(Guid entryId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditEntries
            .FirstOrDefaultAsync(e => e.Id == entryId, cancellationToken);
    }

    public async Task<AuditEntry?> GetEntryByHashAsync(string entryHash, CancellationToken cancellationToken = default)
    {
        return await _context.AuditEntries
            .FirstOrDefaultAsync(e => e.EntryHash == entryHash, cancellationToken);
    }

    public async Task<List<AuditEntry>> GetEntriesForEntityAsync(Guid entityId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditEntries
            .Where(e => e.EntityId == entityId)
            .OrderBy(e => e.TimestampUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<AuditEntry>> GetEntriesForKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        return await _context.AuditEntries
            .Where(e => e.KoreId == koreId)
            .OrderBy(e => e.TimestampUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<AuditEntry>> GetEntriesPagedAsync(AuditEntryFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default)
    {
        var query = _context.AuditEntries.AsQueryable();

        if (filter.ChainId.HasValue)
        {
            var blockIds = await _context.AuditBlocks
                .Where(b => b.ChainId == filter.ChainId.Value)
                .Select(b => b.Id)
                .ToListAsync(cancellationToken);
            query = query.Where(e => blockIds.Contains(e.BlockId));
        }
        if (filter.BlockId.HasValue)
            query = query.Where(e => e.BlockId == filter.BlockId.Value);
        if (filter.EntityId.HasValue)
            query = query.Where(e => e.EntityId == filter.EntityId.Value);
        if (!string.IsNullOrEmpty(filter.KoreId))
            query = query.Where(e => e.KoreId == filter.KoreId);
        if (!string.IsNullOrEmpty(filter.ActorId))
            query = query.Where(e => e.ActorId == filter.ActorId);
        if (filter.EventType.HasValue)
            query = query.Where(e => e.EventType == filter.EventType.Value);
        if (filter.FromTimestamp.HasValue)
            query = query.Where(e => e.TimestampUtc >= filter.FromTimestamp.Value);
        if (filter.ToTimestamp.HasValue)
            query = query.Where(e => e.TimestampUtc <= filter.ToTimestamp.Value);

        var totalCount = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderByDescending(e => e.TimestampUtc)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PagedResult<AuditEntry>(items, totalCount, page, pageSize);
    }

    public async Task<List<AuditEntry>> QueryEntriesAsync(LegalReplayRequest request, CancellationToken cancellationToken = default)
    {
        var query = _context.AuditEntries.AsQueryable();

        if (request.FromTimestamp.HasValue)
            query = query.Where(e => e.TimestampUtc >= request.FromTimestamp.Value);
            
        if (request.ToTimestamp.HasValue)
            query = query.Where(e => e.TimestampUtc <= request.ToTimestamp.Value);
            
        if (request.EntityId.HasValue)
            query = query.Where(e => e.EntityId == request.EntityId.Value);
            
        if (!string.IsNullOrEmpty(request.KoreId))
            query = query.Where(e => e.KoreId == request.KoreId);
            
        if (!string.IsNullOrEmpty(request.ActorId))
            query = query.Where(e => e.ActorId == request.ActorId);
            
        if (request.EventTypes != null && request.EventTypes.Count > 0)
            query = query.Where(e => request.EventTypes.Contains(e.EventType));

        return await query
            .OrderBy(e => e.TimestampUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<bool> VerifyChainIntegrityAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        var blocks = await _context.AuditBlocks
            .Where(b => b.ChainId == chainId)
            .OrderBy(b => b.BlockNumber)
            .ToListAsync(cancellationToken);

        if (blocks.Count == 0)
            return true;

        for (int i = 1; i < blocks.Count; i++)
        {
            if (blocks[i].PreviousBlockHash != blocks[i - 1].BlockHash)
            {
                _logger.LogError("Chain integrity violation at block {BlockNumber}: expected previous hash {Expected}, found {Actual}",
                    blocks[i].BlockNumber, blocks[i - 1].BlockHash, blocks[i].PreviousBlockHash);
                return false;
            }
        }

        _logger.LogInformation("Chain {ChainId} integrity verified: {BlockCount} blocks", chainId, blocks.Count);
        return true;
    }

    public async Task AddCheckpointAsync(ChainCheckpoint checkpoint, CancellationToken cancellationToken = default)
    {
        checkpoint.CreatedAtUtc = DateTime.UtcNow;
        _context.ChainCheckpoints.Add(checkpoint);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added checkpoint for block {BlockNumber} in chain {ChainId}", 
            checkpoint.BlockNumber, checkpoint.ChainId);
    }

    public async Task<ChainCheckpoint?> GetCheckpointAsync(Guid checkpointId, CancellationToken cancellationToken = default)
    {
        return await _context.ChainCheckpoints
            .FirstOrDefaultAsync(c => c.Id == checkpointId, cancellationToken);
    }

    public async Task<List<ChainCheckpoint>> GetCheckpointsAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.ChainCheckpoints
            .Where(c => c.ChainId == chainId)
            .OrderBy(c => c.BlockNumber)
            .ToListAsync(cancellationToken);
    }

    public async Task<ChainCheckpoint?> GetLatestCheckpointAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.ChainCheckpoints
            .Where(c => c.ChainId == chainId)
            .OrderByDescending(c => c.BlockNumber)
            .FirstOrDefaultAsync(cancellationToken);
    }

    public async Task<SovereignRepositoryEntry> PublishToRepositoryAsync(SovereignRepositoryEntry entry, CancellationToken cancellationToken = default)
    {
        entry.PublishedAtUtc = DateTime.UtcNow;
        _context.SovereignRepositoryEntries.Add(entry);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Published entry {EntryReference} to sovereign repository {RepositoryId}", 
            entry.EntryReference, entry.RepositoryId);
        return entry;
    }

    public async Task<SovereignRepositoryEntry?> GetRepositoryEntryAsync(Guid entryId, CancellationToken cancellationToken = default)
    {
        return await _context.SovereignRepositoryEntries
            .FirstOrDefaultAsync(e => e.Id == entryId, cancellationToken);
    }

    public async Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesAsync(string repositoryId, CancellationToken cancellationToken = default)
    {
        return await _context.SovereignRepositoryEntries
            .Where(e => e.RepositoryId == repositoryId)
            .OrderByDescending(e => e.PublishedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<SovereignRepositoryEntry?> GetRepositoryEntryByReferenceAsync(string entryReference, CancellationToken cancellationToken = default)
    {
        return await _context.SovereignRepositoryEntries
            .FirstOrDefaultAsync(e => e.EntryReference == entryReference, cancellationToken);
    }

    public async Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesForChainAsync(Guid chainId, CancellationToken cancellationToken = default)
    {
        return await _context.SovereignRepositoryEntries
            .Where(e => e.SourceChainId == chainId)
            .OrderByDescending(e => e.PublishedAtUtc)
            .ToListAsync(cancellationToken);
    }
}
