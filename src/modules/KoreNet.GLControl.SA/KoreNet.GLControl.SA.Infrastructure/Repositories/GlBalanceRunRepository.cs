using KoreNet.GLControl.SA.Core.Entities;
using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GLControl.SA.Infrastructure.Repositories;

public sealed class GlBalanceRunRepository : IGlBalanceRunRepository
{
    private readonly GLControlDbContext _db;
    public GlBalanceRunRepository(GLControlDbContext db) => _db = db;

    public async Task<GlBalanceRun?> GetLatestAsync(CancellationToken ct = default)
        => await _db.GlBalanceRuns.OrderByDescending(x => x.CreatedAt).FirstOrDefaultAsync(ct);

    public async Task AddAsync(GlBalanceRun run, CancellationToken ct = default)
    {
        await _db.GlBalanceRuns.AddAsync(run, ct);
        await _db.SaveChangesAsync(ct);
    }
}
