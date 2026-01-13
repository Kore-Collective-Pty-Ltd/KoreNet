using System;
using System.Threading.Tasks;
using Google.Protobuf.WellKnownTypes;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Grpc;

namespace Sentinel.ForceClear.Application.Services;

/// <summary>
/// gRPC service implementation for Sentinel Force Clear
/// </summary>
public class SentinelForceClearGrpcService : SentinelForceClearService.SentinelForceClearServiceBase
{
    private readonly ILogger<SentinelForceClearGrpcService> _logger;
    private readonly ISentinelForceClearService _sentinelService;

    public SentinelForceClearGrpcService(
        ILogger<SentinelForceClearGrpcService> logger,
        ISentinelForceClearService sentinelService)
    {
        _logger = logger;
        _sentinelService = sentinelService;
    }

    /// <summary>
    /// Evaluate a fund event for suppression triggers
    /// </summary>
    public override async Task<EvaluateResponse> Evaluate(EvaluateRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC Evaluate called for event {EventId}, bank {BankName}", request.EventId, request.BankName);

        try
        {
            // Convert gRPC request to domain model
            var fundEvent = new FundEvent
            {
                EventId = request.EventId,
                BankName = request.BankName,
                AccountNumber = request.AccountNumber,
                AccountType = (Domain.Models.AccountType)request.AccountType,
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Trn = request.Trn,
                Amount = (decimal)request.Amount,
                Currency = request.Currency,
                InternalLedgerRecognition = request.InternalLedgerRecognition,
                CustomerVisible = request.CustomerVisible,
                Posted = request.Posted,
                Spendable = request.Spendable,
                RestrictionFlag = request.RestrictionFlag,
                RestrictionReason = request.RestrictionReason,
                Status = request.Status,
                LegalBasisDocumented = request.LegalBasisDocumented,
                RestrictionAppliedAcrossUnrelatedAccounts = request.RestrictionAppliedAcrossUnrelatedAccounts,
                RestrictionAppliedAcrossCustodians = request.RestrictionAppliedAcrossCustodians,
                InternalRecognitionTime = request.InternalRecognitionTime?.ToDateTime(),
                PostingTime = request.PostingTime?.ToDateTime(),
                CorrelationId = request.CorrelationId
            };

            // Evaluate
            var result = await _sentinelService.EvaluateAsync(fundEvent);

            // Convert to gRPC response
            var response = new EvaluateResponse
            {
                Success = result.Success,
                DecisionId = result.DecisionId,
                Classification = (Grpc.ClassificationType)result.Classification,
                Outcome = (Grpc.OutcomeType)result.Outcome,
                FundStatus = (Grpc.FundStatus)result.FundStatus,
                EvidenceHash = result.EvidenceHash,
                ErrorMessage = result.ErrorMessage ?? string.Empty,
                EvaluatedAt = Timestamp.FromDateTime(DateTime.UtcNow)
            };

            response.TriggeredRules.AddRange(result.TriggeredRules);
            response.RequiredActions.AddRange(result.RequiredActions.Select(a => (Grpc.ClearanceAction)a));

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC Evaluate");
            return new EvaluateResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Append evidence record to the tamper-evident log
    /// </summary>
    public override async Task<AppendEvidenceResponse> AppendEvidence(AppendEvidenceRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC AppendEvidence called for decision {DecisionId}", request.DecisionId);

        try
        {
            var result = await _sentinelService.AppendEvidenceAsync(
                request.DecisionId,
                request.EventId,
                request.EvidenceType,
                request.Payload.ToByteArray(),
                request.ContentType);

            return new AppendEvidenceResponse
            {
                Success = result.Success,
                EvidenceId = result.EvidenceId,
                Hash = result.Hash,
                PrevHash = result.PrevHash,
                SequenceNumber = result.SequenceNumber,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC AppendEvidence");
            return new AppendEvidenceResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Package evidence for regulator submission
    /// </summary>
    public override async Task<PackageEvidenceResponse> PackageEvidence(PackageEvidenceRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC PackageEvidence called for decision {DecisionId}", request.DecisionId);

        try
        {
            var package = await _sentinelService.PackageEvidenceAsync(
                request.DecisionId,
                request.IncludePdfLayout,
                request.IncludeZip);

            var response = new PackageEvidenceResponse
            {
                Success = true,
                PackageId = package.PackageId,
                PackageHash = package.PackageHash
            };

            // Add JSON content
            var jsonContent = System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(package);
            response.JsonContent = Google.Protobuf.ByteString.CopyFrom(jsonContent);

            // Add PDF layout JSON if requested
            if (request.IncludePdfLayout)
            {
                var pdfLayoutJson = package.GeneratePdfLayoutJson();
                response.PdfLayoutJson = Google.Protobuf.ByteString.CopyFrom(System.Text.Encoding.UTF8.GetBytes(pdfLayoutJson));
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC PackageEvidence");
            return new PackageEvidenceResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Dispatch clearance commands to bank adapters
    /// </summary>
    public override async Task<DispatchClearanceResponse> DispatchClearance(DispatchClearanceRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC DispatchClearance called for decision {DecisionId}", request.DecisionId);

        try
        {
            var actions = request.Actions.Select(a => (Domain.Models.ClearanceAction)a).ToList();

            var result = await _sentinelService.DispatchClearanceAsync(
                request.DecisionId,
                request.BankName,
                request.AccountNumber,
                actions,
                request.LickSignature,
                request.UserApprovalId);

            var response = new DispatchClearanceResponse
            {
                Success = result.Success,
                ClearanceId = result.ClearanceId,
                Outcome = (Grpc.OutcomeType)result.Outcome,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };

            // Add action results
            foreach (var actionResult in result.ActionResults)
            {
                response.ActionResults.Add(new Grpc.ActionResult
                {
                    Action = (Grpc.ClearanceAction)actionResult.Action,
                    Success = actionResult.Success,
                    AdapterAck = actionResult.AdapterAck,
                    ErrorMessage = actionResult.ErrorMessage ?? string.Empty
                });
            }

            // Add refusal record if present
            if (result.RefusalRecord != null)
            {
                response.RefusalRecord = new Grpc.RefusalRecord
                {
                    RefusalId = result.RefusalRecord.RefusalId,
                    DecisionMaker = result.RefusalRecord.DecisionMaker,
                    Department = result.RefusalRecord.Department,
                    LegalBasisCitation = result.RefusalRecord.LegalBasisCitation,
                    Duration = result.RefusalRecord.Duration,
                    Scope = result.RefusalRecord.Scope,
                    RegulatoryEscalationReady = result.RefusalRecord.RegulatoryEscalationReady,
                    RefusedAt = Timestamp.FromDateTime(result.RefusalRecord.RefusedAt)
                };
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC DispatchClearance");
            return new DispatchClearanceResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Get decision by ID
    /// </summary>
    public override async Task<GetDecisionResponse> GetDecision(GetDecisionRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC GetDecision called for {DecisionId}", request.DecisionId);

        try
        {
            var decision = await _sentinelService.GetDecisionAsync(request.DecisionId);

            if (decision == null)
            {
                return new GetDecisionResponse
                {
                    Success = false,
                    ErrorMessage = $"Decision not found: {request.DecisionId}"
                };
            }

            var response = new GetDecisionResponse
            {
                Success = true,
                DecisionId = decision.Id,
                EventId = decision.EventId,
                Classification = (Grpc.ClassificationType)decision.Classification,
                Outcome = (Grpc.OutcomeType)decision.Outcome,
                FundStatus = (Grpc.FundStatus)decision.FundStatus,
                ClearanceId = decision.ClearanceId ?? string.Empty,
                CreatedAt = Timestamp.FromDateTime(decision.CreatedAt),
                UpdatedAt = Timestamp.FromDateTime(decision.UpdatedAt)
            };

            response.TriggeredRules.AddRange(decision.TriggeredRules);
            response.EvidenceIds.AddRange(decision.EvidenceIds);

            if (decision.RefusalRecord != null)
            {
                response.RefusalRecord = new Grpc.RefusalRecord
                {
                    RefusalId = decision.RefusalRecord.RefusalId,
                    DecisionMaker = decision.RefusalRecord.DecisionMaker,
                    Department = decision.RefusalRecord.Department,
                    LegalBasisCitation = decision.RefusalRecord.LegalBasisCitation,
                    Duration = decision.RefusalRecord.Duration,
                    Scope = decision.RefusalRecord.Scope,
                    RegulatoryEscalationReady = decision.RefusalRecord.RegulatoryEscalationReady,
                    RefusedAt = Timestamp.FromDateTime(decision.RefusalRecord.RefusedAt)
                };
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC GetDecision");
            return new GetDecisionResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Get merkle root for a time period
    /// </summary>
    public override async Task<GetMerkleRootResponse> GetMerkleRoot(GetMerkleRootRequest request, ServerCallContext context)
    {
        _logger.LogInformation("gRPC GetMerkleRoot called for period {PeriodStart} to {PeriodEnd}",
            request.PeriodStart?.ToDateTime(), request.PeriodEnd?.ToDateTime());

        try
        {
            var periodStart = request.PeriodStart?.ToDateTime() ?? DateTime.UtcNow.AddHours(-1);
            var periodEnd = request.PeriodEnd?.ToDateTime() ?? DateTime.UtcNow;

            var merkleRoot = await _sentinelService.GetMerkleRootAsync(periodStart, periodEnd);

            if (merkleRoot == null)
            {
                return new GetMerkleRootResponse
                {
                    Success = false,
                    ErrorMessage = "Merkle root not found for the specified period"
                };
            }

            return new GetMerkleRootResponse
            {
                Success = true,
                MerkleRoot = merkleRoot.MerkleRoot,
                EvidenceCount = merkleRoot.EvidenceCount,
                PeriodStart = Timestamp.FromDateTime(merkleRoot.PeriodStart),
                PeriodEnd = Timestamp.FromDateTime(merkleRoot.PeriodEnd)
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in gRPC GetMerkleRoot");
            return new GetMerkleRootResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}
