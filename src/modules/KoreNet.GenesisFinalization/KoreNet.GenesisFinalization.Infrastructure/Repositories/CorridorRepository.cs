using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class CorridorRepository : ICorridorRepository
{
    private readonly GenesisDbContext _db;
    public CorridorRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<CorridorRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.CorridorRecords.Where(c => c.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(CorridorRecord record, CancellationToken ct = default)
        => await _db.CorridorRecords.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<CorridorRecord> records, CancellationToken ct = default)
        => await _db.CorridorRecords.AddRangeAsync(records, ct);

    public Task UpdateAsync(CorridorRecord record, CancellationToken ct = default)
    {
        _db.CorridorRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
