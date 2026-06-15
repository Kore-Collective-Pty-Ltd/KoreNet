using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Interfaces;
using KoreNet.Approvals.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Approvals.Infrastructure.Repositories;

public sealed class ApprovalAuditRepository : IApprovalAuditRepository
{
    private readonly ApprovalsDbContext _db;
    public ApprovalAuditRepository(ApprovalsDbContext db) => _db = db;

    public async Task<IReadOnlyList<ApprovalAudit>> GetByApprovalIdAsync(Guid approvalId, CancellationToken ct = default)
        => await _db.ApprovalAudits.Where(x => x.ApprovalId == approvalId).OrderBy(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(ApprovalAudit audit, CancellationToken ct = default)
    {
        await _db.ApprovalAudits.AddAsync(audit, ct);
        await _db.SaveChangesAsync(ct);
    }
}
