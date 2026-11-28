using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Nostro Reconciliation Settlement Orchestrator — Honours all payments subject to nostro reconciliation.
/// Corrects all historical payments to date and marries results to a unified view.
/// 
/// Flow:
/// 1. Query all pending/unsettled payment batches from Settlement Clearing
/// 2. Query all nostro accounts and run reconciliation
/// 3. For each payment: match to nostro account, verify recon status
/// 4. Correct historical mismatches (amount differences, missing entries, state drift)
/// 5. Honour (settle) all payments that pass nostro reconciliation
/// 6. Produce unified view marrying payment state, nostro recon, and settlement status
/// 7. Audit trail with LICK signatures throughout
/// </summary>
public interface INostroReconSettlementOrchestrator
{
    /// <summary>
    /// Honour all payments subject to nostro reconciliation.
    /// Reconciles nostro positions, corrects historical payments, settles passing payments,
    /// and produces a unified view.
    /// </summary>
    Task<HonourAllPaymentsResult> HonourAllPaymentsAsync(HonourAllPaymentsRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get the unified view of all payments married to their nostro recon and settlement status.
    /// </summary>
    Task<UnifiedViewResponse> GetUnifiedViewAsync(UnifiedViewRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get the status of a specific honour-all-payments run.
    /// </summary>
    Task<HonourAllPaymentsResult?> GetRunStatusAsync(string runId, CancellationToken ct = default);

    /// <summary>
    /// Health check for the orchestrator.
    /// </summary>
    Task<bool> GetHealthAsync();
}
