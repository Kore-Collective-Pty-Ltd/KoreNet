using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Repositories;

public sealed class VerificationRunRepository : IVerificationRunRepository
{
    private readonly VerificationDbContext _db;
    public VerificationRunRepository(VerificationDbContext db) => _db = db;

    public async Task AddAsync(VerificationRun run, CancellationToken ct = default)
        => await _db.VerificationRuns.AddAsync(run, ct);

    public Task UpdateAsync(VerificationRun run, CancellationToken ct = default)
    {
        _db.VerificationRuns.Update(run);
        return Task.CompletedTask;
    }

    public async Task<VerificationRun?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.VerificationRuns.FirstOrDefaultAsync(r => r.Id == id, ct);

    public async Task<VerificationRun?> GetLatestAsync(CancellationToken ct = default)
        => await _db.VerificationRuns.OrderByDescending(r => r.StartedAt).FirstOrDefaultAsync(ct);

    public async Task<IReadOnlyList<VerificationRun>> GetAllAsync(int limit = 50, CancellationToken ct = default)
        => await _db.VerificationRuns.OrderByDescending(r => r.StartedAt).Take(limit).ToListAsync(ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
