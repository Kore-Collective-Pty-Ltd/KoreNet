using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Data.Repositories;

public class LedgerRepository : ILedgerRepository
{
    private readonly LedgerDbContext _context;
    private readonly ILogger<LedgerRepository> _logger;

    public LedgerRepository(LedgerDbContext context, ILogger<LedgerRepository> logger)
    {
        _context = context;
        _logger = logger;
    }

    public async Task<LedgerEntry?> GetEntryAsync(Guid entryId, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Include(e => e.PromotionHistory)
            .FirstOrDefaultAsync(e => e.Id == entryId, cancellationToken);
    }

    public async Task<LedgerEntry?> GetEntryByKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Include(e => e.PromotionHistory)
            .FirstOrDefaultAsync(e => e.KoreId == koreId, cancellationToken);
    }

    public async Task<List<LedgerEntry>> GetEntriesByCorrelationIdAsync(string correlationId, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Where(e => e.CorrelationId == correlationId)
            .OrderBy(e => e.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LedgerEntry>> GetEntriesByStateAsync(PromotionState state, int limit = 100, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Where(e => e.PromotionState == state)
            .OrderBy(e => e.CreatedAtUtc)
            .Take(limit)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LedgerEntry>> GetEntriesByLayerAsync(LedgerLayer layer, int limit = 100, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Where(e => e.Layer == layer)
            .OrderByDescending(e => e.SequenceNumber)
            .Take(limit)
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<LedgerEntry>> GetEntriesPagedAsync(LedgerEntryFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default)
    {
        var query = _context.LedgerEntries.AsQueryable();

        if (filter.Layer.HasValue)
            query = query.Where(e => e.Layer == filter.Layer.Value);
        if (filter.State.HasValue)
            query = query.Where(e => e.PromotionState == filter.State.Value);
        if (filter.LegalStatus.HasValue)
            query = query.Where(e => e.LegalStatus == filter.LegalStatus.Value);
        if (filter.RecognitionState.HasValue)
            query = query.Where(e => e.RecognitionState == filter.RecognitionState.Value);
        if (!string.IsNullOrEmpty(filter.Currency))
            query = query.Where(e => e.Currency == filter.Currency);
        if (filter.MinAmount.HasValue)
            query = query.Where(e => e.Amount >= filter.MinAmount.Value);
        if (filter.MaxAmount.HasValue)
            query = query.Where(e => e.Amount <= filter.MaxAmount.Value);
        if (filter.FromDate.HasValue)
            query = query.Where(e => e.CreatedAtUtc >= filter.FromDate.Value);
        if (filter.ToDate.HasValue)
            query = query.Where(e => e.CreatedAtUtc <= filter.ToDate.Value);
        if (!string.IsNullOrEmpty(filter.SourceVaultId))
            query = query.Where(e => e.SourceVaultId == filter.SourceVaultId);
        if (!string.IsNullOrEmpty(filter.DestinationVaultId))
            query = query.Where(e => e.DestinationVaultId == filter.DestinationVaultId);

        var totalCount = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderByDescending(e => e.CreatedAtUtc)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PagedResult<LedgerEntry>(items, totalCount, page, pageSize);
    }

    public async Task<List<LedgerEntry>> GetEntriesByDateRangeAsync(DateTime from, DateTime to, LedgerLayer? layer = null, CancellationToken cancellationToken = default)
    {
        var query = _context.LedgerEntries
            .Where(e => e.CreatedAtUtc >= from && e.CreatedAtUtc <= to);

        if (layer.HasValue)
            query = query.Where(e => e.Layer == layer.Value);

        return await query
            .OrderBy(e => e.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LedgerEntry>> GetPendingPromotionEntriesAsync(int limit = 100, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Where(e => e.PromotionState == PromotionState.RECOGNIZED || 
                       e.PromotionState == PromotionState.LEGALLY_PENDING)
            .OrderBy(e => e.CreatedAtUtc)
            .Take(limit)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LedgerEntry>> GetStuckEntriesAsync(TimeSpan threshold, CancellationToken cancellationToken = default)
    {
        var cutoffTime = DateTime.UtcNow - threshold;
        return await _context.LedgerEntries
            .Where(e => e.PromotionState != PromotionState.SETTLED && 
                       e.PromotionState != PromotionState.IMMUTABLE &&
                       e.ModifiedAtUtc < cutoffTime)
            .OrderBy(e => e.ModifiedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<LedgerEntry> CreateEntryAsync(LedgerEntry entry, CancellationToken cancellationToken = default)
    {
        entry.SequenceNumber = await GetNextSequenceNumberAsync(entry.Layer, cancellationToken);
        entry.CreatedAtUtc = DateTime.UtcNow;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        
        _context.LedgerEntries.Add(entry);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created ledger entry {KoreId} in layer {Layer} with sequence {Sequence}", 
            entry.KoreId, entry.Layer, entry.SequenceNumber);
        return entry;
    }

    public async Task<LedgerEntry> UpdateEntryAsync(LedgerEntry entry, CancellationToken cancellationToken = default)
    {
        entry.ModifiedAtUtc = DateTime.UtcNow;
        _context.LedgerEntries.Update(entry);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated ledger entry {KoreId}", entry.KoreId);
        return entry;
    }

    public async Task<List<LedgerEntry>> BulkCreateEntriesAsync(List<LedgerEntry> entries, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var entriesByLayer = entries.GroupBy(e => e.Layer);
        
        foreach (var layerGroup in entriesByLayer)
        {
            var startSequence = await GetNextSequenceNumberAsync(layerGroup.Key, cancellationToken);
            var sequence = startSequence;
            
            foreach (var entry in layerGroup)
            {
                entry.SequenceNumber = sequence++;
                entry.CreatedAtUtc = now;
                entry.ModifiedAtUtc = now;
            }
        }
        
        await _context.LedgerEntries.AddRangeAsync(entries, cancellationToken);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Bulk created {Count} ledger entries", entries.Count);
        return entries;
    }

    public async Task BulkUpdateStateAsync(List<Guid> entryIds, PromotionState newState, string reason, CancellationToken cancellationToken = default)
    {
        var entries = await _context.LedgerEntries
            .Where(e => entryIds.Contains(e.Id))
            .ToListAsync(cancellationToken);

        var now = DateTime.UtcNow;
        foreach (var entry in entries)
        {
            var previousState = entry.PromotionState;
            entry.PromotionState = newState;
            entry.ModifiedAtUtc = now;
            
            var historyEntry = new PromotionHistoryEntry
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                EntryId = entry.Id,
                PreviousState = previousState,
                NewState = newState,
                Reason = reason,
                TimestampUtc = now,
                PerformedBy = "SYSTEM"
            };
            _context.PromotionHistory.Add(historyEntry);
        }
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Bulk updated {Count} entries to state {State}", entries.Count, newState);
    }

    public async Task SoftDeleteEntryAsync(Guid entryId, string deletedBy, string reason, CancellationToken cancellationToken = default)
    {
        var entry = await _context.LedgerEntries.FindAsync(new object[] { entryId }, cancellationToken);
        if (entry == null)
            throw new InvalidOperationException($"Entry {entryId} not found");

        entry.IsDeleted = true;
        entry.DeletedAtUtc = DateTime.UtcNow;
        entry.DeletedBy = deletedBy;
        entry.DeletionReason = reason;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Soft deleted ledger entry {KoreId} by {DeletedBy}: {Reason}", 
            entry.KoreId, deletedBy, reason);
    }

    public async Task AddPromotionHistoryAsync(PromotionHistoryEntry historyEntry, CancellationToken cancellationToken = default)
    {
        _context.PromotionHistory.Add(historyEntry);
        await _context.SaveChangesAsync(cancellationToken);
    }

    public async Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId, CancellationToken cancellationToken = default)
    {
        return await _context.PromotionHistory
            .Where(h => h.EntryId == entryId)
            .OrderBy(h => h.TimestampUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<SigningMandate?> GetApplicableMandateAsync(LedgerEntry entry, CancellationToken cancellationToken = default)
    {
        return await _context.SigningMandates
            .Where(m => m.IsActive)
            .Where(m => m.EffectiveFrom <= DateTime.UtcNow)
            .Where(m => !m.EffectiveTo.HasValue || m.EffectiveTo.Value > DateTime.UtcNow)
            .Where(m => !m.AmountThreshold.HasValue || m.AmountThreshold.Value <= entry.Amount)
            .OrderByDescending(m => m.AmountThreshold)
            .FirstOrDefaultAsync(cancellationToken);
    }

    public async Task<long> GetNextSequenceNumberAsync(LedgerLayer layer, CancellationToken cancellationToken = default)
    {
        var maxSequence = await _context.LedgerEntries
            .Where(e => e.Layer == layer)
            .MaxAsync(e => (long?)e.SequenceNumber, cancellationToken) ?? 0;
        return maxSequence + 1;
    }

    public async Task<Dictionary<PromotionState, int>> GetStateCountsAsync(LedgerLayer? layer = null, CancellationToken cancellationToken = default)
    {
        var query = _context.LedgerEntries.AsQueryable();
        
        if (layer.HasValue)
            query = query.Where(e => e.Layer == layer.Value);

        return await query
            .GroupBy(e => e.PromotionState)
            .Select(g => new { State = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.State, x => x.Count, cancellationToken);
    }

    public async Task<decimal> GetTotalAmountByStateAsync(PromotionState state, string currency, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .Where(e => e.PromotionState == state && e.Currency == currency)
            .SumAsync(e => e.Amount, cancellationToken);
    }

    public async Task<bool> ExistsAsync(string koreId, CancellationToken cancellationToken = default)
    {
        return await _context.LedgerEntries
            .AnyAsync(e => e.KoreId == koreId, cancellationToken);
    }
}
