using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;
using KoreNet.Approvals.Core.Interfaces;
using KoreNet.Approvals.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Approvals.Infrastructure.Repositories;

public sealed class ApprovalRepository : IApprovalRepository
{
    private readonly ApprovalsDbContext _db;
    public ApprovalRepository(ApprovalsDbContext db) => _db = db;

    public async Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.Approvals.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default)
        => await _db.Approvals.Where(x => x.SubjectType == subjectType && x.SubjectId == subjectId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default)
        => await _db.Approvals.Where(x => x.Status == ApprovalStatus.Pending).OrderBy(x => x.CreatedAt).Take(limit).ToListAsync(ct);

    public async Task<IReadOnlyList<Approval>> GetQueueAsync(ApprovalStatus? status = null, int limit = 100, CancellationToken ct = default)
    {
        var query = _db.Approvals.AsQueryable();

        if (status.HasValue)
        {
            query = query.Where(x => x.Status == status.Value);
        }

        return await query
            .OrderByDescending(x => x.CreatedAt)
            .Take(limit)
            .ToListAsync(ct);
    }

    public async Task AddAsync(Approval approval, CancellationToken ct = default)
    {
        await _db.Approvals.AddAsync(approval, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(Approval entity, CancellationToken ct = default)
    {
        _db.Approvals.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
