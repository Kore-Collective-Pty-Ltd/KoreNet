using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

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

    public async Task<LedgerEntry?> GetEntryAsync(Guid entryId)
    {
        return await _context.LedgerEntries
            .Include(e => e.PromotionHistory)
            .FirstOrDefaultAsync(e => e.Id == entryId);
    }

    public async Task<LedgerEntry?> GetEntryByKoreIdAsync(string koreId)
    {
        return await _context.LedgerEntries
            .Include(e => e.PromotionHistory)
            .FirstOrDefaultAsync(e => e.KoreId == koreId);
    }

    public async Task<List<LedgerEntry>> GetEntriesByCorrelationIdAsync(string correlationId)
    {
        return await _context.LedgerEntries
            .Where(e => e.CorrelationId == correlationId)
            .OrderBy(e => e.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<List<LedgerEntry>> GetEntriesByStateAsync(PromotionState state, int limit = 100)
    {
        return await _context.LedgerEntries
            .Where(e => e.PromotionState == state)
            .OrderBy(e => e.CreatedAtUtc)
            .Take(limit)
            .ToListAsync();
    }

    public async Task<List<LedgerEntry>> GetEntriesByLayerAsync(LedgerLayer layer, int limit = 100)
    {
        return await _context.LedgerEntries
            .Where(e => e.Layer == layer)
            .OrderByDescending(e => e.SequenceNumber)
            .Take(limit)
            .ToListAsync();
    }

    public async Task<LedgerEntry> CreateEntryAsync(LedgerEntry entry)
    {
        entry.SequenceNumber = await GetNextSequenceNumberAsync(entry.Layer);
        _context.LedgerEntries.Add(entry);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created ledger entry {KoreId} in layer {Layer}", entry.KoreId, entry.Layer);
        return entry;
    }

    public async Task<LedgerEntry> UpdateEntryAsync(LedgerEntry entry)
    {
        entry.ModifiedAtUtc = DateTime.UtcNow;
        _context.LedgerEntries.Update(entry);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated ledger entry {KoreId}", entry.KoreId);
        return entry;
    }

    public async Task AddPromotionHistoryAsync(PromotionHistoryEntry historyEntry)
    {
        _context.PromotionHistory.Add(historyEntry);
        await _context.SaveChangesAsync();
    }

    public async Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId)
    {
        return await _context.PromotionHistory
            .Where(h => h.EntryId == entryId)
            .OrderBy(h => h.TimestampUtc)
            .ToListAsync();
    }

    public async Task<SigningMandate?> GetApplicableMandateAsync(LedgerEntry entry)
    {
        return await _context.SigningMandates
            .Where(m => m.IsActive)
            .Where(m => m.EffectiveFrom <= DateTime.UtcNow)
            .Where(m => !m.EffectiveTo.HasValue || m.EffectiveTo.Value > DateTime.UtcNow)
            .Where(m => !m.AmountThreshold.HasValue || m.AmountThreshold.Value <= entry.Amount)
            .OrderByDescending(m => m.AmountThreshold)
            .FirstOrDefaultAsync();
    }

    public async Task<long> GetNextSequenceNumberAsync(LedgerLayer layer)
    {
        var maxSequence = await _context.LedgerEntries
            .Where(e => e.Layer == layer)
            .MaxAsync(e => (long?)e.SequenceNumber) ?? 0;
        return maxSequence + 1;
    }
}
