using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Treasury.SA.Core.Enums;
using KoreNet.Treasury.SA.Core.Interfaces;
using KoreNet.Treasury.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Treasury.SA.Infrastructure.Repositories;

public sealed class LiquidityStateRepository : ILiquidityStateRepository
{
    private readonly TreasuryDbContext _db;
    public LiquidityStateRepository(TreasuryDbContext db) => _db = db;

    public async Task<LiquidityState?> GetByBankAndRailAsync(string bank, PasaRailType rail, CancellationToken ct = default)
        => await _db.LiquidityStates.FirstOrDefaultAsync(x => x.Bank == bank && x.Rail == rail, ct);

    public async Task<IReadOnlyList<LiquidityState>> GetAllAsync(CancellationToken ct = default)
        => await _db.LiquidityStates.OrderBy(x => x.Bank).ThenBy(x => x.Rail).ToListAsync(ct);

    public async Task AddAsync(LiquidityState state, CancellationToken ct = default)
    {
        await _db.LiquidityStates.AddAsync(state, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(LiquidityState entity, CancellationToken ct = default)
    {
        _db.LiquidityStates.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
