using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class GenesisReportRepository : IGenesisReportRepository
{
    private readonly GenesisDbContext _db;
    public GenesisReportRepository(GenesisDbContext db) => _db = db;

    public async Task<GenesisReport?> GetByRunAndTypeAsync(Guid runId, string reportType, CancellationToken ct = default)
        => await _db.GenesisReports.FirstOrDefaultAsync(r => r.RunId == runId && r.ReportType == reportType, ct);

    public async Task<IReadOnlyList<GenesisReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.GenesisReports.Where(r => r.RunId == runId).OrderByDescending(r => r.GeneratedAt).ToListAsync(ct);

    public async Task AddAsync(GenesisReport report, CancellationToken ct = default)
        => await _db.GenesisReports.AddAsync(report, ct);

    public async Task AddRangeAsync(IEnumerable<GenesisReport> reports, CancellationToken ct = default)
        => await _db.GenesisReports.AddRangeAsync(reports, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
