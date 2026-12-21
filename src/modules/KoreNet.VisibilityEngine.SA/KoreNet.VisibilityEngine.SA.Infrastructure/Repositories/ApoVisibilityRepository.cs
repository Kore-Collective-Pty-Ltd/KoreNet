using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Repositories;

public sealed class ApoVisibilityRepository : IApoVisibilityRepository
{
    private readonly VisibilityEngineDbContext _db;
    public ApoVisibilityRepository(VisibilityEngineDbContext db) => _db = db;

    public Task<ApoVisibility?> GetByUetrAsync(string uetr, CancellationToken ct = default)
        => _db.ApoVisibilities.IgnoreQueryFilters().FirstOrDefaultAsync(x => x.Uetr == uetr, ct);

    public Task<ApoVisibility?> GetByTransactionAsync(Guid transactionId, CancellationToken ct = default)
        => _db.ApoVisibilities.IgnoreQueryFilters().FirstOrDefaultAsync(x => x.TransactionId == transactionId, ct);

    public async Task<IReadOnlyList<ApoVisibility>> GetByStateAsync(ApoState state, int limit = 200, CancellationToken ct = default)
        => await _db.ApoVisibilities.IgnoreQueryFilters()
               .Where(x => x.State == state)
               .OrderByDescending(x => x.CreatedAt)
               .Take(limit).ToListAsync(ct);

    public async Task<IReadOnlyList<ApoVisibility>> GetStuckAsync(ApoState state, TimeSpan olderThan, int limit = 200, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow.Subtract(olderThan);
        return await _db.ApoVisibilities.IgnoreQueryFilters()
            .Where(x => x.State == state && x.CreatedAt < cutoff)
            .OrderBy(x => x.CreatedAt)
            .Take(limit).ToListAsync(ct);
    }

    public async Task AddAsync(ApoVisibility entity, CancellationToken ct = default)
        => await _db.ApoVisibilities.AddAsync(entity, ct);

    public Task UpdateAsync(ApoVisibility entity, CancellationToken ct = default)
    {
        _db.ApoVisibilities.Update(entity);
        return Task.CompletedTask;
    }

    public Task SaveChangesAsync(CancellationToken ct = default) => _db.SaveChangesAsync(ct);
}

public sealed class PasaNodeDeskCrossingRepository : IPasaNodeDeskCrossingRepository
{
    private readonly VisibilityEngineDbContext _db;
    public PasaNodeDeskCrossingRepository(VisibilityEngineDbContext db) => _db = db;

    public async Task AddAsync(PasaNodeDeskCrossing entity, CancellationToken ct = default)
        => await _db.PasaNodeDeskCrossings.AddAsync(entity, ct);

    public async Task<IReadOnlyList<PasaNodeDeskCrossing>> GetByUetrAsync(string uetr, CancellationToken ct = default)
        => await _db.PasaNodeDeskCrossings.IgnoreQueryFilters()
               .Where(x => x.Uetr == uetr)
               .OrderByDescending(x => x.CheckedAt)
               .ToListAsync(ct);

    public Task<PasaNodeDeskCrossing?> GetMostRecentAsync(string uetr, CancellationToken ct = default)
        => _db.PasaNodeDeskCrossings.IgnoreQueryFilters()
              .Where(x => x.Uetr == uetr)
              .OrderByDescending(x => x.CheckedAt)
              .FirstOrDefaultAsync(ct);

    public Task SaveChangesAsync(CancellationToken ct = default) => _db.SaveChangesAsync(ct);
}
