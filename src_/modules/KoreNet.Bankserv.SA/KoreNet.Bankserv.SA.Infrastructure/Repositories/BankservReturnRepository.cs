using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Repositories;

public sealed class BankservReturnRepository : IBankservReturnRepository
{
    private readonly BankservDbContext _db;
    public BankservReturnRepository(BankservDbContext db) => _db = db;

    public async Task<BankservReturn?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.BankservReturns.FirstOrDefaultAsync(x => x.TransactionId == transactionId, ct);

    public async Task<IReadOnlyList<BankservReturn>> GetByItemIdAsync(Guid itemId, CancellationToken ct = default)
        => await _db.BankservReturns.Where(x => x.ItemId == itemId).ToListAsync(ct);

    public async Task AddAsync(BankservReturn ret, CancellationToken ct = default)
    {
        await _db.BankservReturns.AddAsync(ret, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BankservReturn entity, CancellationToken ct = default)
    {
        _db.BankservReturns.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
