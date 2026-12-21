using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Interfaces;
using KoreNet.Cases.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Cases.Infrastructure.Repositories;

public sealed class CaseEventRepository : ICaseEventRepository
{
    private readonly CasesDbContext _db;
    public CaseEventRepository(CasesDbContext db) => _db = db;

    public async Task<IReadOnlyList<CaseEvent>> GetByCaseIdAsync(Guid caseId, CancellationToken ct = default)
        => await _db.CaseEvents.Where(x => x.CaseId == caseId).OrderBy(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(CaseEvent evt, CancellationToken ct = default)
    {
        await _db.CaseEvents.AddAsync(evt, ct);
        await _db.SaveChangesAsync(ct);
    }
}
