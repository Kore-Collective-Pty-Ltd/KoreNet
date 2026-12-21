using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class SignatoryRepository : ISignatoryRepository
{
    private readonly GenesisDbContext _db;
    public SignatoryRepository(GenesisDbContext db) => _db = db;

    public async Task<SignatoryRecord?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.SignatoryRecords.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task<SignatoryRecord?> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.SignatoryRecords.FirstOrDefaultAsync(r => r.InstitutionId == institutionId, ct);

    public async Task AddAsync(SignatoryRecord record, CancellationToken ct = default)
        => await _db.SignatoryRecords.AddAsync(record, ct);

    public Task UpdateAsync(SignatoryRecord record, CancellationToken ct = default)
    {
        _db.SignatoryRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
