using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class DomainReadinessResultRepository : IDomainReadinessResultRepository
{
    private readonly ReadinessDbContext _db;

    public DomainReadinessResultRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<DomainReadinessResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.DomainReadinessResults.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<DomainReadinessResult?> GetByRunAndDomainAsync(Guid runId, ReadinessDomain domain, CancellationToken ct = default)
        => await _db.DomainReadinessResults.FirstOrDefaultAsync(r => r.RunId == runId && r.Domain == domain, ct);

    public async Task AddAsync(DomainReadinessResult result, CancellationToken ct = default)
        => await _db.DomainReadinessResults.AddAsync(result, ct);

    public async Task AddRangeAsync(IEnumerable<DomainReadinessResult> results, CancellationToken ct = default)
        => await _db.DomainReadinessResults.AddRangeAsync(results, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
