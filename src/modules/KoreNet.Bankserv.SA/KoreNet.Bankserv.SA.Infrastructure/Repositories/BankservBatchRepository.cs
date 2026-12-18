using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Repositories;

public sealed class BankservBatchRepository : IBankservBatchRepository
{
    private readonly BankservDbContext _db;
    public BankservBatchRepository(BankservDbContext db) => _db = db;

    public async Task<BankservBatch?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.BankservBatches.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task AddAsync(BankservBatch batch, CancellationToken ct = default)
    {
        await _db.BankservBatches.AddAsync(batch, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BankservBatch entity, CancellationToken ct = default)
    {
        _db.BankservBatches.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
