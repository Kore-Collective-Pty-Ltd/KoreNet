using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class PaymentRemediationTaskRepository : IPaymentRemediationTaskRepository
{
    private readonly GenesisDbContext _db;
    public PaymentRemediationTaskRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<PaymentRemediationTask>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.PaymentRemediationTasks.Where(t => t.RunId == runId).ToListAsync(ct);

    public async Task AddAsync(PaymentRemediationTask task, CancellationToken ct = default)
        => await _db.PaymentRemediationTasks.AddAsync(task, ct);

    public async Task AddRangeAsync(IEnumerable<PaymentRemediationTask> tasks, CancellationToken ct = default)
        => await _db.PaymentRemediationTasks.AddRangeAsync(tasks, ct);

    public Task UpdateAsync(PaymentRemediationTask task, CancellationToken ct = default)
    {
        _db.PaymentRemediationTasks.Update(task);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
