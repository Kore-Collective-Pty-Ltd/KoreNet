using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Repositories;

public sealed class TransactionRepository : ITransactionRepository
{
    private readonly PaymentsSADbContext _context;

    public TransactionRepository(PaymentsSADbContext context)
    {
        _context = context;
    }

    public async Task<Transaction?> GetByIdAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Transactions
            .FirstOrDefaultAsync(t => t.Id == id, ct);
    }

    public async Task<Transaction?> GetByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        return await _context.Transactions
            .FirstOrDefaultAsync(t => t.KoreId == koreId, ct);
    }

    public async Task<Transaction?> GetByUetrAsync(string uetr, CancellationToken ct = default)
    {
        var normalized = NormalizeUetrInput(uetr);
        return await _context.Transactions
            .FirstOrDefaultAsync(t => t.Uetr == normalized, ct);
    }

    private static string NormalizeUetrInput(string uetr)
    {
        var cleaned = uetr.Replace("-", "");
        if (cleaned.Length == 32 && Guid.TryParse(cleaned, out var guid))
            return guid.ToString("D");
        return uetr;
    }

    public async Task<Transaction?> GetByUipAsync(string uip, CancellationToken ct = default)
    {
        return await _context.Transactions
            .FirstOrDefaultAsync(t => t.Uip == uip, ct);
    }

    public async Task<Transaction?> GetByExternalReferenceAsync(string externalReference, CancellationToken ct = default)
    {
        return await _context.Transactions
            .FirstOrDefaultAsync(t => t.ExternalReference == externalReference, ct);
    }

    public async Task<IReadOnlyList<Transaction>> GetByTenantAsync(Guid tenantId, int skip = 0, int take = 50, CancellationToken ct = default)
    {
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId)
            .OrderByDescending(t => t.CreatedAt)
            .Skip(skip)
            .Take(take)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> GetByVisibilityStateAsync(Guid tenantId, VisibilityState state, CancellationToken ct = default)
    {
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId && t.VisibilityState == state)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> GetByStatusAsync(Guid tenantId, TransactionStatus status, CancellationToken ct = default)
    {
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId && t.Status == status)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> GetPendingSettlementAsync(Guid tenantId, CancellationToken ct = default)
    {
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId &&
                        t.Status != TransactionStatus.Settled &&
                        t.Status != TransactionStatus.Completed &&
                        t.Status != TransactionStatus.Failed &&
                        t.Status != TransactionStatus.Cancelled)
            .OrderBy(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> SearchByBeneficiaryAsync(Guid tenantId, string beneficiary, CancellationToken ct = default)
    {
        var lower = beneficiary.ToLowerInvariant();
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId &&
                        t.CreditorAccountHolder != null &&
                        t.CreditorAccountHolder.ToLower().Contains(lower))
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> SearchByBeneficiaryAccountAsync(Guid tenantId, string accountNumber, CancellationToken ct = default)
    {
        return await _context.Transactions
            .Where(t => t.TenantId == tenantId &&
                        t.CreditorAccountNumber != null &&
                        t.CreditorAccountNumber == accountNumber)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Transaction>> GetAllAsync(CancellationToken ct = default)
    {
        return await _context.Transactions
            .OrderBy(t => t.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Guid>> GetAllIdsAsync(CancellationToken ct = default)
    {
        return await _context.Transactions
            .OrderBy(t => t.CreatedAt)
            .Select(t => t.Id)
            .ToListAsync(ct);
    }

    public async Task<Dictionary<string, int>> GetVisibilityStateCountsAsync(CancellationToken ct = default)
    {
        return (await _context.Transactions
            .GroupBy(t => t.VisibilityState)
            .Select(g => new { State = g.Key, Count = g.Count() })
            .ToListAsync(ct))
            .ToDictionary(x => x.State.ToString(), x => x.Count);
    }

    public async Task<Dictionary<string, int>> GetBeneficiaryCountsAsync(CancellationToken ct = default)
    {
        return await _context.Transactions
            .GroupBy(t => t.CreditorAccountHolder ?? "Unknown")
            .Select(g => new { Beneficiary = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Beneficiary, x => x.Count, ct);
    }

    public async Task<int> CountByTenantAsync(Guid tenantId, CancellationToken ct = default)
    {
        return await _context.Transactions
            .CountAsync(t => t.TenantId == tenantId, ct);
    }

    public async Task AddAsync(Transaction transaction, CancellationToken ct = default)
    {
        await _context.Transactions.AddAsync(transaction, ct);
    }

    public async Task<IReadOnlyList<Guid>> GetIdsForSweepAsync(
        DateTime? fromDate,
        DateTime? toDate,
        string? bankFilter,
        ClearingRail? railFilter,
        Guid? tenantFilter,
        VisibilityState? excludeState,
        CancellationToken ct = default)
    {
        var query = _context.Transactions.AsQueryable();

        if (tenantFilter.HasValue)
            query = query.Where(t => t.TenantId == tenantFilter.Value);

        if (fromDate.HasValue && toDate.HasValue)
        {
            query = query.Where(t =>
                (t.ValueDate >= fromDate.Value && t.ValueDate <= toDate.Value) ||
                (t.CreatedAt >= fromDate.Value && t.CreatedAt <= toDate.Value));
        }
        else if (fromDate.HasValue)
        {
            query = query.Where(t => t.ValueDate >= fromDate.Value || t.CreatedAt >= fromDate.Value);
        }
        else if (toDate.HasValue)
        {
            query = query.Where(t => t.ValueDate <= toDate.Value || t.CreatedAt <= toDate.Value);
        }

        if (!string.IsNullOrWhiteSpace(bankFilter))
            query = query.Where(t =>
                t.CreditorBankName == bankFilter || t.DebtorBankName == bankFilter);

        if (railFilter.HasValue)
            query = query.Where(t => t.ClearingRail == railFilter.Value);

        if (excludeState.HasValue)
            query = query.Where(t => t.VisibilityState != excludeState.Value);

        query = query.Where(t =>
            t.Status != TransactionStatus.Cancelled &&
            t.Status != TransactionStatus.Failed);

        return await query
            .OrderBy(t => t.CreatedAt)
            .Select(t => t.Id)
            .ToListAsync(ct);
    }

    public void Update(Transaction transaction)
    {
        _context.Transactions.Update(transaction);
    }

    public async Task<int> SaveChangesAsync(CancellationToken ct = default)
    {
        return await _context.SaveChangesAsync(ct);
    }
}

public sealed class ClearingConfirmationRepository : IClearingConfirmationRepository
{
    private readonly PaymentsSADbContext _context;

    public ClearingConfirmationRepository(PaymentsSADbContext context)
    {
        _context = context;
    }

    public async Task<ClearingConfirmation?> GetByIdAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ClearingConfirmations
            .FirstOrDefaultAsync(c => c.Id == id, ct);
    }

    public async Task<IReadOnlyList<ClearingConfirmation>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        return await _context.ClearingConfirmations
            .Where(c => c.TransactionId == transactionId)
            .OrderByDescending(c => c.ConfirmationTimestamp)
            .ToListAsync(ct);
    }

    public async Task AddAsync(ClearingConfirmation confirmation, CancellationToken ct = default)
    {
        await _context.ClearingConfirmations.AddAsync(confirmation, ct);
    }
}

public sealed class ComplianceEventRepository : IComplianceEventRepository
{
    private readonly PaymentsSADbContext _context;

    public ComplianceEventRepository(PaymentsSADbContext context)
    {
        _context = context;
    }

    public async Task<IReadOnlyList<ComplianceEvent>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        return await _context.ComplianceEvents
            .Where(c => c.TransactionId == transactionId)
            .OrderByDescending(c => c.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<bool> HasPassedAllChecksAsync(Guid transactionId, CancellationToken ct = default)
    {
        var events = await _context.ComplianceEvents
            .Where(c => c.TransactionId == transactionId)
            .ToListAsync(ct);

        if (events.Count == 0) return false;

        var hasFailures = events.Any(e =>
            e.Outcome == ComplianceOutcome.Failed &&
            !events.Any(o => o.EventType == ComplianceEventType.Approved && o.CreatedAt > e.CreatedAt));

        return !hasFailures;
    }

    public async Task AddAsync(ComplianceEvent complianceEvent, CancellationToken ct = default)
    {
        await _context.ComplianceEvents.AddAsync(complianceEvent, ct);
    }
}

public sealed class VisibilityStateLogRepository : IVisibilityStateLogRepository
{
    private readonly PaymentsSADbContext _context;

    public VisibilityStateLogRepository(PaymentsSADbContext context)
    {
        _context = context;
    }

    public async Task<IReadOnlyList<VisibilityStateLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        return await _context.VisibilityStateLogs
            .Where(l => l.TransactionId == transactionId)
            .OrderBy(l => l.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<VisibilityStateLog?> GetLatestAsync(Guid transactionId, CancellationToken ct = default)
    {
        return await _context.VisibilityStateLogs
            .Where(l => l.TransactionId == transactionId)
            .OrderByDescending(l => l.CreatedAt)
            .FirstOrDefaultAsync(ct);
    }

    public async Task AddAsync(VisibilityStateLog log, CancellationToken ct = default)
    {
        await _context.VisibilityStateLogs.AddAsync(log, ct);
    }
}
