using Grpc.Core;
using Google.Protobuf.WellKnownTypes;
using KoreSettlement.Module.Protos;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreSettlement.Module.Services;

public class KoreSettlementGrpcService : KoreSettlement.Module.Protos.KoreSettlementService.KoreSettlementServiceBase
{
    private readonly IKoreSettlementService _service;
    private readonly IRealTimeSettlementService _realTimeSettlement;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreSettlementGrpcService> _logger;

    public KoreSettlementGrpcService(
        IKoreSettlementService service,
        IRealTimeSettlementService realTimeSettlement,
        IAuditTrail auditTrail,
        ILogger<KoreSettlementGrpcService> logger)
    {
        _service = service;
        _realTimeSettlement = realTimeSettlement;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public override async Task<Protos.HealthResponse> GetHealth(Protos.HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new Protos.HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }

    public override async Task<Protos.SettlementResponse> ProcessSettlement(Protos.SettlementRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.ProcessSettlement.Started", new
        {
            requestId = request.RequestId,
            transactionKoreId = request.TransactionKoreId,
            amount = request.Amount,
            settlementRail = request.SettlementRail
        });

        try
        {
            var result = await _realTimeSettlement.ProcessSettlementAsync(request);

            var response = new Protos.SettlementResponse
            {
                Success = result.Success,
                SettlementId = result.SettlementKoreId,
                SettlementKoreId = result.SettlementKoreId,
                TransactionKoreId = result.TransactionKoreId,
                Status = result.Status,
                Message = result.Success ? "Settlement processed successfully" : "Settlement failed",
                FinalityTimeSeconds = result.FinalityTimeSeconds,
                BlockchainTxHash = result.BlockchainTxHash ?? "",
                SwiftReference = result.SwiftReference ?? "",
                FedwireReference = result.FedwireReference ?? "",
                ActualCost = result.ActualCost,
                SettlementTimestamp = result.SettlementTimestamp
            };

            await _auditTrail.LogAsync("KoreSettlementGrpc.ProcessSettlement.Completed", new
            {
                requestId = request.RequestId,
                settlementId = response.SettlementId,
                success = response.Success,
                status = response.Status.ToString()
            });

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing settlement for request {RequestId}", request.RequestId);
            await _auditTrail.LogAsync("KoreSettlementGrpc.ProcessSettlement.Error", new
            {
                requestId = request.RequestId,
                error = ex.Message
            });

            return new Protos.SettlementResponse
            {
                Success = false,
                Message = $"Settlement processing failed: {ex.Message}",
                Status = Protos.SettlementStatus.Failed
            };
        }
    }

    public override async Task<Protos.SettlementStatusResponse> GetSettlementStatus(Protos.SettlementStatusRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.GetSettlementStatus", new
        {
            paymentId = request.PaymentId,
            settlementKoreId = request.SettlementKoreId
        });

        var result = await _realTimeSettlement.GetSettlementStatusAsync(request);

