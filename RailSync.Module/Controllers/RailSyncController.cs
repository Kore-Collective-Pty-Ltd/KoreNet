using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using RailSync.Module.Evidence;
using RailSync.Module.Matching;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;
using RailSync.Module.StateMachine;
using System.Security.Cryptography;

namespace RailSync.Module.Controllers
{
    /// <summary>
    /// Rail Sync Controller - APIs for rail-sync operations.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [ApiController]
    [Route("api/rail-sync")]
    public class RailSyncController : ControllerBase
    {
        private readonly IPaymentRepository _paymentRepository;
        private readonly IExternalEventRepository _externalEventRepository;
        private readonly IArtifactLinkRepository _artifactLinkRepository;
        private readonly IMatchingEngine _matchingEngine;
        private readonly IRailSyncStateMachine _stateMachine;
        private readonly IReconciliationEngine _reconciliationEngine;
        private readonly IEvidenceBundleService _evidenceBundleService;
        private readonly IIdempotencyService _idempotencyService;
        private readonly ILogger<RailSyncController> _logger;

        public RailSyncController(
            IPaymentRepository paymentRepository,
            IExternalEventRepository externalEventRepository,
            IArtifactLinkRepository artifactLinkRepository,
            IMatchingEngine matchingEngine,
            IRailSyncStateMachine stateMachine,
            IReconciliationEngine reconciliationEngine,
            IEvidenceBundleService evidenceBundleService,
            IIdempotencyService idempotencyService,
            ILogger<RailSyncController> logger)
        {
            _paymentRepository = paymentRepository;
            _externalEventRepository = externalEventRepository;
            _artifactLinkRepository = artifactLinkRepository;
            _matchingEngine = matchingEngine;
            _stateMachine = stateMachine;
            _reconciliationEngine = reconciliationEngine;
            _evidenceBundleService = evidenceBundleService;
            _idempotencyService = idempotencyService;
            _logger = logger;
        }

        /// <summary>
        /// GET /payments/{id}/rail-sync
        /// Returns timeline, evidence, and sync state for a payment.
        /// </summary>
        [HttpGet("/api/payments/{id}/rail-sync")]
        public async Task<ActionResult<PaymentRailSyncResponse>> GetPaymentRailSync(
            Guid id,
            CancellationToken cancellationToken)
        {
            var payment = await _paymentRepository.GetByIdAsync(id, cancellationToken);
            if (payment == null)
            {
                return NotFound(new { error = "Payment not found", payment_id = id });
            }

            var artifactLinks = await _artifactLinkRepository.GetByPaymentIdAsync(id, cancellationToken);
            var timeline = await _evidenceBundleService.GenerateTimelineAsync(id, cancellationToken);
            var evidenceBundle = await _evidenceBundleService.GetByPaymentIdAsync(id, cancellationToken);

            var response = new PaymentRailSyncResponse
            {
                PaymentId = payment.Id,
                KoreId = payment.KoreId,
                Uetr = payment.Uetr?.ToString("N"), // No hyphens per KoreNet requirements
                Direction = payment.Direction,
                Corridor = payment.Corridor,
                Amount = payment.ExpectedNetAmount,
                Currency = payment.Currency,
                Rail = payment.Rail,
                RailSyncState = payment.RailSyncState,
                RailSyncStateEnteredAt = payment.RailSyncStateEnteredAt,
                PreviousRailSyncState = payment.PreviousRailSyncState,
                FinalityState = payment.FinalityState,
                EconomicFinality = payment.EconomicFinality,
                ArtifactLinks = artifactLinks.Select(l => new ArtifactLinkSummary
                {
                    Id = l.Id,
                    ExternalEventId = l.ExternalEventId,
                    MatchStrength = l.MatchStrength,
                    ConfidenceScore = l.ConfidenceScore,
                    MatchingTier = l.MatchingTier,
                    IsManual = l.IsManual,
                    Verified = l.Verified,
                    CreatedAt = l.CreatedAt
                }).ToList(),
                Timeline = timeline,
                EvidenceBundleId = evidenceBundle?.Id,
                EvidenceBundleStatus = evidenceBundle?.Status,
                ValidNextEvents = _stateMachine.GetValidEventsForState(payment.RailSyncState).ToList(),
                IsTerminalState = _stateMachine.IsTerminalState(payment.RailSyncState)
            };

            return Ok(response);
        }

