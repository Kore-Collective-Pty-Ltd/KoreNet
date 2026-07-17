using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// The composite governance engine that evaluates all banking and omega layers
/// and produces an authoritative GovernanceVerdict for every transaction.
/// </summary>
public interface ITransactionGovernanceEngine
{
    /// <summary>
    /// Evaluate a transaction context through all governance layers.
    /// </summary>
    Task<GovernanceVerdict> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default);
}
