using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Interfaces;
using KoreNet.Approvals.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Approvals.Infrastructure.Repositories;

public sealed class ApprovalStepRepository : IApprovalStepRepository
{
    private readonly ApprovalsDbContext _db;
    public ApprovalStepRepository(ApprovalsDbContext db) => _db = db;

    public async Task<IReadOnlyList<ApprovalStep>> GetByApprovalIdAsync(Guid approvalId, CancellationToken ct = default)
        => await _db.ApprovalSteps.Where(x => x.ApprovalId == approvalId).OrderBy(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(ApprovalStep step, CancellationToken ct = default)
    {
        await _db.ApprovalSteps.AddAsync(step, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(ApprovalStep entity, CancellationToken ct = default)
    {
        _db.ApprovalSteps.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
