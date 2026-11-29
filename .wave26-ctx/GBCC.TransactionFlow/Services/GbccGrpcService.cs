using Grpc.Core;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using GBCC.TransactionFlow.Protos;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// gRPC service implementation for the GBCC Transaction Flow Monitor.
/// Exposes all 7 layers via gRPC for internal module-to-module communication.
/// </summary>
public class GbccGrpcService : GbccTransactionFlowService.GbccTransactionFlowServiceBase
{
    private readonly ILogger<GbccGrpcService> _logger;
    private readonly IGbccPipelineOrchestrator _pipeline;
    private readonly IL1IngestionService _ingestion;
    private readonly IL2OrchestrationService _orchestration;
    private readonly IL3IntelligenceService _intelligence;
    private readonly IL4ReconciliationService _reconciliation;
    private readonly IL5LedgerAuthorityService _ledgerAuthority;
    private readonly IL6AuditService _audit;
    private readonly IL7SovereignService _sovereign;
    private readonly IGbccAuthorityService _gbccAuthority;

    public GbccGrpcService(
        ILogger<GbccGrpcService> logger,
        IGbccPipelineOrchestrator pipeline,
        IL1IngestionService ingestion,
        IL2OrchestrationService orchestration,
        IL3IntelligenceService intelligence,
        IL4ReconciliationService reconciliation,
        IL5LedgerAuthorityService ledgerAuthority,
        IL6AuditService audit,
        IL7SovereignService sovereign,
        IGbccAuthorityService gbccAuthority)
    {
        _logger = logger;
        _pipeline = pipeline;
        _ingestion = ingestion;
        _orchestration = orchestration;
        _intelligence = intelligence;
        _reconciliation = reconciliation;
        _ledgerAuthority = ledgerAuthority;
        _audit = audit;
        _sovereign = sovereign;
        _gbccAuthority = gbccAuthority;
    }

