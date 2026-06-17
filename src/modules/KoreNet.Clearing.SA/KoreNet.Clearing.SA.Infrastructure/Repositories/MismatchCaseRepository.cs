using KoreNet.Clearing.SA.Core.Entities;
using KoreNet.Clearing.SA.Core.Interfaces;
using KoreNet.Clearing.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Clearing.SA.Infrastructure.Repositories;

public sealed class MismatchCaseRepository : IMismatchCaseRepository
{
    private readonly ClearingDbContext _db;
    public MismatchCaseRepository(ClearingDbContext db) => _db = db;

    public async Task<MismatchCase?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.MismatchCases.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<MismatchCase?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.MismatchCases.FirstOrDefaultAsync(x => x.TransactionId == transactionId && !x.IsResolved, ct);

    public async Task<IReadOnlyList<MismatchCase>> GetUnresolvedAsync(int limit = 100, CancellationToken ct = default)
        => await _db.MismatchCases.Where(x => !x.IsResolved).OrderByDescending(x => x.CreatedAt).Take(limit).ToListAsync(ct);

    public async Task AddAsync(MismatchCase mc, CancellationToken ct = default)
    {
        await _db.MismatchCases.AddAsync(mc, ct);
        await _db.SaveChangesAsync(ct);
    }
}