        /// <summary>
        /// POST /payments/{id}/reconcile
        /// Trigger reconciliation for a payment.
        /// </summary>
        [HttpPost("/api/payments/{id}/reconcile")]
        public async Task<ActionResult<ReconciliationResult>> ReconcilePayment(
            Guid id,
            CancellationToken cancellationToken)
        {
            var payment = await _paymentRepository.GetByIdAsync(id, cancellationToken);
            if (payment == null)
            {
                return NotFound(new { error = "Payment not found", payment_id = id });
            }

            var result = await _reconciliationEngine.ReconcilePaymentAsync(payment, cancellationToken);

            // Update payment state if recommended
            if (result.RecommendedState != payment.RailSyncState)
            {
                var syncEvent = new RailSyncEvent
                {
                    EventType = RailSyncEventTypes.RECONCILIATION_COMPLETE,
                    Timestamp = DateTime.UtcNow
                };

                await _stateMachine.ProcessEventAsync(payment, syncEvent, cancellationToken);
                await _paymentRepository.UpdateAsync(payment, cancellationToken);
            }

            return Ok(result);
        }

        /// <summary>
        /// POST /match/{external_event_id}
        /// Manual match override with audit.
        /// </summary>
        [HttpPost("/api/match/{externalEventId}")]
        public async Task<ActionResult<ManualMatchResponse>> ManualMatch(
            Guid externalEventId,
            [FromBody] ManualMatchRequest request,
            CancellationToken cancellationToken)
        {
            var externalEvent = await _externalEventRepository.GetByIdAsync(externalEventId, cancellationToken);
            if (externalEvent == null)
            {
                return NotFound(new { error = "External event not found", external_event_id = externalEventId });
            }

            var payment = await _paymentRepository.GetByIdAsync(request.PaymentId, cancellationToken);
            if (payment == null)
            {
                return NotFound(new { error = "Payment not found", payment_id = request.PaymentId });
            }

            // Check for existing link
            var existingLinks = await _artifactLinkRepository.GetByExternalEventIdAsync(externalEventId, cancellationToken);
            if (existingLinks.Any(l => l.PaymentId == request.PaymentId))
            {
                return Conflict(new { error = "Link already exists", external_event_id = externalEventId, payment_id = request.PaymentId });
            }

            var link = await _matchingEngine.CreateManualMatchAsync(
                externalEventId,
                request.PaymentId,
                request.Reason,
                request.MatchedBy,
                cancellationToken);

            // Update payment state
            var syncEvent = new RailSyncEvent
            {
                EventType = RailSyncEventTypes.PAYMENT_MATCHED,
                ExternalEventId = externalEventId,
                Timestamp = DateTime.UtcNow
            };

            await _stateMachine.ProcessEventAsync(payment, syncEvent, cancellationToken);
            await _paymentRepository.UpdateAsync(payment, cancellationToken);

            _logger.LogInformation(
                "Manual match created: Event {EventId} -> Payment {PaymentId} by {MatchedBy}",
                externalEventId,
                request.PaymentId,
                request.MatchedBy);

            return Ok(new ManualMatchResponse
            {
                LinkId = link.Id,
                ExternalEventId = externalEventId,
                PaymentId = request.PaymentId,
                MatchStrength = link.MatchStrength,
                ConfidenceScore = link.ConfidenceScore,
                MatchedBy = request.MatchedBy,
                CreatedAt = link.CreatedAt
            });
        }

