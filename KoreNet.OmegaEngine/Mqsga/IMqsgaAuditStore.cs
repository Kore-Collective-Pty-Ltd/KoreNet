using System.Collections.Concurrent;

namespace KoreNet.OmegaEngine.Mqsga;

/// <summary>
/// Store for sealed MQSGA audit reports. Reports are append-only and
/// immutable — the harmonic seal commits to content, so a stored report is
/// the audit record itself; there is no update path.
/// </summary>
public interface IMqsgaAuditStore
{
    /// <summary>e.g. "mssql:omega_mqsga" or "memory-session".</summary>
    string PersistenceMode { get; }

    Task<MqsgaAuditReport?> GetAsync(string auditId, CancellationToken cancellationToken = default);

    /// <summary>All reports, newest first.</summary>
    Task<IReadOnlyList<MqsgaAuditReport>> GetAllAsync(CancellationToken cancellationToken = default);

    /// <summary>All reports for a subject, oldest first.</summary>
    Task<IReadOnlyList<MqsgaAuditReport>> GetBySubjectAsync(string subjectId, CancellationToken cancellationToken = default);

    /// <summary>Persists a sealed report. Duplicate audit ids are refused — an audit record is written once.</summary>
    Task SaveAsync(MqsgaAuditReport report, CancellationToken cancellationToken = default);
}

/// <summary>
/// Process-lifetime audit store for development and tests. Honest about its
/// mode — nothing written here survives a restart.
/// </summary>
public sealed class InMemoryMqsgaAuditStore : IMqsgaAuditStore
{
    private readonly ConcurrentDictionary<string, MqsgaAuditReport> _reports =
        new(StringComparer.Ordinal);

    public string PersistenceMode => "memory-session";

    public Task<MqsgaAuditReport?> GetAsync(string auditId, CancellationToken cancellationToken = default) =>
        Task.FromResult(_reports.TryGetValue(auditId, out var r) ? r : null);

    public Task<IReadOnlyList<MqsgaAuditReport>> GetAllAsync(CancellationToken cancellationToken = default) =>
        Task.FromResult<IReadOnlyList<MqsgaAuditReport>>(
            _reports.Values.OrderByDescending(r => r.CompletedAt).ToList());

    public Task<IReadOnlyList<MqsgaAuditReport>> GetBySubjectAsync(
        string subjectId, CancellationToken cancellationToken = default) =>
        Task.FromResult<IReadOnlyList<MqsgaAuditReport>>(
            _reports.Values.Where(r => r.SubjectId == subjectId)
                .OrderBy(r => r.CompletedAt).ToList());

    public Task SaveAsync(MqsgaAuditReport report, CancellationToken cancellationToken = default)
    {
        if (!_reports.TryAdd(report.AuditId, report))
            throw new InvalidOperationException($"audit '{report.AuditId}' is already recorded — audits are immutable");
        return Task.CompletedTask;
    }
}
