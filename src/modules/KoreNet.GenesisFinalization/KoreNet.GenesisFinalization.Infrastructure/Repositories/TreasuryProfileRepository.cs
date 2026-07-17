using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class TreasuryProfileRepository : ITreasuryProfileRepository
{
    private readonly GenesisDbContext _db;
    public TreasuryProfileRepository(GenesisDbContext db) => _db = db;

    public async Task<TreasuryProfile?> GetRootByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.TreasuryProfiles.FirstOrDefaultAsync(t => t.InstitutionId == institutionId && t.IsRoot, ct);

    public async Task<IReadOnlyList<TreasuryProfile>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
        => await _db.TreasuryProfiles.Where(t => t.InstitutionId == institutionId).ToListAsync(ct);

    public async Task AddAsync(TreasuryProfile profile, CancellationToken ct = default)
        => await _db.TreasuryProfiles.AddAsync(profile, ct);

    public async Task AddRangeAsync(IEnumerable<TreasuryProfile> profiles, CancellationToken ct = default)
        => await _db.TreasuryProfiles.AddRangeAsync(profiles, ct);

    public Task UpdateAsync(TreasuryProfile profile, CancellationToken ct = default)
    {
        _db.TreasuryProfiles.Update(profile);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
