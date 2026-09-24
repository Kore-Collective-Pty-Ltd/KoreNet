using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// INTERNAL ONLY - Transcendental Readiness Service.
/// Tracks divergence and patterns for internal analysis.
/// NOT EXPOSED via API or UI.
/// </summary>
public interface ITranscendentalService
{
    /// <summary>
    /// Record a divergence between intended and observed state.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="intendedState">Expected state based on evidence</param>
    /// <param name="observedState">Actual current state</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Created divergence record</returns>
    Task<DivergenceRecord> RecordDivergenceAsync(
        Guid transactionId,
        TransactionState intendedState,
        TransactionState observedState,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Resolve a divergence record.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="divergenceId">Divergence record ID</param>
    /// <param name="rootCause">Root cause analysis</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Updated divergence record</returns>
    Task<DivergenceRecord> ResolveDivergenceAsync(
        Guid divergenceId,
        string rootCause,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Track a pattern occurrence.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="railType">Rail type</param>
    /// <param name="counterparty">Counterparty (bank/provider)</param>
    /// <param name="amountBand">Amount band</param>
    /// <param name="patternType">Type of pattern</param>
    /// <param name="delaySeconds">Delay in seconds (for delay patterns)</param>
    /// <param name="transactionId">Related transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Updated pattern tracker</returns>
    Task<PatternTracker> TrackPatternAsync(
        RailType railType,
        string counterparty,
        string amountBand,
        string patternType,
        long? delaySeconds,
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get active divergences for a transaction.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of active divergence records</returns>
    Task<IReadOnlyList<DivergenceRecord>> GetActiveDivergencesAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get patterns for a rail type and counterparty.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="railType">Rail type</param>
    /// <param name="counterparty">Counterparty (optional, null for all)</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of pattern trackers</returns>
    Task<IReadOnlyList<PatternTracker>> GetPatternsAsync(
        RailType railType,
        string? counterparty,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get flagged patterns requiring attention.
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of flagged pattern trackers</returns>
    Task<IReadOnlyList<PatternTracker>> GetFlaggedPatternsAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Update pattern statistics (called periodically).
    /// INTERNAL ONLY.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    Task UpdatePatternStatisticsAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get amount band for a given amount.
    /// </summary>
    /// <param name="amount">Transaction amount</param>
    /// <returns>Amount band string</returns>
    string GetAmountBand(decimal amount);
}
