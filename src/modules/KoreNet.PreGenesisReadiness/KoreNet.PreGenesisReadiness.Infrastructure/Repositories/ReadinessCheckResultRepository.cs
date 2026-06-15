using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class ReadinessCheckResultRepository : IReadinessCheckResultRepository
{
    private readonly ReadinessDbContext _db;

    public ReadinessCheckResultRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<ReadinessCheckResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessCheckResults.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<IReadOnlyList<ReadinessCheckResult>> GetByRunAndDomainAsync(Guid runId, ReadinessDomain domain, CancellationToken ct = default)
        => await _db.ReadinessCheckResults.Where(r => r.RunId == runId && r.Domain == domain).ToListAsync(ct);

    public async Task<IReadOnlyList<ReadinessCheckResult>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessCheckResults.Where(r => r.RunId == runId && r.IsGenesisBlocker && (r.Status == CheckStatus.Failed || r.Status == CheckStatus.Error)).ToListAsync(ct);

    public async Task AddAsync(ReadinessCheckResult result, CancellationToken ct = default)
        => await _db.ReadinessCheckResults.AddAsync(result, ct);

    public async Task AddRangeAsync(IEnumerable<ReadinessCheckResult> results, CancellationToken ct = default)
        => await _db.ReadinessCheckResults.AddRangeAsync(results, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
