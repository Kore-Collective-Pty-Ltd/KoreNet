using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class RemediationRecordRepository : IRemediationRecordRepository
{
    private readonly ReadinessDbContext _db;

    public RemediationRecordRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<RemediationRecord>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.RemediationRecords.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<IReadOnlyList<RemediationRecord>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.RemediationRecords.Where(r => r.RunId == runId && r.BlockerFlag).ToListAsync(ct);

    public async Task<IReadOnlyList<RemediationRecord>> GetUnresolvedAsync(CancellationToken ct = default)
        => await _db.RemediationRecords.Where(r => !r.IsResolved).OrderByDescending(r => r.CreatedAt).ToListAsync(ct);

    public async Task<RemediationRecord?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.RemediationRecords.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task AddAsync(RemediationRecord record, CancellationToken ct = default)
        => await _db.RemediationRecords.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<RemediationRecord> records, CancellationToken ct = default)
        => await _db.RemediationRecords.AddRangeAsync(records, ct);

    public Task UpdateAsync(RemediationRecord record, CancellationToken ct = default)
    {
        _db.RemediationRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
