using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class AccountRepository : IAccountRepository
{
    private readonly GenesisDbContext _db;
    public AccountRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<AccountRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.AccountRecords.Where(a => a.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(AccountRecord record, CancellationToken ct = default)
        => await _db.AccountRecords.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<AccountRecord> records, CancellationToken ct = default)
        => await _db.AccountRecords.AddRangeAsync(records, ct);

    public Task UpdateAsync(AccountRecord record, CancellationToken ct = default)
    {
        _db.AccountRecords.Update(record);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
