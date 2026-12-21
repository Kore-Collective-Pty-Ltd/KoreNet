using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class ReadinessExceptionRepository : IReadinessExceptionRepository
{
    private readonly ReadinessDbContext _db;

    public ReadinessExceptionRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<ReadinessException>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessExceptions.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<IReadOnlyList<ReadinessException>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessExceptions.Where(r => r.RunId == runId && r.IsBlocker).ToListAsync(ct);

    public async Task AddAsync(ReadinessException exception, CancellationToken ct = default)
        => await _db.ReadinessExceptions.AddAsync(exception, ct);

    public async Task AddRangeAsync(IEnumerable<ReadinessException> exceptions, CancellationToken ct = default)
        => await _db.ReadinessExceptions.AddRangeAsync(exceptions, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
