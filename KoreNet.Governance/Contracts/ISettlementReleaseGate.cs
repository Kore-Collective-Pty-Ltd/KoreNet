using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// Settlement release gate that revalidates governance before any irreversible operation
/// (bank dispatch, blockchain broadcast, vault release, treasury transfer, etc.).
/// </summary>
public interface ISettlementReleaseGate
{
    /// <summary>
    /// Revalidate governance for a transaction before releasing for irreversible execution.
    /// </summary>
    Task<GovernanceVerdict> RevalidateBeforeReleaseAsync(TransactionContext context, CancellationToken cancellationToken = default);
}
