namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// Persistence for transfer holds. Implemented by the host (SQL, Cosmos, etc.).
/// </summary>
public interface ITransferHoldRepository
{
    /// <summary>Fetch a hold by id.</summary>
    Task<TransferHold?> GetAsync(string holdId, CancellationToken cancellationToken = default);

    /// <summary>List active holds on a transfer.</summary>
    Task<IReadOnlyList<TransferHold>> GetActiveByTransferIdAsync(string transferId, CancellationToken cancellationToken = default);

    /// <summary>List all active holds (used by the stale-hold cleanup sweep).</summary>
    Task<IReadOnlyList<TransferHold>> GetActiveHoldsAsync(CancellationToken cancellationToken = default);

    /// <summary>Persist a hold (create or update). Must be idempotent on HoldId.</summary>
    Task SaveAsync(TransferHold hold, CancellationToken cancellationToken = default);
}

/// <summary>
/// Supplies the live fact snapshot for a held transfer. The hold manager calls
/// this on every revalidation — holds are never cleared on stored state alone
/// (never_clear_without_revalidation).
/// </summary>
public interface ITransferFactsProvider
{
    /// <summary>
    /// Build the current fact snapshot for a transfer. When <paramref name="holdId"/>
    /// is supplied, that hold's recorded approval fields are read and it is excluded
    /// from OtherActiveProtectedHoldTypes. Pass null for transfer-level checks
    /// (e.g. close readiness).
    /// </summary>
    Task<TransferFacts> GetFactsAsync(string transferId, string correlationId, string? holdId, CancellationToken cancellationToken = default);
}

/// <summary>
/// Resumes a cleared transfer downstream. Invoked only after the resume rule
/// passes in full. Idempotent per transfer — NO_DUPLICATE_TRANSFER_ON_RESUME.
/// </summary>
public interface ITransferResumeHandler
{
    /// <summary>Resume processing of the transfer. Implementations must be idempotent.</summary>
    Task ResumeAsync(TransferHold hold, TransferFacts facts, CancellationToken cancellationToken = default);
}

/// <summary>
/// Transfer hold management per KORE-TRANSFER-HOLD-MANAGEMENT-V2.
/// </summary>
public interface ITransferHoldManager
{
    /// <summary>
    /// Revalidate a single hold against live facts and resolve it per policy:
    /// auto-clear resolved internal holds, release protected holds only with cause
    /// resolution + recorded approval, otherwise keep the hold and record the reason.
    /// </summary>
    Task<HoldRevalidationOutcome> RevalidateAsync(TransferHold hold, CancellationToken cancellationToken = default);

    /// <summary>
    /// Stale-hold cleanup sweep: revalidate every active hold. Never clears a hold
    /// without revalidation.
    /// </summary>
    /// <returns>One outcome per revalidated hold.</returns>
    Task<IReadOnlyList<HoldRevalidationOutcome>> CleanupStaleHoldsAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Check whether a released transfer may close: every reconciliation check
    /// must be matched (reconciliation.required_before_close).
    /// </summary>
    Task<TransferCloseReadiness> EvaluateCloseReadinessAsync(string transferId, CancellationToken cancellationToken = default);
}
