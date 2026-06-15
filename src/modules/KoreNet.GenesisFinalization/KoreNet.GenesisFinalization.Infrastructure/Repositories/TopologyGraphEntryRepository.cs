using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class TopologyGraphEntryRepository : ITopologyGraphEntryRepository
{
    private readonly GenesisDbContext _db;
    public TopologyGraphEntryRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<TopologyGraphEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.TopologyGraphEntries.Where(e => e.RunId == runId).ToListAsync(ct);

    public async Task AddAsync(TopologyGraphEntry entry, CancellationToken ct = default)
        => await _db.TopologyGraphEntries.AddAsync(entry, ct);

    public async Task AddRangeAsync(IEnumerable<TopologyGraphEntry> entries, CancellationToken ct = default)
        => await _db.TopologyGraphEntries.AddRangeAsync(entries, ct);

    public async Task<IReadOnlyList<TopologyGraphEntry>> GetByGraphTypeAsync(Guid runId, TopologyGraphType graphType, CancellationToken ct = default)
        => await _db.TopologyGraphEntries.Where(e => e.RunId == runId && e.GraphType == graphType).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
