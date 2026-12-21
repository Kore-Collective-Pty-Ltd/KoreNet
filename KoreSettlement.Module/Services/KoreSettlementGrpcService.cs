using Grpc.Core;
using Google.Protobuf.WellKnownTypes;
using KoreSettlement.Module.Protos;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreSettlement.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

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
        try
        {

            var health = await _service.GetHealthAsync();
            return new Protos.HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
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
            throw;
        }
    }

    public override async Task<Protos.SettlementStatusResponse> GetSettlementStatus(Protos.SettlementStatusRequest request, ServerCallContext context)
    {
        try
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
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetSettlementStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetSettlementStatus failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.FinalityResponse> CalculateFinality(Protos.FinalityRequest request, ServerCallContext context)
    {
        try
        {

            await _auditTrail.LogAsync("KoreSettlementGrpc.CalculateFinality", new
            {
                transactionId = request.TransactionId,
                transactionValue = request.TransactionValue
            });

            var result = await _realTimeSettlement.CalculateFinalityAsync(request);

            var response = new Protos.FinalityResponse
            {
                // TRUTH CONTROL: pass through the evidence-based values — the inner
                // service reports ESTIMATED/IsFinal=false since a formula is not proof.
                IsFinal = result.IsFinal,
                Confirmations = result.Confirmations,
                Status = result.Status,
                FinalityTimeSeconds = result.FinalityTimeSeconds,
                CalculationFormula = result.CalculationFormula
            };
            response.Factors.AddRange(result.Factors);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CalculateFinality failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CalculateFinality failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ValidationResponse> ValidateSettlementPath(Protos.ValidationRequest request, ServerCallContext context)
    {
        try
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
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ValidateSettlementPath failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateSettlementPath failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.MT910Response> IssueMT910(Protos.MT910Request request, ServerCallContext context)
    {
        try
        {

            await _auditTrail.LogAsync("KoreSettlementGrpc.IssueMT910", new
            {
                transactionId = request.TransactionId,
                receiverBic = request.ReceiverBic,
                orderingInstitution = request.OrderingInstitution
            });

            // TRUTH CONTROL: this endpoint previously FABRICATED an MT910 — generated a
            // messageId, a "SWIFT-…" transaction hash, a compliance id, marked the message
            // Status=Completed and reported "issued successfully via SWIFT Alliance
            // Gateway" without any gateway call being made. An MT910 is a bank credit
            // advice: claiming issuance without transmission is a false completion claim.
            // No SWIFT Alliance channel is injected here — fail closed.
            var decision = Common.Fabric.SettlementTruth.PaymentTruthControls.FailClosed(
                scope: "CreditAdviceIssuance",
                evidenceRef: string.Empty,
                decider: "KORE_SETTLEMENT_GRPC",
                reason: $"blocked: swift-alliance-gateway — no SWIFT transmission channel is wired to IssueMT910 for transaction {request.TransactionId}; no MT910 was generated or sent.");

            await _auditTrail.LogAsync("MT910.Issuance.Blocked", new
            {
                receiverBic = request.ReceiverBic,
                orderingInstitution = request.OrderingInstitution,
                transactionId = request.TransactionId,
                decision.DecisionRecordId,
                Decision = decision.Decision.ToString(),
                decision.Reason,
                blockedDependency = "swift-alliance-gateway"
            });

            return new Protos.MT910Response
            {
                Success = false,
                Message = "blocked: swift-alliance-gateway — no live SWIFT Alliance channel is wired; no MT910 was transmitted. " +
                          $"Decision {decision.DecisionRecordId}."
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "IssueMT910 failed");
            throw new RpcException(new Status(StatusCode.Internal, $"IssueMT910 failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.PaymentInitiationResponse> InitiatePayment(Protos.PaymentInitiationRequest request, ServerCallContext context)
    {
        try
        {

            await _auditTrail.LogAsync("KoreSettlementGrpc.InitiatePayment", new
            {
                paymentId = request.PaymentId,
                amount = request.Amount,
                sourceAccount = request.SourceAccount,
                destinationAccount = request.DestinationAccount,
                paymentMethod = request.PaymentMethod.ToString()
            });

            // TRUTH CONTROL: previously fabricated a payment id, approval URL and client
            // secret and claimed Success — nothing was persisted or routed. No payment
            // initiation pipeline is wired here — fail closed.
            var decision = Common.Fabric.SettlementTruth.PaymentTruthControls.FailClosed(
                scope: "PaymentInitiation",
                evidenceRef: string.Empty,
                decider: "KORE_SETTLEMENT_GRPC",
                reason: $"blocked: payment-initiation-pipeline — no initiation channel is wired for payment {request.PaymentId}; nothing was initiated.");

            await _auditTrail.LogAsync("InitiatePayment.Blocked", new
            {
                paymentId = request.PaymentId,
                decision.DecisionRecordId,
                Decision = decision.Decision.ToString(),
                decision.Reason,
                blockedDependency = "payment-initiation-pipeline"
            });

            return new Protos.PaymentInitiationResponse
            {
                Success = false,
                PaymentId = request.PaymentId,
                Status = "BLOCKED",
                ErrorMessage = "blocked: payment-initiation-pipeline — no initiation channel is wired; the payment was not initiated. " +
                               $"Decision {decision.DecisionRecordId}."
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "InitiatePayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"InitiatePayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.SettlementBatchResponse> ProcessSettlementBatch(Protos.SettlementBatchRequest request, ServerCallContext context)
    {
        await _auditTrail.LogAsync("KoreSettlementGrpc.ProcessSettlementBatch", new
        {
            batchId = request.BatchId,
            paymentCount = request.Payments.Count,
            settlementReference = request.SettlementReference
        });

        var batchId = $"BATCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
        try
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
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "HandleSettlementWebhook failed");
            throw new RpcException(new Status(StatusCode.Internal, $"HandleSettlementWebhook failed: {ex.Message}"));
        }
    }
}
