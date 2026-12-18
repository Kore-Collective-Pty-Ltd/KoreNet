using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Service interface for evidence ingestion pipeline.
/// Handles validation, deduplication, persistence, and state evaluation.
/// </summary>
public interface IEvidenceIngestionService
{
    /// <summary>
    /// Ingest external observation (evidence) for a transaction.
    /// </summary>
    /// <param name="request">The ingestion request containing evidence data</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Result of the ingestion operation</returns>
    Task<EvidenceIngestionResult> IngestObservationAsync(
        EvidenceIngestionRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Check if evidence already exists (deduplication).
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="evidenceType">Type of evidence</param>
    /// <param name="payloadHash">SHA-256 hash of payload</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>True if evidence already exists</returns>
    Task<bool> EvidenceExistsAsync(
        Guid transactionId,
        EvidenceType evidenceType,
        string payloadHash,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get all observations for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of external observations</returns>
    Task<IReadOnlyList<ExternalObservation>> GetObservationsAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Compute SHA-256 hash of payload.
    /// </summary>
    /// <param name="payload">Raw payload bytes</param>
    /// <returns>Hex-encoded SHA-256 hash</returns>
    string ComputePayloadHash(byte[] payload);
}
