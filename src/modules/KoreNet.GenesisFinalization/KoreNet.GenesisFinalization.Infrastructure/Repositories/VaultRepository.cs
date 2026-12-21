using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class VaultRepository : IVaultRepository
{
    private readonly GenesisDbContext _db;
    public VaultRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<VaultRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.VaultRecords.Where(v => v.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(VaultRecord record, CancellationToken ct = default)
        => await _db.VaultRecords.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<VaultRecord> records, CancellationToken ct = default)
        => await _db.VaultRecords.AddRangeAsync(records, ct);

    public Task UpdateAsync(VaultRecord record, CancellationToken ct = default)
    {
        _db.VaultRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
