using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Repositories;

public sealed class ReadinessAuditRepository : IReadinessAuditRepository
{
    private readonly ReadinessDbContext _db;

    public ReadinessAuditRepository(ReadinessDbContext db) => _db = db;

    public async Task<IReadOnlyList<ReadinessAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.ReadinessAuditEntries.Where(r => r.RunId == runId).ToListAsync(ct);

    public async Task<IReadOnlyList<ReadinessAuditEntry>> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        => await _db.ReadinessAuditEntries.Where(r => r.CorrelationId == correlationId).ToListAsync(ct);

    public async Task AddAsync(ReadinessAuditEntry entry, CancellationToken ct = default)
        => await _db.ReadinessAuditEntries.AddAsync(entry, ct);

    public async Task AddRangeAsync(IEnumerable<ReadinessAuditEntry> entries, CancellationToken ct = default)
        => await _db.ReadinessAuditEntries.AddRangeAsync(entries, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
