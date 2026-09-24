using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;

namespace KoreNet.PostGenesisVerification.Core.Interfaces;

public interface IVerificationRunRepository
{
    Task AddAsync(VerificationRun run, CancellationToken ct = default);
    Task UpdateAsync(VerificationRun run, CancellationToken ct = default);
    Task<VerificationRun?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<VerificationRun?> GetLatestAsync(CancellationToken ct = default);
    Task<IReadOnlyList<VerificationRun>> GetAllAsync(int limit = 50, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVerificationSectionResultRepository
{
    Task AddAsync(VerificationSectionResult result, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VerificationSectionResult> results, CancellationToken ct = default);
    Task UpdateAsync(VerificationSectionResult result, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationSectionResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVerificationCheckEntryRepository
{
    Task AddAsync(VerificationCheckEntry entry, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VerificationCheckEntry> entries, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationCheckEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationCheckEntry>> GetBySectionAsync(Guid runId, VerificationSection section, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVerificationAuditRepository
{
    Task AddAsync(VerificationAuditEntry entry, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VerificationAuditEntry> entries, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVerificationReportRepository
{
    Task AddAsync(VerificationReport report, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VerificationReport> reports, CancellationToken ct = default);
    Task<VerificationReport?> GetByRunAndTypeAsync(Guid runId, string reportType, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
