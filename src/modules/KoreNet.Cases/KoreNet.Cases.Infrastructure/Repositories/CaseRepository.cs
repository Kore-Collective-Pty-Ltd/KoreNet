using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Enums;
using KoreNet.Cases.Core.Interfaces;
using KoreNet.Cases.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Cases.Infrastructure.Repositories;

public sealed class CaseRepository : ICaseRepository
{
    private readonly CasesDbContext _db;
    public CaseRepository(CasesDbContext db) => _db = db;

    public async Task<Case?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.Cases.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<IReadOnlyList<Case>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.Cases.Where(x => x.TransactionId == transactionId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task<IReadOnlyList<Case>> SearchAsync(CaseType? caseType, CaseStatus? status, CaseSeverity? severity, int limit = 100, int offset = 0, CancellationToken ct = default)
    {
        var query = _db.Cases.AsQueryable();
        if (caseType.HasValue) query = query.Where(x => x.CaseType == caseType.Value);
        if (status.HasValue) query = query.Where(x => x.Status == status.Value);
        if (severity.HasValue) query = query.Where(x => x.Severity == severity.Value);
        return await query.OrderByDescending(x => x.CreatedAt).Skip(offset).Take(limit).ToListAsync(ct);
    }

    public async Task<IReadOnlyList<Case>> GetAgedAsync(CaseType caseType, TimeSpan agedOver, int limit = 100, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow - agedOver;
        return await _db.Cases.Where(x => x.CaseType == caseType && x.Status != CaseStatus.Closed && x.Status != CaseStatus.Resolved && x.CreatedAt < cutoff)
            .OrderBy(x => x.CreatedAt).Take(limit).ToListAsync(ct);
    }

    public async Task AddAsync(Case c, CancellationToken ct = default)
    {
        await _db.Cases.AddAsync(c, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(Case entity, CancellationToken ct = default)
    {
        _db.Cases.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
