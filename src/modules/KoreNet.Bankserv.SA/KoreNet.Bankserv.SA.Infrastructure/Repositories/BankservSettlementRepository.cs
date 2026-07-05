using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Repositories;

public sealed class BankservSettlementRepository : IBankservSettlementRepository
{
    private readonly BankservDbContext _db;
    public BankservSettlementRepository(BankservDbContext db) => _db = db;

    public async Task<BankservSettlementConfirmation?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.BankservSettlementConfirmations.FirstOrDefaultAsync(x => x.TransactionId == transactionId, ct);

    public async Task<IReadOnlyList<BankservSettlementConfirmation>> GetRecentAsync(int limit, CancellationToken ct = default)
        => await _db.BankservSettlementConfirmations.OrderByDescending(x => x.SettlementTimestamp).Take(limit).ToListAsync(ct);

    public async Task AddAsync(BankservSettlementConfirmation conf, CancellationToken ct = default)
    {
        await _db.BankservSettlementConfirmations.AddAsync(conf, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BankservSettlementConfirmation entity, CancellationToken ct = default)
    {
        _db.BankservSettlementConfirmations.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
