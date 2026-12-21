using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Compliance.SA.Infrastructure.Repositories;

public sealed class ComplianceFlagRepository : IComplianceFlagRepository
{
    private readonly ComplianceDbContext _db;
    public ComplianceFlagRepository(ComplianceDbContext db) => _db = db;

    public async Task<ComplianceFlag?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.ComplianceFlags.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<ComplianceFlag?> GetActiveByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.ComplianceFlags.FirstOrDefaultAsync(x => x.TransactionId == transactionId && x.Status == ComplianceFlagStatus.Active, ct);

    public async Task<IReadOnlyList<ComplianceFlag>> GetByStatusAsync(ComplianceFlagStatus status, int limit = 100, CancellationToken ct = default)
        => await _db.ComplianceFlags.Where(x => x.Status == status).OrderByDescending(x => x.CreatedAt).Take(limit).ToListAsync(ct);

    public async Task<IReadOnlyList<ComplianceFlag>> SearchAsync(ComplianceFlagType? flagType, ComplianceFlagStatus? status, int limit = 100, CancellationToken ct = default)
    {
        var query = _db.ComplianceFlags.AsQueryable();
        if (flagType.HasValue) query = query.Where(x => x.FlagType == flagType.Value);
        if (status.HasValue) query = query.Where(x => x.Status == status.Value);
        return await query.OrderByDescending(x => x.CreatedAt).Take(limit).ToListAsync(ct);
    }

    public async Task AddAsync(ComplianceFlag flag, CancellationToken ct = default)
    {
        await _db.ComplianceFlags.AddAsync(flag, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(ComplianceFlag entity, CancellationToken ct = default)
    {
        _db.ComplianceFlags.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
