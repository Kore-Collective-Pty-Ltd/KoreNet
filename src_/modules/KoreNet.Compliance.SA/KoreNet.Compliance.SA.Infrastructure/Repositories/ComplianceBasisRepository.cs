using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Compliance.SA.Infrastructure.Repositories;

public sealed class ComplianceBasisRepository : IComplianceBasisRepository
{
    private readonly ComplianceDbContext _db;
    public ComplianceBasisRepository(ComplianceDbContext db) => _db = db;

    public async Task<ComplianceBasis?> GetByFlagIdAsync(Guid flagId, CancellationToken ct = default)
        => await _db.ComplianceBases.FirstOrDefaultAsync(x => x.FlagId == flagId, ct);

    public async Task AddAsync(ComplianceBasis basis, CancellationToken ct = default)
    {
        await _db.ComplianceBases.AddAsync(basis, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(ComplianceBasis entity, CancellationToken ct = default)
    {
        _db.ComplianceBases.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
