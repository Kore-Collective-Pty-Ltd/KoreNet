using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Repositories;

public sealed class BankservFileRepository : IBankservFileRepository
{
    private readonly BankservDbContext _db;
    public BankservFileRepository(BankservDbContext db) => _db = db;

    public async Task<BankservFile?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.BankservFiles.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<BankservFile?> GetByChecksumAsync(string checksum, CancellationToken ct = default)
        => await _db.BankservFiles.FirstOrDefaultAsync(x => x.Checksum == checksum, ct);

    public async Task AddAsync(BankservFile file, CancellationToken ct = default)
    {
        await _db.BankservFiles.AddAsync(file, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BankservFile entity, CancellationToken ct = default)
    {
        _db.BankservFiles.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