    public override async Task<GbccPipelineGrpcResult> IngestTransaction(
        IngestTransactionGrpcRequest request, ServerCallContext context)
    {
        try
        {

            var ingestRequest = MapToIngestRequest(request);
            var result = await _ingestion.IngestAsync(ingestRequest, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "IngestTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"IngestTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> ProcessTransaction(
        IngestTransactionGrpcRequest request, ServerCallContext context)
    {
        try
        {

            var ingestRequest = MapToIngestRequest(request);
            var result = await _pipeline.ProcessTransactionAsync(ingestRequest, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ProcessTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProcessTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> TransitionState(
        TransitionStateRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
            {
                return new GbccPipelineGrpcResult
                {
                    Success = false,
                    TransactionId = request.TransactionId,
                    ErrorCode = "TX_NOT_FOUND",
                    ErrorMessage = $"Transaction {request.TransactionId} not found"
                };
            }

            if (!Enum.TryParse<TransactionState>(request.NewState, true, out var newState))
            {
                return new GbccPipelineGrpcResult
                {
                    Success = false,
                    TransactionId = request.TransactionId,
                    ErrorCode = "INVALID_STATE",
                    ErrorMessage = $"Invalid state: {request.NewState}"
                };
            }

            var result = await _orchestration.TransitionStateAsync(
                transaction, newState, request.Trigger, request.Evidence, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TransitionState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TransitionState failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> RunIntelligenceChecks(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _intelligence.RunIntelligenceChecksAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RunIntelligenceChecks failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RunIntelligenceChecks failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> CheckBankConfirmation(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _reconciliation.CheckBankConfirmationAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CheckBankConfirmation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckBankConfirmation failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> ReconcileWithBank(
        ReconcileRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _reconciliation.ReconcileWithBankAsync(
                transaction, request.BankReference, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ReconcileWithBank failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ReconcileWithBank failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> RecordRecognitionEntry(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _ledgerAuthority.RecordRecognitionEntryAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RecordRecognitionEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RecordRecognitionEntry failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> EvaluatePromotion(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _ledgerAuthority.EvaluatePromotionAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "EvaluatePromotion failed");
            throw new RpcException(new Status(StatusCode.Internal, $"EvaluatePromotion failed: {ex.Message}"));
        }
    }

    public override async Task<AuditTrailResponse> GetAuditTrail(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var entries = await _audit.GetAuditTrailAsync(request.TransactionId, context.CancellationToken);
            var response = new AuditTrailResponse
            {
                TransactionId = request.TransactionId,
                EntryCount = entries.Count
            };

            foreach (var entry in entries)
            {
                response.Entries.Add(new AuditEntryMessage
                {
                    AuditId = entry.AuditId,
                    TransactionId = entry.TransactionId,
                    Layer = entry.Layer,
                    Action = entry.Action,
                    Severity = entry.Severity.ToString(),
                    Details = entry.Details,
                    ActorId = entry.ActorId,
                    RecordHash = entry.RecordHash,
                    PreviousRecordHash = entry.PreviousRecordHash,
                    LickSignature = entry.LickSignature,
                    Timestamp = entry.Timestamp.ToString("O")
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetAuditTrail failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAuditTrail failed: {ex.Message}"));
        }
    }

    public override async Task<AuditChainVerifyResponse> VerifyAuditChain(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var isValid = await _audit.VerifyAuditChainAsync(request.TransactionId, context.CancellationToken);
            var entries = await _audit.GetAuditTrailAsync(request.TransactionId, context.CancellationToken);

            return new AuditChainVerifyResponse
            {
                TransactionId = request.TransactionId,
                ChainValid = isValid,
                EntryCount = entries.Count,
                VerifiedAt = DateTime.UtcNow.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "VerifyAuditChain failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyAuditChain failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> EnforceRegulatoryCompliance(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _sovereign.EnforceRegulatoryComplianceAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "EnforceRegulatoryCompliance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"EnforceRegulatoryCompliance failed: {ex.Message}"));
        }
    }

    public override async Task<DashboardSummaryResponse> GetDashboardSummary(
        DashboardRequest request, ServerCallContext context)
    {
        try
        {

            var summary = await _pipeline.GetDashboardSummaryAsync(context.CancellationToken);

            var response = new DashboardSummaryResponse
            {
                TotalTransactions = summary.TotalTransactions,
                RecognitionLedgerCount = summary.RecognitionLedgerCount,
                RecognitionLedgerPending = summary.RecognitionLedgerPending,
                SettlementLedgerCount = summary.SettlementLedgerCount,
                FlaggedCount = summary.FlaggedCount,
                BankPendingCount = summary.BankPendingCount,
                BankConfirmedCount = summary.BankConfirmedCount,
                PromotedCount = summary.PromotedCount,
                HoldCount = summary.HoldCount,
                RejectedCount = summary.RejectedCount,
                GeneratedAt = summary.GeneratedAt.ToString("O")
            };

            foreach (var tx in summary.RecentTransactions)
                response.RecentTransactions.Add(MapToSummaryMessage(tx));
            foreach (var tx in summary.FlaggedTransactions)
                response.FlaggedTransactions.Add(MapToSummaryMessage(tx));
            foreach (var tx in summary.PendingTransactions)
                response.PendingTransactions.Add(MapToSummaryMessage(tx));

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetDashboardSummary failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetDashboardSummary failed: {ex.Message}"));
        }
    }

    public override async Task<TransactionDetailResponse> GetTransactionDetail(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var tx = await _pipeline.GetTransactionDetailAsync(request.TransactionId, context.CancellationToken);
            if (tx == null)
            {
                throw new RpcException(new Status(StatusCode.NotFound,
                    $"Transaction {request.TransactionId} not found"));
            }

            var response = new TransactionDetailResponse
            {
                TransactionId = tx.TransactionId,
                KoreId = tx.KoreId,
                Uetr = tx.Uetr,
                CurrentState = tx.CurrentState.ToString(),
                PreviousState = tx.PreviousState.ToString(),
                Amount = (double)tx.Amount,
                Currency = tx.Currency,
                SenderBankCode = tx.SenderBankCode,
                ReceiverBankCode = tx.ReceiverBankCode,
                IntelligenceOutcome = tx.IntelligenceOutcome.ToString(),
                IntelligenceNotes = tx.IntelligenceNotes,
                BankStatus = tx.BankStatus.ToString(),
                BankReference = tx.BankReference,
                LedgerAssignment = tx.LedgerAssignment.ToString(),
                PromotionDecision = tx.PromotionDecision.ToString(),
                PromotionReason = tx.PromotionReason,
                AuditHash = tx.AuditHash,
                LickSignature = tx.LickSignature,
                IsRegulatoryCompliant = tx.IsRegulatoryCompliant,
                GbccRiskClass = tx.GbccRiskClass.ToString(),
                GbccSlaBreach = tx.GbccSlaBreach,
                AuditEntryCount = tx.AuditEntries.Count,
                CreatedAt = tx.CreatedAt.ToString("O"),
                UpdatedAt = tx.UpdatedAt.ToString("O")
            };

            response.ApplicableFrameworks.AddRange(tx.ApplicableFrameworks);
            response.ComplianceNotes.AddRange(tx.ComplianceNotes);

            foreach (var st in tx.StateTransitions)
            {
                response.StateTransitions.Add(new StateTransitionMessage
                {
                    TransitionId = st.TransitionId,
                    FromState = st.FromState.ToString(),
                    ToState = st.ToState.ToString(),
                    Trigger = st.Trigger,
                    Evidence = st.Evidence,
                    TransitionHash = st.TransitionHash,
                    TransitionedAt = st.TransitionedAt.ToString("O")
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetTransactionDetail failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetTransactionDetail failed: {ex.Message}"));
        }
    }

    public override async Task<GbccPipelineGrpcResult> EnforceSla(
        TransactionIdRequest request, ServerCallContext context)
    {
        try
        {

            var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, context.CancellationToken);
            if (transaction == null)
                return NotFoundResult(request.TransactionId);

            var result = await _gbccAuthority.EnforceSlaAsync(transaction, context.CancellationToken);
            return MapToGrpcResult(result);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "EnforceSla failed");
            throw new RpcException(new Status(StatusCode.Internal, $"EnforceSla failed: {ex.Message}"));
        }
    }

    public override async Task<SlaBreachesResponse> GetSlaBreaches(
        DashboardRequest request, ServerCallContext context)
    {
        try
        {

            var breaches = await _gbccAuthority.GetSlaBreachesAsync(context.CancellationToken);
            var response = new SlaBreachesResponse
            {
                BreachCount = breaches.Count
            };

            foreach (var tx in breaches)
            {
                response.Breaches.Add(new SlaBreachMessage
                {
                    TransactionId = tx.TransactionId,
                    BankCode = tx.ReceiverBankCode,
                    RiskClass = tx.GbccRiskClass.ToString(),
                    HoursElapsed = (int)(DateTime.UtcNow - tx.CreatedAt).TotalHours,
                    SlaMaxHours = 0,
                    EscalationAction = tx.GbccCurrentAction?.ToString() ?? "NONE",
                    CurrentState = tx.CurrentState.ToString()
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetSlaBreaches failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetSlaBreaches failed: {ex.Message}"));
        }
    }

    // Mapping helpers

    private static IngestTransactionRequest MapToIngestRequest(IngestTransactionGrpcRequest grpc)
    {
        var request = new IngestTransactionRequest
        {
            TransactionId = grpc.TransactionId,
            KoreId = grpc.KoreId,
            Uetr = grpc.Uetr,
            Pid = grpc.Pid,
            Ssi = grpc.Ssi,
            VaultId = grpc.VaultId,
            EscrowAddress = grpc.EscrowAddress,
            UllRid = grpc.UllRid,
            Amount = (decimal)grpc.Amount,
            Currency = grpc.Currency,
            SenderBankCode = grpc.SenderBankCode,
            SenderBankBic = grpc.SenderBankBic,
            SenderAccountNumber = grpc.SenderAccountNumber,
            SenderAccountName = grpc.SenderAccountName,
            ReceiverBankCode = grpc.ReceiverBankCode,
            ReceiverBankBic = grpc.ReceiverBankBic,
            ReceiverAccountNumber = grpc.ReceiverAccountNumber,
            ReceiverAccountName = grpc.ReceiverAccountName,
            Corridor = grpc.Corridor,
            RailType = grpc.RailType,
            MessageType = grpc.MessageType,
            Metadata = new Dictionary<string, string>(grpc.Metadata)
        };
        return request;
    }

    private static GbccPipelineGrpcResult MapToGrpcResult(GbccPipelineResult result)
    {
        var grpcResult = new GbccPipelineGrpcResult
        {
            Success = result.Success,
            TransactionId = result.TransactionId,
            CurrentState = result.CurrentState.ToString(),
            Layer = result.Layer,
            Message = result.Message,
            ErrorCode = result.ErrorCode ?? "",
            ErrorMessage = result.ErrorMessage ?? "",
            ProcessedAt = result.ProcessedAt.ToString("O")
        };

        foreach (var kvp in result.Details)
            grpcResult.Details[kvp.Key] = kvp.Value;

        return grpcResult;
    }

    private static TransactionSummaryMessage MapToSummaryMessage(GbccTransactionSummary tx)
    {
        return new TransactionSummaryMessage
        {
            TransactionId = tx.TransactionId,
            CurrentState = tx.CurrentState.ToString(),
            IntelligenceOutcome = tx.IntelligenceOutcome.ToString(),
            BankStatus = tx.BankStatus.ToString(),
            LedgerAssignment = tx.LedgerAssignment.ToString(),
            PromotionDecision = tx.PromotionDecision.ToString(),
            Amount = (double)tx.Amount,
            Currency = tx.Currency,
            Flags = tx.Flags,
            CreatedAt = tx.CreatedAt.ToString("O"),
            UpdatedAt = tx.UpdatedAt.ToString("O")
        };
    }

    private static GbccPipelineGrpcResult NotFoundResult(string transactionId)
    {
        return new GbccPipelineGrpcResult
        {
            Success = false,
            TransactionId = transactionId,
            ErrorCode = "TX_NOT_FOUND",
            ErrorMessage = $"Transaction {transactionId} not found"
        };
    }
}
