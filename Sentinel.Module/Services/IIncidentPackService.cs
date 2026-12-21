using Sentinel.Module.Entities;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Service interface for incident pack generation.
/// Generates RM-proof JSON and PDF documentation for bank escalations.
/// </summary>
public interface IIncidentPackService
{
    /// <summary>
    /// Generate an incident pack for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="escalationTier">Current escalation tier</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Generated incident pack</returns>
    Task<IncidentPack> GenerateIncidentPackAsync(
        Guid transactionId,
        int escalationTier,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Generate PDF content for an incident pack.
    /// </summary>
    /// <param name="incidentPack">Incident pack entity</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>PDF content as byte array</returns>
    Task<byte[]> GeneratePdfAsync(
        IncidentPack incidentPack,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get an incident pack by ID.
    /// </summary>
    /// <param name="packId">Pack ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Incident pack if found</returns>
    Task<IncidentPack?> GetPackAsync(
        Guid packId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get all incident packs for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of incident packs</returns>
    Task<IReadOnlyList<IncidentPack>> GetPacksForTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Build transaction summary for incident pack.
    /// </summary>
    /// <param name="transaction">Transaction entity</param>
    /// <returns>Transaction summary string</returns>
    string BuildTransactionSummary(SentinelTransaction transaction);

    /// <summary>
    /// Build state timeline for incident pack.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>State timeline as JSON</returns>
    Task<string> BuildStateTimelineJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Build evidence table for incident pack.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Evidence table as JSON</returns>
    Task<string> BuildEvidenceTableJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Build missing evidence list for incident pack.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Missing evidence list as JSON</returns>
    Task<string> BuildMissingEvidenceJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Generate factual ask statement (no accusations, no jargon).
    /// </summary>
    /// <param name="transaction">Transaction entity</param>
    /// <param name="missingEvidence">List of missing evidence types</param>
    /// <returns>Factual ask statement</returns>
    string GenerateFactualAsk(
        SentinelTransaction transaction,
        IReadOnlyList<ExpectedEvidence> missingEvidence);
}
