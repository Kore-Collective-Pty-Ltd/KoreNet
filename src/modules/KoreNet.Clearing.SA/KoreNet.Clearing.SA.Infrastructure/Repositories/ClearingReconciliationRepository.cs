using KoreNet.Clearing.SA.Core.Entities;
using KoreNet.Clearing.SA.Core.Interfaces;
using KoreNet.Clearing.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Clearing.SA.Infrastructure.Repositories;

public sealed class ClearingReconciliationRepository : IClearingReconciliationRepository
{
    private readonly ClearingDbContext _db;
    public ClearingReconciliationRepository(ClearingDbContext db) => _db = db;

    public async Task<IReadOnlyList<ClearingReconciliationLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.ClearingReconciliationLogs.Where(x => x.TransactionId == transactionId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(ClearingReconciliationLog log, CancellationToken ct = default)
    {
        await _db.ClearingReconciliationLogs.AddAsync(log, ct);
        await _db.SaveChangesAsync(ct);
    }
}
