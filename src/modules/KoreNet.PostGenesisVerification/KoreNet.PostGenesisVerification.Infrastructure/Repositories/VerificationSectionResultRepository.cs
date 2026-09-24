using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Repositories;

public sealed class VerificationSectionResultRepository : IVerificationSectionResultRepository
{
    private readonly VerificationDbContext _db;
    public VerificationSectionResultRepository(VerificationDbContext db) => _db = db;

    public async Task AddAsync(VerificationSectionResult result, CancellationToken ct = default)
        => await _db.VerificationSectionResults.AddAsync(result, ct);

    public async Task AddRangeAsync(IEnumerable<VerificationSectionResult> results, CancellationToken ct = default)
        => await _db.VerificationSectionResults.AddRangeAsync(results, ct);

    public Task UpdateAsync(VerificationSectionResult result, CancellationToken ct = default)
    {
        _db.VerificationSectionResults.Update(result);
        return Task.CompletedTask;
    }

    public async Task<IReadOnlyList<VerificationSectionResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.VerificationSectionResults.Where(r => r.RunId == runId).OrderBy(r => r.Section).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
