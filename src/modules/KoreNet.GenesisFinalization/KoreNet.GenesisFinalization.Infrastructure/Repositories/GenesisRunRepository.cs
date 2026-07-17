using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class GenesisRunRepository : IGenesisRunRepository
{
    private readonly GenesisDbContext _db;
    public GenesisRunRepository(GenesisDbContext db) => _db = db;

    public async Task<GenesisRun?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.GenesisRuns.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task<GenesisRun?> GetLatestAsync(CancellationToken ct = default)
        => await _db.GenesisRuns.OrderByDescending(r => r.StartedAt).FirstOrDefaultAsync(ct);

    public async Task<IReadOnlyList<GenesisRun>> GetAllAsync(int limit = 50, CancellationToken ct = default)
        => await _db.GenesisRuns.OrderByDescending(r => r.StartedAt).Take(limit).ToListAsync(ct);

    public async Task AddAsync(GenesisRun run, CancellationToken ct = default)
        => await _db.GenesisRuns.AddAsync(run, ct);

    public Task UpdateAsync(GenesisRun run, CancellationToken ct = default)
    {
        _db.GenesisRuns.Update(run);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
