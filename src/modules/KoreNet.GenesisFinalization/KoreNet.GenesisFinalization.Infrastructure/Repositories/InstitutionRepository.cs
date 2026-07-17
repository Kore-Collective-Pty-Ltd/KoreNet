using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class InstitutionRepository : IInstitutionRepository
{
    private readonly GenesisDbContext _db;
    public InstitutionRepository(GenesisDbContext db) => _db = db;

    public async Task<InstitutionRecord?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.InstitutionRecords.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task<InstitutionRecord?> GetByNameAsync(string name, CancellationToken ct = default)
        => await _db.InstitutionRecords.FirstOrDefaultAsync(r => r.InstitutionName == name, ct);

    public async Task AddAsync(InstitutionRecord record, CancellationToken ct = default)
        => await _db.InstitutionRecords.AddAsync(record, ct);

    public Task UpdateAsync(InstitutionRecord record, CancellationToken ct = default)
    {
        _db.InstitutionRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
