using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class ToggleRepository : IToggleRepository
{
    private readonly GenesisDbContext _db;
    public ToggleRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<ToggleRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.ToggleRecords.Where(t => t.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(ToggleRecord record, CancellationToken ct = default)
        => await _db.ToggleRecords.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<ToggleRecord> records, CancellationToken ct = default)
        => await _db.ToggleRecords.AddRangeAsync(records, ct);

    public Task UpdateAsync(ToggleRecord record, CancellationToken ct = default)
    {
        _db.ToggleRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
