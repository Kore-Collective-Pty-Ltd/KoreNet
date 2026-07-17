using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class LiquidityRouteRepository : ILiquidityRouteRepository
{
    private readonly GenesisDbContext _db;
    public LiquidityRouteRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<LiquidityRoute>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.LiquidityRoutes.Where(r => r.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(LiquidityRoute record, CancellationToken ct = default)
        => await _db.LiquidityRoutes.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<LiquidityRoute> records, CancellationToken ct = default)
        => await _db.LiquidityRoutes.AddRangeAsync(records, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
