using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class ReadinessRunRepository : IReadinessRunRepository
{
    private readonly ReadinessDbContext _db;

    public ReadinessRunRepository(ReadinessDbContext db) => _db = db;

    public async Task<ReadinessRun?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.ReadinessRuns.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task<ReadinessRun?> GetLatestAsync(CancellationToken ct = default)
        => await _db.ReadinessRuns.OrderByDescending(r => r.StartedAt).FirstOrDefaultAsync(ct);

    public async Task<IReadOnlyList<ReadinessRun>> GetAllAsync(int limit = 50, CancellationToken ct = default)
        => await _db.ReadinessRuns.OrderByDescending(r => r.StartedAt).Take(limit).ToListAsync(ct);

    public async Task AddAsync(ReadinessRun run, CancellationToken ct = default)
        => await _db.ReadinessRuns.AddAsync(run, ct);

    public Task UpdateAsync(ReadinessRun run, CancellationToken ct = default)
    {
        _db.ReadinessRuns.Update(run);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
