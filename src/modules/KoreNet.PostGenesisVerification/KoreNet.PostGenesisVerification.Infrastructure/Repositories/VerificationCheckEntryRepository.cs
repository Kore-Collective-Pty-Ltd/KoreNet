using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Repositories;

public sealed class VerificationCheckEntryRepository : IVerificationCheckEntryRepository
{
    private readonly VerificationDbContext _db;
    public VerificationCheckEntryRepository(VerificationDbContext db) => _db = db;

    public async Task AddAsync(VerificationCheckEntry entry, CancellationToken ct = default)
        => await _db.VerificationCheckEntries.AddAsync(entry, ct);

    public async Task AddRangeAsync(IEnumerable<VerificationCheckEntry> entries, CancellationToken ct = default)
        => await _db.VerificationCheckEntries.AddRangeAsync(entries, ct);

    public async Task<IReadOnlyList<VerificationCheckEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.VerificationCheckEntries.Where(e => e.RunId == runId).OrderBy(e => e.Section).ThenBy(e => e.CheckName).ToListAsync(ct);

    public async Task<IReadOnlyList<VerificationCheckEntry>> GetBySectionAsync(Guid runId, VerificationSection section, CancellationToken ct = default)
        => await _db.VerificationCheckEntries.Where(e => e.RunId == runId && e.Section == section).OrderBy(e => e.CheckName).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
