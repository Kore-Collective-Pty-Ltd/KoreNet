using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Repositories;

public sealed class VerificationReportRepository : IVerificationReportRepository
{
    private readonly VerificationDbContext _db;
    public VerificationReportRepository(VerificationDbContext db) => _db = db;

    public async Task AddAsync(VerificationReport report, CancellationToken ct = default)
        => await _db.VerificationReports.AddAsync(report, ct);

    public async Task AddRangeAsync(IEnumerable<VerificationReport> reports, CancellationToken ct = default)
        => await _db.VerificationReports.AddRangeAsync(reports, ct);

    public async Task<VerificationReport?> GetByRunAndTypeAsync(Guid runId, string reportType, CancellationToken ct = default)
        => await _db.VerificationReports.FirstOrDefaultAsync(r => r.RunId == runId && r.ReportType == reportType, ct);

    public async Task<IReadOnlyList<VerificationReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.VerificationReports.Where(r => r.RunId == runId).OrderBy(r => r.GeneratedAt).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
