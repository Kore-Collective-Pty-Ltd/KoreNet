using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Repositories;

public sealed class BankservItemRepository : IBankservItemRepository
{
    private readonly BankservDbContext _db;
    public BankservItemRepository(BankservDbContext db) => _db = db;

    public async Task<BankservItem?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.BankservItems.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<BankservItem?> GetByMatchKeyAsync(string matchKey, CancellationToken ct = default)
        => await _db.BankservItems.FirstOrDefaultAsync(x => x.TxnMatchKey == matchKey, ct);

    public async Task AddAsync(BankservItem item, CancellationToken ct = default)
    {
        await _db.BankservItems.AddAsync(item, ct);
        await _db.SaveChangesAsync(ct);
    }

    public async Task AddRangeAsync(IEnumerable<BankservItem> items, CancellationToken ct = default)
    {
        await _db.BankservItems.AddRangeAsync(items, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BankservItem entity, CancellationToken ct = default)
    {
        _db.BankservItems.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
