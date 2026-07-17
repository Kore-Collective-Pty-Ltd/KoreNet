using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class GenesisAuditRepository : IGenesisAuditRepository
{
    private readonly GenesisDbContext _db;
    public GenesisAuditRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<GenesisAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.GenesisAuditEntries.Where(a => a.RunId == runId).OrderBy(a => a.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(GenesisAuditEntry entry, CancellationToken ct = default)
        => await _db.GenesisAuditEntries.AddAsync(entry, ct);

    public async Task AddRangeAsync(IEnumerable<GenesisAuditEntry> entries, CancellationToken ct = default)
        => await _db.GenesisAuditEntries.AddRangeAsync(entries, ct);

    public async Task<IReadOnlyList<GenesisAuditEntry>> GetBySectionAsync(Guid runId, GenesisSection section, CancellationToken ct = default)
        => await _db.GenesisAuditEntries.Where(a => a.RunId == runId && a.Section == section).OrderBy(a => a.CreatedAt).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
