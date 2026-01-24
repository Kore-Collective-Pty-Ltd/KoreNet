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

    public async Task<AuditHashChain?> GetChainAsync(Guid chainId)
    {
        return await _context.AuditHashChains
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .ThenInclude(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(c => c.Id == chainId);
    }

    public async Task<AuditHashChain?> GetChainByIdAsync(string chainId)
    {
        return await _context.AuditHashChains
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .FirstOrDefaultAsync(c => c.ChainId == chainId);
    }

    public async Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer)
    {
        return await _context.AuditHashChains
            .Where(c => c.Layer == layer && c.IsActive && !c.IsSealed)
            .Include(c => c.Blocks.OrderBy(b => b.BlockNumber))
            .ThenInclude(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync();
    }

    public async Task<AuditHashChain> CreateChainAsync(AuditHashChain chain)
    {
        _context.AuditHashChains.Add(chain);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created audit hash chain {ChainId} for layer {Layer}", chain.ChainId, chain.Layer);
        return chain;
    }

    public async Task<AuditHashChain> UpdateChainAsync(AuditHashChain chain)
    {
        _context.AuditHashChains.Update(chain);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated audit hash chain {ChainId}", chain.ChainId);
        return chain;
    }

    public async Task<AuditBlock> AddBlockAsync(AuditBlock block)
    {
        _context.AuditBlocks.Add(block);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added block {BlockNumber} to chain {ChainId}", block.BlockNumber, block.ChainId);
        return block;
    }

    public async Task<AuditBlock?> GetBlockAsync(Guid blockId)
    {
        return await _context.AuditBlocks
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(b => b.Id == blockId);
    }

    public async Task<AuditBlock?> GetBlockByNumberAsync(Guid chainId, long blockNumber)
    {
        return await _context.AuditBlocks
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .FirstOrDefaultAsync(b => b.ChainId == chainId && b.BlockNumber == blockNumber);
    }

    public async Task<List<AuditBlock>> GetBlocksAsync(Guid chainId, long fromBlock, long toBlock)
    {
        return await _context.AuditBlocks
            .Where(b => b.ChainId == chainId && b.BlockNumber >= fromBlock && b.BlockNumber <= toBlock)
            .Include(b => b.Entries.OrderBy(e => e.Sequence))
            .OrderBy(b => b.BlockNumber)
            .ToListAsync();
    }

    public async Task AddEntryAsync(AuditEntry entry)
    {
        _context.AuditEntries.Add(entry);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Added audit entry {EventType} to block {BlockId}", entry.EventType, entry.BlockId);
    }

    public async Task<List<AuditEntry>> GetEntriesForBlockAsync(Guid blockId)
    {
        return await _context.AuditEntries
            .Where(e => e.BlockId == blockId)
            .OrderBy(e => e.Sequence)
            .ToListAsync();
    }

    public async Task<List<AuditEntry>> QueryEntriesAsync(LegalReplayRequest request)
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
            .ToListAsync();
    }

    public async Task AddCheckpointAsync(ChainCheckpoint checkpoint)
    {
        _context.ChainCheckpoints.Add(checkpoint);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added checkpoint for block {BlockNumber} in chain {ChainId}", 
            checkpoint.BlockNumber, checkpoint.ChainId);
    }

    public async Task<List<ChainCheckpoint>> GetCheckpointsAsync(Guid chainId)
    {
        return await _context.ChainCheckpoints
            .Where(c => c.ChainId == chainId)
            .OrderBy(c => c.BlockNumber)
            .ToListAsync();
    }

    public async Task<SovereignRepositoryEntry> PublishToRepositoryAsync(SovereignRepositoryEntry entry)
    {
        _context.SovereignRepositoryEntries.Add(entry);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Published entry {EntryReference} to sovereign repository {RepositoryId}", 
            entry.EntryReference, entry.RepositoryId);
        return entry;
    }

    public async Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesAsync(string repositoryId)
    {
        return await _context.SovereignRepositoryEntries
            .Where(e => e.RepositoryId == repositoryId)
            .OrderByDescending(e => e.PublishedAtUtc)
            .ToListAsync();
    }
}
