using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Interfaces;
using KoreNet.Cases.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Cases.Infrastructure.Repositories;

public sealed class EvidenceExportRepository : IEvidenceExportRepository
{
    private readonly CasesDbContext _db;
    public EvidenceExportRepository(CasesDbContext db) => _db = db;

    public async Task<IReadOnlyList<EvidenceExport>> GetByCaseIdAsync(Guid caseId, CancellationToken ct = default)
        => await _db.EvidenceExports.Where(x => x.CaseId == caseId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(EvidenceExport export, CancellationToken ct = default)
    {
        await _db.EvidenceExports.AddAsync(export, ct);
        await _db.SaveChangesAsync(ct);
    }
}