        /// <summary>
        /// POST /events/ingest
        /// Ingest an external event with idempotency.
        /// </summary>
        [HttpPost("/api/events/ingest")]
        public async Task<ActionResult<EventIngestResponse>> IngestEvent(
            [FromBody] EventIngestRequest request,
            CancellationToken cancellationToken)
        {
            // Generate idempotency key
            var idempotencyKey = _idempotencyService.GenerateIdempotencyKey(
                request.Source,
                request.EventType,
                request.KeyComponents ?? new Dictionary<string, object?>());

            // Check for duplicate
            var checkResult = await _idempotencyService.CheckIdempotencyAsync(idempotencyKey, cancellationToken);
            if (checkResult.IsDuplicate)
            {
                _logger.LogInformation(
                    "Duplicate event detected: {IdempotencyKey}, occurrence count: {Count}",
                    idempotencyKey,
                    checkResult.OccurrenceCount);

                return Ok(new EventIngestResponse
                {
                    Success = true,
                    IsDuplicate = true,
                    IdempotencyKey = idempotencyKey,
                    OccurrenceCount = checkResult.OccurrenceCount + 1,
                    FirstSeenAt = checkResult.FirstSeenAt,
                    Message = "Duplicate event - attached as additional evidence"
                });
            }

            // Create external event
            var now = DateTime.UtcNow;
            var payloadHash = _idempotencyService.ComputePayloadHash(
                JsonSerializer.Serialize(request.RawPayload));

            var externalEvent = new ExternalEventEntity
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                ExternalEventId = idempotencyKey,
                Source = request.Source,
                EventType = request.EventType,
                ReceivedAt = now,
                EventTimeRaw = request.EventTimeRaw,
                RawPayload = JsonSerializer.Serialize(request.RawPayload),
                NormalizedPayload = request.NormalizedPayload != null
                    ? JsonSerializer.Serialize(request.NormalizedPayload)
                    : null,
                IdempotencyKey = idempotencyKey,
                PayloadHash = payloadHash,
                Uetr = request.Uetr,
                TransactionReference = request.TransactionReference,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate,
                SenderBic = request.SenderBic,
                ReceiverBic = request.ReceiverBic,
                AccountNumber = request.AccountNumber,
                StatementId = request.StatementId,
                StatementLineIndex = request.StatementLineIndex,
                Processed = false,
                OccurrenceCount = 1,
                CorrelationId = request.CorrelationId,
                CreatedAt = now
            };

            await _externalEventRepository.AddAsync(externalEvent, cancellationToken);

            // Register idempotency key
            await _idempotencyService.RegisterKeyAsync(
                idempotencyKey,
                request.Source,
                request.EventType,
                externalEvent.Id,
                payloadHash,
                request.KeyComponents,
                cancellationToken);

            _logger.LogInformation(
                "Event ingested: {EventId} from {Source}/{EventType}",
                externalEvent.Id,
                request.Source,
                request.EventType);

            return Ok(new EventIngestResponse
            {
                Success = true,
                IsDuplicate = false,
                EventId = externalEvent.Id,
                IdempotencyKey = idempotencyKey,
                OccurrenceCount = 1,
                Message = "Event ingested successfully"
            });
        }

        /// <summary>
        /// GET /events/{id}
        /// Get external event details.
        /// </summary>
        [HttpGet("/api/events/{id}")]
        public async Task<ActionResult<ExternalEventEntity>> GetEvent(
            Guid id,
            CancellationToken cancellationToken)
        {
            var externalEvent = await _externalEventRepository.GetByIdAsync(id, cancellationToken);
            if (externalEvent == null)
            {
                return NotFound(new { error = "External event not found", event_id = id });
            }

            return Ok(externalEvent);
        }

