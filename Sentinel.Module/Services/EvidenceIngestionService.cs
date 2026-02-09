using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Production implementation of evidence ingestion pipeline.
/// Handles validation, deduplication, persistence, and state evaluation.
/// </summary>
public class EvidenceIngestionService : IEvidenceIngestionService
{
    private readonly SentinelDbContext _dbContext;
    private readonly IStateTransitionEngine _stateTransitionEngine;
    private readonly ISlaEngine _slaEngine;
    private readonly ILogger<EvidenceIngestionService> _logger;

    public EvidenceIngestionService(
        SentinelDbContext dbContext,
        IStateTransitionEngine stateTransitionEngine,
        ISlaEngine slaEngine,
        ILogger<EvidenceIngestionService> logger)
    {
        _dbContext = dbContext;
        _stateTransitionEngine = stateTransitionEngine;
        _slaEngine = slaEngine;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<EvidenceIngestionResult> IngestObservationAsync(
        EvidenceIngestionRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = request.CorrelationId != Guid.Empty 
            ? request.CorrelationId 
            : new Guid(RandomNumberGenerator.GetBytes(16));

        _logger.LogInformation(
            "Ingesting observation for transaction {TransactionId}, type {EvidenceType}, correlation {CorrelationId}",
            request.TransactionId, request.EvidenceType, correlationId);

        try
        {
            // Validate transaction exists
            var transaction = await _dbContext.Transactions
                .FirstOrDefaultAsync(t => t.Id == request.TransactionId, cancellationToken);

            if (transaction == null)
            {
                _logger.LogWarning(
                    "Transaction {TransactionId} not found for evidence ingestion",
                    request.TransactionId);

                return new EvidenceIngestionResult
                {
                    Success = false,
                    ErrorCode = "TRANSACTION_NOT_FOUND",
                    ErrorMessage = $"Transaction {request.TransactionId} not found"
                };
            }

            // Compute payload hash (mandatory even if payload is empty)
            var payload = request.RawPayload ?? Array.Empty<byte>();
            var payloadHash = ComputePayloadHash(payload);

            // Check for duplicate (deduplication by TransactionId + EvidenceType + PayloadHash)
            var existingObservation = await _dbContext.ExternalObservations
                .FirstOrDefaultAsync(o =>
                    o.TransactionId == request.TransactionId &&
                    o.EvidenceType == request.EvidenceType &&
                    o.PayloadHash == payloadHash,
                    cancellationToken);

            if (existingObservation != null)
            {
                _logger.LogInformation(
                    "Duplicate evidence detected for transaction {TransactionId}, type {EvidenceType}, hash {PayloadHash}",
                    request.TransactionId, request.EvidenceType, payloadHash);

                return new EvidenceIngestionResult
                {
                    Success = true,
                    IsDuplicate = true,
                    ExistingObservationId = existingObservation.Id,
                    PayloadHash = payloadHash,
                    QualifiesForTransition = existingObservation.QualifiesForTransition
                };
            }

            // Create external observation (immutable)
            var observation = new ExternalObservation
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                TransactionId = request.TransactionId,
                EvidenceType = request.EvidenceType,
                Source = request.Source,
                ObservedAt = request.ObservedAt,
                ReceivedAt = DateTime.UtcNow,
                PayloadHash = payloadHash,
                RawPayload = payload.Length > 0 ? payload : null,
                ContentType = request.ContentType,
                PayloadSizeBytes = payload.Length,
                ExternalReference = request.ExternalReference,
                CorrelationId = correlationId,
                SourceIp = request.SourceIp,
                UserAgent = request.UserAgent,
                IsSystemGenerated = false,
                CreatedAt = DateTime.UtcNow
            };

            // Check if evidence qualifies for state transition
            var targetState = _stateTransitionEngine.GetTargetState(
                transaction.CurrentState,
                request.EvidenceType);

            observation.QualifiesForTransition = targetState.HasValue;

            // Store metadata if provided
            if (request.Metadata != null && request.Metadata.Count > 0)
            {
                observation.MetadataJson = JsonSerializer.Serialize(request.Metadata);
            }

            // Persist observation
            _dbContext.ExternalObservations.Add(observation);

            // Create EVIDENCE_RECEIVED sentinel event
            var sentinelEvent = new SentinelEvent
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                TransactionId = request.TransactionId,
                EventType = SentinelEventType.EVIDENCE_RECEIVED,
                Severity = Severity.INFO,
                OccurredAt = DateTime.UtcNow,
                Description = $"Evidence received: {request.EvidenceType} from {request.Source}",
                Actor = "SENTINEL_INGESTION",
                CorrelationId = correlationId,
                EvidenceId = observation.Id,
                KoreId = transaction.KoreId,
                EventHash = ComputeEventHash(observation.Id, SentinelEventType.EVIDENCE_RECEIVED, DateTime.UtcNow),
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.SentinelEvents.Add(sentinelEvent);

            // Mark expected evidence as observed if applicable
            await _slaEngine.MarkEvidenceObservedAsync(
                request.TransactionId,
                request.EvidenceType,
                observation.Id,
                cancellationToken);

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation(
                "Evidence ingested successfully: {ObservationId} for transaction {TransactionId}",
                observation.Id, request.TransactionId);

            // Evaluate for state transition
            StateTransitionResult? transitionResult = null;
            if (observation.QualifiesForTransition)
            {
                transitionResult = await _stateTransitionEngine.EvaluateEvidenceAsync(
                    request.TransactionId,
                    observation.Id,
                    cancellationToken);
            }

            return new EvidenceIngestionResult
            {
                Success = true,
                ObservationId = observation.Id,
                IsDuplicate = false,
                PayloadHash = payloadHash,
                QualifiesForTransition = observation.QualifiesForTransition,
                TransitionResult = transitionResult
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Error ingesting observation for transaction {TransactionId}",
                request.TransactionId);

            return new EvidenceIngestionResult
            {
                Success = false,
                ErrorCode = "INGESTION_ERROR",
                ErrorMessage = ex.Message
            };
        }
    }

    /// <inheritdoc />
    public async Task<bool> EvidenceExistsAsync(
        Guid transactionId,
        EvidenceType evidenceType,
        string payloadHash,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.ExternalObservations
            .AnyAsync(o =>
                o.TransactionId == transactionId &&
                o.EvidenceType == evidenceType &&
                o.PayloadHash == payloadHash,
                cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<ExternalObservation>> GetObservationsAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.ExternalObservations
            .Where(o => o.TransactionId == transactionId)
            .OrderBy(o => o.ObservedAt)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public string ComputePayloadHash(byte[] payload)
    {
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(payload);
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    private string ComputeEventHash(Guid evidenceId, SentinelEventType eventType, DateTime occurredAt)
    {
        var data = $"{evidenceId}|{eventType}|{occurredAt:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}
