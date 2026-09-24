using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class GenesisSectionResultRepository : IGenesisSectionResultRepository
{
    private readonly GenesisDbContext _db;
    public GenesisSectionResultRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<GenesisSectionResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.GenesisSectionResults.Where(r => r.RunId == runId).OrderBy(r => r.Section).ToListAsync(ct);

    public async Task AddAsync(GenesisSectionResult result, CancellationToken ct = default)
        => await _db.GenesisSectionResults.AddAsync(result, ct);

    public async Task AddRangeAsync(IEnumerable<GenesisSectionResult> results, CancellationToken ct = default)
        => await _db.GenesisSectionResults.AddRangeAsync(results, ct);

    public Task UpdateAsync(GenesisSectionResult result, CancellationToken ct = default)
    {
        _db.GenesisSectionResults.Update(result);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
