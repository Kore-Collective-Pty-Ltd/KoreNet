using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

public interface IReadinessRunRepository
{
    Task<ReadinessRun?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<ReadinessRun?> GetLatestAsync(CancellationToken ct = default);
    Task<IReadOnlyList<ReadinessRun>> GetAllAsync(int limit = 50, CancellationToken ct = default);
    Task AddAsync(ReadinessRun run, CancellationToken ct = default);
    Task UpdateAsync(ReadinessRun run, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IReadinessCheckResultRepository
{
    Task<IReadOnlyList<ReadinessCheckResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<ReadinessCheckResult>> GetByRunAndDomainAsync(Guid runId, ReadinessDomain domain, CancellationToken ct = default);
    Task<IReadOnlyList<ReadinessCheckResult>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task AddAsync(ReadinessCheckResult result, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<ReadinessCheckResult> results, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IDomainReadinessResultRepository
{
    Task<IReadOnlyList<DomainReadinessResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<DomainReadinessResult?> GetByRunAndDomainAsync(Guid runId, ReadinessDomain domain, CancellationToken ct = default);
    Task AddAsync(DomainReadinessResult result, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<DomainReadinessResult> results, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IReadinessAuditRepository
{
    Task<IReadOnlyList<ReadinessAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<ReadinessAuditEntry>> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default);
    Task AddAsync(ReadinessAuditEntry entry, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<ReadinessAuditEntry> entries, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IRemediationRecordRepository
{
    Task<IReadOnlyList<RemediationRecord>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<RemediationRecord>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<RemediationRecord>> GetUnresolvedAsync(CancellationToken ct = default);
    Task<RemediationRecord?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task AddAsync(RemediationRecord record, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<RemediationRecord> records, CancellationToken ct = default);
    Task UpdateAsync(RemediationRecord record, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IReadinessExceptionRepository
{
    Task<IReadOnlyList<ReadinessException>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<ReadinessException>> GetBlockersByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task AddAsync(ReadinessException exception, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<ReadinessException> exceptions, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IReadinessReportRepository
{
    Task<IReadOnlyList<ReadinessReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<ReadinessReport?> GetByRunAndTypeAsync(Guid runId, ReadinessReportType reportType, CancellationToken ct = default);
    Task AddAsync(ReadinessReport report, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<ReadinessReport> reports, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
