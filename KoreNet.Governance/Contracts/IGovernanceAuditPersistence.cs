using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// Persists governance audit records to PostgreSQL.
/// </summary>
public interface IGovernanceAuditPersistence
{
    /// <summary>Persist a governance audit record.</summary>
    Task PersistAuditRecordAsync(GovernanceAuditRecord record, CancellationToken cancellationToken = default);

    /// <summary>Retrieve audit records for a transaction.</summary>
    Task<IReadOnlyList<GovernanceAuditRecord>> GetByTransactionIdAsync(string transactionId, CancellationToken cancellationToken = default);

    /// <summary>Retrieve an audit record by evaluation ID.</summary>
    Task<GovernanceAuditRecord?> GetByEvaluationIdAsync(string evaluationId, CancellationToken cancellationToken = default);

    /// <summary>Retrieve recent audit records for dashboard display.</summary>
    Task<IReadOnlyList<GovernanceAuditRecord>> GetRecentAsync(int count = 100, CancellationToken cancellationToken = default);
}