        return new Protos.SettlementStatusResponse
        {
            PaymentId = request.PaymentId,
            SettlementKoreId = result.SettlementKoreId,
            Status = result.Status,
            CurrentStep = result.CurrentStep,
            ProgressPercentage = result.ProgressPercentage,
            LastUpdated = Timestamp.FromDateTime(DateTime.UtcNow)
        };
    }

    public override async Task<Protos.FinalityResponse> CalculateFinality(Protos.FinalityRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.CalculateFinality", new
        {
            transactionId = request.TransactionId,
            transactionValue = request.TransactionValue
        });

        var result = await _realTimeSettlement.CalculateFinalityAsync(request);

        var response = new Protos.FinalityResponse
        {
            IsFinal = result.FinalityTimeSeconds < 60,
            Confirmations = (int)(result.FinalityTimeSeconds / 10),
            Status = result.FinalityTimeSeconds < 60 ? "FINAL" : "PENDING",
            FinalityTimeSeconds = result.FinalityTimeSeconds,
            CalculationFormula = result.CalculationFormula
        };
        response.Factors.AddRange(result.Factors);

        return response;
    }

    public override async Task<Protos.ValidationResponse> ValidateSettlementPath(Protos.ValidationRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.ValidateSettlementPath", new
        {
            transactionId = request.TransactionId,
            settlementRail = request.SettlementRail,
            amount = request.Amount
        });

        var result = await _realTimeSettlement.ValidateSettlementPathAsync(request);

        var response = new Protos.ValidationResponse
        {
            IsValid = result.IsValid,
            Message = result.ValidationMessage,
            ValidationMessage = result.ValidationMessage,
            EstimatedTimeSeconds = result.EstimatedTimeSeconds,
            EstimatedCost = result.EstimatedCost
        };
        response.Requirements.AddRange(result.Requirements);

        return response;
    }

    public override async Task<Protos.MT910Response> IssueMT910(Protos.MT910Request request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.IssueMT910", new
        {
            transactionId = request.TransactionId,
            receiverBic = request.ReceiverBic,
            orderingInstitution = request.OrderingInstitution
        });

        var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                          Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

        if (isProduction)
        {
            throw new InvalidOperationException(
                "PRODUCTION ERROR: IssueMT910 requires real SWIFT integration. " +
                "Mock MT910 message generation is not allowed in production. " +
                "Configure SWIFT Alliance gateway for real MT910 issuance.");
        }

        // NON-PRODUCTION ONLY: Generate placeholder MT910 for development/testing
        _logger.LogWarning("NON-PRODUCTION: Generating placeholder MT910 message for development/testing");
        
        var mt910 = new Protos.MT910
        {
            MessageId = $"MT910-{Guid.NewGuid():N}",
            ReceiverBic = request.ReceiverBic,
            OrderingInstitution = request.OrderingInstitution,
            LinkedTxId = request.TransactionId,
            Timestamp = Timestamp.FromDateTime(DateTime.UtcNow),
            Status = Protos.SettlementStatus.Completed,
            TransactionHash = $"0x{Guid.NewGuid():N}",
            ComplianceId = $"COMP-{Guid.NewGuid():N}",
            RegulatoryCode = "SWIFT-MT910",
            SettlementReference = $"SREF-{DateTime.UtcNow:yyyyMMddHHmmss}"
        };
        mt910.AuditTrail.Add($"MT910 issued at {DateTime.UtcNow:O}");
        mt910.AuditTrail.Add($"Receiver BIC: {request.ReceiverBic}");
        mt910.AuditTrail.Add($"Ordering Institution: {request.OrderingInstitution}");
        mt910.AuditTrail.Add("WARNING: This is a non-production placeholder MT910");

        return new Protos.MT910Response
        {
            Success = true,
            Message = "MT910 confirmation message issued successfully (NON-PRODUCTION)",
            Mt910 = mt910
        };
    }

    public override async Task<Protos.PaymentInitiationResponse> InitiatePayment(Protos.PaymentInitiationRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.InitiatePayment", new
        {
            paymentId = request.PaymentId,
            amount = request.Amount,
            sourceAccount = request.SourceAccount,
            destinationAccount = request.DestinationAccount,
            paymentMethod = request.PaymentMethod.ToString()
        });

        var paymentId = string.IsNullOrEmpty(request.PaymentId) ? $"PAY-{Guid.NewGuid():N}" : request.PaymentId;

        return new Protos.PaymentInitiationResponse
        {
            Success = true,
            PaymentId = paymentId,
            Status = "INITIATED",
            ApprovalUrl = $"https://api.korenet.cloud/settlement/approve/{paymentId}",
            ClientSecret = $"cs_{Guid.NewGuid():N}",
            ExpiresAt = Timestamp.FromDateTime(DateTime.UtcNow.AddHours(24))
        };
    }

    public override async Task<Protos.SettlementBatchResponse> ProcessSettlementBatch(Protos.SettlementBatchRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.ProcessSettlementBatch", new
        {
            batchId = request.BatchId,
            paymentCount = request.Payments.Count,
            settlementReference = request.SettlementReference
        });

        var batchId = string.IsNullOrEmpty(request.BatchId) ? $"BATCH-{Guid.NewGuid():N}" : request.BatchId;
        var results = new List<Protos.PaymentInitiationResponse>();
        var successCount = 0;
        var failCount = 0;

        foreach (var payment in request.Payments)
        {
            try
            {
                var result = await InitiatePayment(payment, context);
                results.Add(result);
                if (result.Success) successCount++;
                else failCount++;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing payment {PaymentId} in batch {BatchId}", payment.PaymentId, batchId);
                results.Add(new Protos.PaymentInitiationResponse
                {
                    Success = false,
                    PaymentId = payment.PaymentId,
                    Status = "FAILED",
                    ErrorMessage = ex.Message
                });
                failCount++;
            }
        }

        var response = new Protos.SettlementBatchResponse
        {
            Success = failCount == 0,
            BatchId = batchId,
            SuccessfulPayments = successCount,
            FailedPayments = failCount,
            SettlementJournal = System.Text.Json.JsonSerializer.Serialize(new
            {
                batchId,
                processedAt = DateTime.UtcNow,
                totalPayments = request.Payments.Count,
                successful = successCount,
                failed = failCount
            })
        };
        response.Results.AddRange(results);

        return response;
    }

    public override async Task<Empty> HandleSettlementWebhook(Protos.SettlementWebhook request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.HandleSettlementWebhook", new
        {
            eventId = request.EventId,
            eventType = request.EventType,
            paymentId = request.PaymentId,
            status = request.Status.ToString()
        });

        _logger.LogInformation("Received settlement webhook: EventId={EventId}, EventType={EventType}, PaymentId={PaymentId}, Status={Status}",
            request.EventId, request.EventType, request.PaymentId, request.Status);

        return new Empty();
    }
}
