using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Service interface for the SLA engine.
/// Manages expected evidence, SLA profiles, and timeout breach detection.
/// </summary>
public interface ISlaEngine
{
    /// <summary>
    /// Create expected evidence records for a transaction based on its rail type.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="railType">Rail type for SLA profile lookup</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of created expected evidence records</returns>
    Task<IReadOnlyList<ExpectedEvidence>> CreateExpectedEvidenceAsync(
        Guid transactionId,
        RailType railType,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Mark expected evidence as observed when evidence is received.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="evidenceType">Type of evidence received</param>
    /// <param name="observedEvidenceId">ID of the observed evidence</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Updated expected evidence record</returns>
    Task<ExpectedEvidence?> MarkEvidenceObservedAsync(
        Guid transactionId,
        EvidenceType evidenceType,
        Guid observedEvidenceId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Check for SLA breaches and create timeout breach evidence.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of SLA breach results</returns>
    Task<IReadOnlyList<SlaBreachResult>> CheckForSlaBreachesAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get SLA profile for a rail type.
    /// </summary>
    /// <param name="railType">Rail type</param>
    /// <returns>SLA profile with expected evidence and deadlines</returns>
    SlaProfile GetSlaProfile(RailType railType);

    /// <summary>
    /// Get all pending expected evidence for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of pending expected evidence</returns>
    Task<IReadOnlyList<ExpectedEvidence>> GetPendingExpectedEvidenceAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get all missed expected evidence for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of missed expected evidence</returns>
    Task<IReadOnlyList<ExpectedEvidence>> GetMissedExpectedEvidenceAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);
}
