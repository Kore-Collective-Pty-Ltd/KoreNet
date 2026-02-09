using Grpc.Core;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Data;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;
using Sentinel.Module.Services;
using System.Security.Cryptography;

namespace Sentinel.Module.Grpc;

/// <summary>
/// gRPC service implementation for Sentinel.
/// Provides IngestObservation, EvaluateExpectations, GenerateIncidentPack, GetTransactionStatus.
/// </summary>
public class SentinelGrpcService : SentinelService.SentinelServiceBase
{
    private readonly IEvidenceIngestionService _evidenceIngestionService;
    private readonly IStateTransitionEngine _stateTransitionEngine;
    private readonly IIncidentPackService _incidentPackService;
    private readonly SentinelDbContext _dbContext;
    private readonly ILogger<SentinelGrpcService> _logger;

    public SentinelGrpcService(
        IEvidenceIngestionService evidenceIngestionService,
        IStateTransitionEngine stateTransitionEngine,
        IIncidentPackService incidentPackService,
        SentinelDbContext dbContext,
        ILogger<SentinelGrpcService> logger)
    {
        _evidenceIngestionService = evidenceIngestionService;
        _stateTransitionEngine = stateTransitionEngine;
        _incidentPackService = incidentPackService;
        _dbContext = dbContext;
        _logger = logger;
    }

