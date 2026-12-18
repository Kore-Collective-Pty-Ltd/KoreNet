using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Repositories;

public sealed class VerificationAuditRepository : IVerificationAuditRepository
{
    private readonly VerificationDbContext _db;
    public VerificationAuditRepository(VerificationDbContext db) => _db = db;

    public async Task AddAsync(VerificationAuditEntry entry, CancellationToken ct = default)
        => await _db.VerificationAuditEntries.AddAsync(entry, ct);

    public async Task AddRangeAsync(IEnumerable<VerificationAuditEntry> entries, CancellationToken ct = default)
        => await _db.VerificationAuditEntries.AddRangeAsync(entries, ct);

    public async Task<IReadOnlyList<VerificationAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.VerificationAuditEntries.Where(e => e.RunId == runId).OrderBy(e => e.CreatedAt).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
