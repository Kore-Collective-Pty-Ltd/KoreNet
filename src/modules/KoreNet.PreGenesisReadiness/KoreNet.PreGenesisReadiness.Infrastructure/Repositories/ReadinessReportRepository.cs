using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class ReadinessReportRepository : IReadinessReportRepository
{
    private readonly ReadinessDbContext _db;

    public ReadinessReportRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<ReadinessReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessReports.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<ReadinessReport?> GetByRunAndTypeAsync(Guid runId, ReadinessReportType reportType, CancellationToken ct = default)
        => await _db.ReadinessReports.FirstOrDefaultAsync(r => r.RunId == runId && r.ReportType == reportType, ct);

    public async Task AddAsync(ReadinessReport report, CancellationToken ct = default)
        => await _db.ReadinessReports.AddAsync(report, ct);

    public async Task AddRangeAsync(IEnumerable<ReadinessReport> reports, CancellationToken ct = default)
        => await _db.ReadinessReports.AddRangeAsync(reports, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