        /// <summary>
        /// POST /events/{id}/process
        /// Process an external event (match and update state).
        /// </summary>
        [HttpPost("/api/events/{id}/process")]
        public async Task<ActionResult<EventProcessResponse>> ProcessEvent(
            Guid id,
            CancellationToken cancellationToken)
        {
            var externalEvent = await _externalEventRepository.GetByIdAsync(id, cancellationToken);
            if (externalEvent == null)
            {
                return NotFound(new { error = "External event not found", event_id = id });
            }

            if (externalEvent.Processed)
            {
                return Ok(new EventProcessResponse
                {
                    Success = true,
                    EventId = id,
                    AlreadyProcessed = true,
                    ProcessingResult = externalEvent.ProcessingResult,
                    Message = "Event was already processed"
                });
            }

            // Find candidates and match
            var candidates = await _matchingEngine.FindCandidatesAsync(externalEvent, cancellationToken);

            var response = new EventProcessResponse
            {
                Success = true,
                EventId = id,
                CandidateCount = candidates.Count
            };

            if (candidates.Count == 1 && candidates[0].ConfidenceScore >= 0.85m)
            {
                // Auto-match with high confidence
                var match = candidates[0];
                var link = new ArtifactLinkEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = match.Payment.Id,
                    ExternalEventId = id,
                    MatchStrength = match.MatchStrength,
                    MatchReason = match.MatchReason,
                    ConfidenceScore = match.ConfidenceScore,
                    MatchingTier = match.MatchingTier,
                    MatchedFieldsJson = JsonSerializer.Serialize(match.MatchedFields),
                    IsManual = false,
                    CreatedAt = DateTime.UtcNow
                };

                await _artifactLinkRepository.AddAsync(link, cancellationToken);

                // Update event
                externalEvent.Processed = true;
                externalEvent.ProcessedAt = DateTime.UtcNow;
                externalEvent.ProcessingResult = ProcessingResult.MATCHED;
                await _externalEventRepository.UpdateAsync(externalEvent, cancellationToken);

                // Update idempotency key
                await _idempotencyService.MarkProcessedAsync(
                    externalEvent.IdempotencyKey,
                    ProcessingResult.MATCHED,
                    match.Payment.Id,
                    cancellationToken);

                response.ProcessingResult = ProcessingResult.MATCHED;
                response.MatchedPaymentId = match.Payment.Id;
                response.MatchedPaymentKoreId = match.Payment.KoreId;
                response.ConfidenceScore = match.ConfidenceScore;
                response.Message = "Event matched to payment";
            }
            else if (candidates.Count > 0)
            {
                // Multiple candidates - requires manual review
                externalEvent.Processed = true;
                externalEvent.ProcessedAt = DateTime.UtcNow;
                externalEvent.ProcessingResult = ProcessingResult.REQUIRES_MANUAL;
                await _externalEventRepository.UpdateAsync(externalEvent, cancellationToken);

                response.ProcessingResult = ProcessingResult.REQUIRES_MANUAL;
                response.Message = $"Multiple candidates found ({candidates.Count}), manual review required";
            }
            else
            {
                // No candidates
                externalEvent.Processed = true;
                externalEvent.ProcessedAt = DateTime.UtcNow;
                externalEvent.ProcessingResult = ProcessingResult.UNMATCHED;
                await _externalEventRepository.UpdateAsync(externalEvent, cancellationToken);

                response.ProcessingResult = ProcessingResult.UNMATCHED;
                response.Message = "No matching candidates found";
            }

