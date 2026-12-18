using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class LedgerMergeJobRepository : ILedgerMergeJobRepository
{
    private readonly GenesisDbContext _db;
    public LedgerMergeJobRepository(GenesisDbContext db) => _db = db;

    public async Task<LedgerMergeJob?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.LedgerMergeJobs.FirstOrDefaultAsync(j => j.Id == id, ct);

    public async Task<LedgerMergeJob?> GetByLedgerTypeAsync(Guid runId, LedgerType ledgerType, CancellationToken ct = default)
        => await _db.LedgerMergeJobs.FirstOrDefaultAsync(j => j.RunId == runId && j.LedgerType == ledgerType, ct);

    public async Task<IReadOnlyList<LedgerMergeJob>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.LedgerMergeJobs.Where(j => j.RunId == runId).ToListAsync(ct);

    public async Task AddAsync(LedgerMergeJob job, CancellationToken ct = default)
        => await _db.LedgerMergeJobs.AddAsync(job, ct);

    public async Task AddRangeAsync(IEnumerable<LedgerMergeJob> jobs, CancellationToken ct = default)
        => await _db.LedgerMergeJobs.AddRangeAsync(jobs, ct);

    public Task UpdateAsync(LedgerMergeJob job, CancellationToken ct = default)
    {
        _db.LedgerMergeJobs.Update(job);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