    public override async Task<IngestObservationResponse> IngestObservation(
        IngestObservationRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation(
            "gRPC IngestObservation for transaction {TransactionId}, type {EvidenceType}",
            request.TransactionId, request.EvidenceType);

        try
        {
            if (!Guid.TryParse(request.TransactionId, out var transactionId))
            {
                return new IngestObservationResponse
                {
                    Success = false,
                    ErrorMessage = "Invalid TransactionId format"
                };
            }

            var correlationId = Guid.TryParse(request.CorrelationId, out var cid) ? cid : new Guid(RandomNumberGenerator.GetBytes(16));

            var ingestionRequest = new EvidenceIngestionRequest
            {
                TransactionId = transactionId,
                EvidenceType = MapEvidenceType(request.EvidenceType),
                Source = MapEvidenceSource(request.Source),
                ObservedAt = DateTime.TryParse(request.ObservedAt, out var observedAt) ? observedAt : DateTime.UtcNow,
                RawPayload = request.Payload?.ToByteArray(),
                ContentType = request.ContentType,
                ExternalReference = request.ExternalReference,
                CorrelationId = correlationId
            };

            var result = await _evidenceIngestionService.IngestObservationAsync(
                ingestionRequest,
                context.CancellationToken);

            return new IngestObservationResponse
            {
                Success = result.Success,
                ObservationId = result.ObservationId?.ToString() ?? "",
                IsDuplicate = result.IsDuplicate,
                ExistingObservationId = result.ExistingObservationId?.ToString() ?? "",
                PayloadHash = result.PayloadHash,
                QualifiesForTransition = result.QualifiesForTransition,
                TransitionOccurred = result.TransitionResult?.TransitionOccurred ?? false,
                NewState = result.TransitionResult?.NewState != null
                    ? MapToProtoState(result.TransitionResult.NewState.Value)
                    : TransactionStateProto.TransactionStateUnspecified,
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC IngestObservation");
            return new IngestObservationResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<EvaluateExpectationsResponse> EvaluateExpectations(
        EvaluateExpectationsRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC EvaluateExpectations for transaction {TransactionId}", request.TransactionId);

        try
        {
            if (!Guid.TryParse(request.TransactionId, out var transactionId))
            {
                return new EvaluateExpectationsResponse
                {
                    Success = false,
                    ErrorMessage = "Invalid TransactionId format"
                };
            }

            var result = await _stateTransitionEngine.EvaluateTransactionAsync(
                transactionId,
                context.CancellationToken);

            return new EvaluateExpectationsResponse
            {
                Success = string.IsNullOrEmpty(result.ErrorMessage),
                TransitionOccurred = result.TransitionOccurred,
                PreviousState = result.PreviousState != null
                    ? MapToProtoState(result.PreviousState.Value)
                    : TransactionStateProto.TransactionStateUnspecified,
                NewState = result.NewState != null
                    ? MapToProtoState(result.NewState.Value)
                    : TransactionStateProto.TransactionStateUnspecified,
                TransitionId = result.TransitionId?.ToString() ?? "",
                Trigger = result.Trigger ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC EvaluateExpectations");
            return new EvaluateExpectationsResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<GenerateIncidentPackResponse> GenerateIncidentPack(
        GenerateIncidentPackRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation(
            "gRPC GenerateIncidentPack for transaction {TransactionId}, tier {Tier}",
            request.TransactionId, request.EscalationTier);

        try
        {
            if (!Guid.TryParse(request.TransactionId, out var transactionId))
            {
                return new GenerateIncidentPackResponse
                {
                    Success = false,
                    ErrorMessage = "Invalid TransactionId format"
                };
            }

            var pack = await _incidentPackService.GenerateIncidentPackAsync(
                transactionId,
                request.EscalationTier,
                context.CancellationToken);

            return new GenerateIncidentPackResponse
            {
                Success = true,
                PackId = pack.Id.ToString(),
                PackType = pack.PackType,
                EscalationTier = pack.EscalationTier,
                GeneratedAt = pack.GeneratedAt.ToString("O"),
                PackHash = pack.PackHash,
                HasPdf = pack.PdfContent != null,
                PdfSizeBytes = pack.PdfSizeBytes ?? 0
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC GenerateIncidentPack");
            return new GenerateIncidentPackResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<GetTransactionStatusResponse> GetTransactionStatus(
        GetTransactionStatusRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC GetTransactionStatus for {TransactionId}", request.TransactionId);

        try
        {
            if (!Guid.TryParse(request.TransactionId, out var transactionId))
            {
                return new GetTransactionStatusResponse
                {
                    Success = false,
                    ErrorMessage = "Invalid TransactionId format"
                };
            }

            var transaction = await _dbContext.Transactions
                .FirstOrDefaultAsync(t => t.Id == transactionId, context.CancellationToken);

            if (transaction == null)
            {
                return new GetTransactionStatusResponse
                {
                    Success = false,
                    ErrorMessage = $"Transaction {transactionId} not found"
                };
            }

            return new GetTransactionStatusResponse
            {
                Success = true,
                TransactionId = transaction.Id.ToString(),
                KoreId = transaction.KoreId,
                CurrentState = MapToProtoState(transaction.CurrentState),
                StateVersion = transaction.StateVersion,
                EscalationTier = transaction.EscalationTier,
                IsFrozen = transaction.IsFrozen,
                CreatedAt = transaction.CreatedAt.ToString("O"),
                UpdatedAt = transaction.UpdatedAt?.ToString("O") ?? ""
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC GetTransactionStatus");
            return new GetTransactionStatusResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<GetTransactionTimelineResponse> GetTransactionTimeline(
        GetTransactionTimelineRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC GetTransactionTimeline for {TransactionId}", request.TransactionId);

        try
        {
            if (!Guid.TryParse(request.TransactionId, out var transactionId))
            {
                return new GetTransactionTimelineResponse
                {
                    Success = false,
                    ErrorMessage = "Invalid TransactionId format"
                };
            }

            var transaction = await _dbContext.Transactions
                .Include(t => t.StateTransitions)
                .Include(t => t.SentinelEvents)
                .Include(t => t.ExternalObservations)
                .FirstOrDefaultAsync(t => t.Id == transactionId, context.CancellationToken);

            if (transaction == null)
            {
                return new GetTransactionTimelineResponse
                {
                    Success = false,
                    ErrorMessage = $"Transaction {transactionId} not found"
                };
            }

            var response = new GetTransactionTimelineResponse
            {
                Success = true,
                TransactionId = transaction.Id.ToString(),
                KoreId = transaction.KoreId,
                CurrentState = MapToProtoState(transaction.CurrentState),
                StateVersion = transaction.StateVersion
            };

            foreach (var transition in transaction.StateTransitions.OrderBy(t => t.TransitionedAt))
            {
                response.StateTransitions.Add(new StateTransitionProto
                {
                    Id = transition.Id.ToString(),
                    FromState = MapToProtoState(transition.FromState),
                    ToState = MapToProtoState(transition.ToState),
                    Trigger = transition.Trigger ?? "",
                    TransitionedAt = transition.TransitionedAt.ToString("O"),
                    EvidenceId = transition.EvidenceId?.ToString() ?? ""
                });
            }

            foreach (var evt in transaction.SentinelEvents.OrderBy(e => e.OccurredAt))
            {
                response.Events.Add(new SentinelEventProto
                {
                    Id = evt.Id.ToString(),
                    EventType = evt.EventType.ToString(),
                    Severity = evt.Severity.ToString(),
                    Description = evt.Description ?? "",
                    OccurredAt = evt.OccurredAt.ToString("O")
                });
            }

            foreach (var obs in transaction.ExternalObservations.OrderBy(o => o.ObservedAt))
            {
                response.Observations.Add(new ObservationProto
                {
                    Id = obs.Id.ToString(),
                    EvidenceType = MapToProtoEvidenceType(obs.EvidenceType),
                    Source = MapToProtoSource(obs.Source),
                    ObservedAt = obs.ObservedAt.ToString("O"),
                    PayloadHash = obs.PayloadHash,
                    QualifiesForTransition = obs.QualifiesForTransition
                });
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC GetTransactionTimeline");
            return new GetTransactionTimelineResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    private static EvidenceType MapEvidenceType(EvidenceTypeProto proto)
    {
        return proto switch
        {
            EvidenceTypeProto.Mt910 => EvidenceType.MT910,
            EvidenceTypeProto.Mt950 => EvidenceType.MT950,
            EvidenceTypeProto.Camt053 => EvidenceType.CAMT053,
            EvidenceTypeProto.Camt054 => EvidenceType.CAMT054,
            EvidenceTypeProto.BankAck => EvidenceType.BANK_ACK,
            EvidenceTypeProto.ProviderAck => EvidenceType.PROVIDER_ACK,
            EvidenceTypeProto.ProviderCreditAck => EvidenceType.PROVIDER_CREDIT_ACK,
            EvidenceTypeProto.ProviderSettledAck => EvidenceType.PROVIDER_SETTLED_ACK,
            EvidenceTypeProto.SwiftGpiAck => EvidenceType.SWIFT_GPI_ACK,
            EvidenceTypeProto.TimeoutBreach => EvidenceType.TIMEOUT_BREACH,
            EvidenceTypeProto.RejectionNotice => EvidenceType.REJECTION_NOTICE,
            EvidenceTypeProto.ReturnNotice => EvidenceType.RETURN_NOTICE,
            EvidenceTypeProto.ComplianceHold => EvidenceType.COMPLIANCE_HOLD,
            EvidenceTypeProto.ManualCreditConfirm => EvidenceType.MANUAL_CREDIT_CONFIRM,
            EvidenceTypeProto.StatementLine => EvidenceType.STATEMENT_LINE,
            _ => EvidenceType.BANK_ACK
        };
    }

    private static EvidenceSource MapEvidenceSource(EvidenceSourceProto proto)
    {
        return proto switch
        {
            EvidenceSourceProto.Swift => EvidenceSource.SWIFT,
            EvidenceSourceProto.BankApi => EvidenceSource.BANK_FEED,
            EvidenceSourceProto.ProviderWebhook => EvidenceSource.WEBHOOK,
            EvidenceSourceProto.ManualUpload => EvidenceSource.MANUAL,
            EvidenceSourceProto.System => EvidenceSource.SYSTEM,
            EvidenceSourceProto.Sftp => EvidenceSource.FILE_UPLOAD,
            EvidenceSourceProto.Email => EvidenceSource.EMAIL,
            _ => EvidenceSource.SYSTEM
        };
    }

    private static TransactionStateProto MapToProtoState(TransactionState state)
    {
        return state switch
        {
            TransactionState.CREATED => TransactionStateProto.Created,
            TransactionState.SUBMITTED => TransactionStateProto.Submitted,
            TransactionState.BANK_ACCEPTED => TransactionStateProto.BankAccepted,
            TransactionState.IN_CLEARING => TransactionStateProto.InClearing,
            TransactionState.CREDITED => TransactionStateProto.Credited,
            TransactionState.FINAL => TransactionStateProto.Final,
            TransactionState.REJECTED => TransactionStateProto.Rejected,
            TransactionState.RETURNED => TransactionStateProto.Returned,
            TransactionState.FAILED => TransactionStateProto.Failed,
            TransactionState.CANCELLED => TransactionStateProto.Cancelled,
            TransactionState.PENDING_REVIEW => TransactionStateProto.PendingReview,
            TransactionState.ESCALATED => TransactionStateProto.Escalated,
            TransactionState.FROZEN => TransactionStateProto.Frozen,
            _ => TransactionStateProto.TransactionStateUnspecified
        };
    }

    private static EvidenceTypeProto MapToProtoEvidenceType(EvidenceType type)
    {
        return type switch
        {
            EvidenceType.MT910 => EvidenceTypeProto.Mt910,
            EvidenceType.MT950 => EvidenceTypeProto.Mt950,
            EvidenceType.CAMT053 => EvidenceTypeProto.Camt053,
            EvidenceType.CAMT054 => EvidenceTypeProto.Camt054,
            EvidenceType.BANK_ACK => EvidenceTypeProto.BankAck,
            EvidenceType.PROVIDER_ACK => EvidenceTypeProto.ProviderAck,
            EvidenceType.PROVIDER_CREDIT_ACK => EvidenceTypeProto.ProviderCreditAck,
            EvidenceType.PROVIDER_SETTLED_ACK => EvidenceTypeProto.ProviderSettledAck,
            EvidenceType.SWIFT_GPI_ACK => EvidenceTypeProto.SwiftGpiAck,
            EvidenceType.TIMEOUT_BREACH => EvidenceTypeProto.TimeoutBreach,
            EvidenceType.REJECTION_NOTICE => EvidenceTypeProto.RejectionNotice,
            EvidenceType.RETURN_NOTICE => EvidenceTypeProto.ReturnNotice,
            EvidenceType.COMPLIANCE_HOLD => EvidenceTypeProto.ComplianceHold,
            EvidenceType.MANUAL_CREDIT_CONFIRM => EvidenceTypeProto.ManualCreditConfirm,
            EvidenceType.STATEMENT_LINE => EvidenceTypeProto.StatementLine,
            _ => EvidenceTypeProto.EvidenceTypeUnspecified
        };
    }

    private static EvidenceSourceProto MapToProtoSource(EvidenceSource source)
    {
        return source switch
        {
            EvidenceSource.SWIFT => EvidenceSourceProto.Swift,
            EvidenceSource.BANK_FEED => EvidenceSourceProto.BankApi,
            EvidenceSource.WEBHOOK => EvidenceSourceProto.ProviderWebhook,
            EvidenceSource.MANUAL => EvidenceSourceProto.ManualUpload,
            EvidenceSource.SYSTEM => EvidenceSourceProto.System,
            EvidenceSource.FILE_UPLOAD => EvidenceSourceProto.Sftp,
            EvidenceSource.EMAIL => EvidenceSourceProto.Email,
            _ => EvidenceSourceProto.EvidenceSourceUnspecified
        };
    }
}