            return Ok(response);
        }

        /// <summary>
        /// POST /payments/{id}/evidence-bundle
        /// Generate evidence bundle for a payment.
        /// </summary>
        [HttpPost("/api/payments/{id}/evidence-bundle")]
        public async Task<ActionResult<EvidenceBundleEntity>> GenerateEvidenceBundle(
            Guid id,
            [FromQuery] string bundleType = "PAYMENT_AUDIT",
            CancellationToken cancellationToken = default)
        {
            var payment = await _paymentRepository.GetByIdAsync(id, cancellationToken);
            if (payment == null)
            {
                return NotFound(new { error = "Payment not found", payment_id = id });
            }

            var bundle = await _evidenceBundleService.GenerateBundleAsync(id, bundleType, cancellationToken);
            return Ok(bundle);
        }

        /// <summary>
        /// POST /evidence-bundles/{id}/export
        /// Export evidence bundle.
        /// </summary>
        [HttpPost("/api/evidence-bundles/{id}/export")]
        public async Task<ActionResult<ExportResult>> ExportEvidenceBundle(
            Guid id,
            [FromBody] ExportBundleRequest request,
            CancellationToken cancellationToken)
        {
            ExportResult result;

            switch (request.ExportType.ToLowerInvariant())
            {
                case "audit":
                    result = await _evidenceBundleService.ExportForAuditAsync(id, request.Format, cancellationToken);
                    break;
                case "regulator":
                    result = await _evidenceBundleService.ExportForRegulatorAsync(id, request.Format, cancellationToken);
                    break;
                case "discovery":
                    result = await _evidenceBundleService.ExportForDiscoveryAsync(id, request.Format, cancellationToken);
                    break;
                default:
                    return BadRequest(new { error = "Invalid export type", valid_types = new[] { "audit", "regulator", "discovery" } });
            }

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }
    }

    #region Request/Response Models

    public class PaymentRailSyncResponse
    {
        public Guid PaymentId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string Direction { get; set; } = string.Empty;
        public string Corridor { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string RailSyncState { get; set; } = string.Empty;
        public DateTime RailSyncStateEnteredAt { get; set; }
        public string? PreviousRailSyncState { get; set; }
        public string FinalityState { get; set; } = string.Empty;
        public bool EconomicFinality { get; set; }
        public List<ArtifactLinkSummary> ArtifactLinks { get; set; } = new();
        public List<TimelineEntry> Timeline { get; set; } = new();
        public Guid? EvidenceBundleId { get; set; }
        public string? EvidenceBundleStatus { get; set; }
        public List<string> ValidNextEvents { get; set; } = new();
        public bool IsTerminalState { get; set; }
    }

    public class ArtifactLinkSummary
    {
        public Guid Id { get; set; }
        public Guid ExternalEventId { get; set; }
        public string MatchStrength { get; set; } = string.Empty;
        public decimal ConfidenceScore { get; set; }
        public int MatchingTier { get; set; }
        public bool IsManual { get; set; }
        public bool Verified { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class ManualMatchRequest
    {
        public Guid PaymentId { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string MatchedBy { get; set; } = string.Empty;
    }

    public class ManualMatchResponse
    {
        public Guid LinkId { get; set; }
        public Guid ExternalEventId { get; set; }
        public Guid PaymentId { get; set; }
        public string MatchStrength { get; set; } = string.Empty;
        public decimal ConfidenceScore { get; set; }
        public string MatchedBy { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class EventIngestRequest
    {
        public string Source { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime? EventTimeRaw { get; set; }
        public object RawPayload { get; set; } = new { };
        public object? NormalizedPayload { get; set; }
        public Dictionary<string, object?>? KeyComponents { get; set; }
        public Guid? Uetr { get; set; }
        public string? TransactionReference { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? ValueDate { get; set; }
        public string? SenderBic { get; set; }
        public string? ReceiverBic { get; set; }
        public string? AccountNumber { get; set; }
        public string? StatementId { get; set; }
        public int? StatementLineIndex { get; set; }
        public Guid? CorrelationId { get; set; }
    }

    public class EventIngestResponse
    {
        public bool Success { get; set; }
        public bool IsDuplicate { get; set; }
        public Guid? EventId { get; set; }
        public string IdempotencyKey { get; set; } = string.Empty;
        public int OccurrenceCount { get; set; }
        public DateTime? FirstSeenAt { get; set; }
        public string? Message { get; set; }
    }

    public class EventProcessResponse
    {
        public bool Success { get; set; }
        public Guid EventId { get; set; }
        public bool AlreadyProcessed { get; set; }
        public string? ProcessingResult { get; set; }
        public int CandidateCount { get; set; }
        public Guid? MatchedPaymentId { get; set; }
        public string? MatchedPaymentKoreId { get; set; }
        public decimal? ConfidenceScore { get; set; }
        public string? Message { get; set; }
    }

    public class ExportBundleRequest
    {
        public string ExportType { get; set; } = "audit";
        public string Format { get; set; } = "json";
    }

    #endregion
}
