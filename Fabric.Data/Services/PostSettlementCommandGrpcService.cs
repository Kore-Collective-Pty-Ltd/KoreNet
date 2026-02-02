using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities.PostSettlement;
using Fabric.Data.Protos.PostSettlement;

namespace Fabric.Data.Services
{
    [AllowAnonymous]
    public class PostSettlementCommandGrpcService : PaymentCommandService.PaymentCommandServiceBase
    {
        private readonly ILogger<PostSettlementCommandGrpcService> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _lickEndpoint;

        public PostSettlementCommandGrpcService(
            ILogger<PostSettlementCommandGrpcService> logger,
            FabricDbContext dbContext,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _dbContext = dbContext;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
            _lickEndpoint = configuration["Lick:Endpoint"] ?? "https://lick.korenet.cloud";
        }

        public override async Task<IngestBankAckResponse> IngestBankAck(
            IngestBankAckRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Ingesting bank ACK for payment {PaymentId}, role: {BankRole}, status: {AckStatus}",
                    request.PaymentId, request.BankRole, request.AckStatus);

                if (!Guid.TryParse(request.PaymentId, out var paymentId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid PaymentId format"));
                }

                var payment = await _dbContext.Payments
                    .FirstOrDefaultAsync(p => p.Id == paymentId, context.CancellationToken);

                if (payment == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Payment {request.PaymentId} not found"));
                }

                var payloadHash = ComputePayloadHash(request.RawPayload);

                var existingAck = await _dbContext.BankAcks
                    .FirstOrDefaultAsync(a => a.RawPayloadHash == payloadHash, context.CancellationToken);

                if (existingAck != null)
                {
                    _logger.LogWarning("Duplicate bank ACK detected for payment {PaymentId}, hash: {Hash}",
                        request.PaymentId, payloadHash);
                    return new IngestBankAckResponse
                    {
                        Success = true,
                        AckId = existingAck.Id.ToString(),
                        PayloadHash = payloadHash,
                        StateChanged = false,
                        ErrorMessage = "Duplicate ACK - already ingested"
                    };
                }

                var bankAck = new BankAckEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = paymentId,
                    BankRole = MapBankRoleToString(request.BankRole),
                    BankName = request.BankName,
                    Swift = request.Swift,
                    AckStatus = MapAckStatusToString(request.AckStatus),
                    AckRef = request.AckRef,
                    AckAt = DateTime.TryParse(request.AckAt, out var ackAt) ? ackAt : DateTime.UtcNow,
                    RawPayloadHash = payloadHash,
                    CreatedAt = DateTime.UtcNow
                };

                _dbContext.BankAcks.Add(bankAck);

                var (stateChanged, newState, shouldFreeze) = await ReclassifyPaymentAsync(payment, context.CancellationToken);

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Bank ACK {AckId} ingested for payment {PaymentId}, state changed: {StateChanged}",
                    bankAck.Id, request.PaymentId, stateChanged);

                return new IngestBankAckResponse
                {
                    Success = true,
                    AckId = bankAck.Id.ToString(),
                    PayloadHash = payloadHash,
                    StateChanged = stateChanged,
                    NewState = MapPaymentState(newState),
                    PaymentFrozen = shouldFreeze
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting bank ACK for payment {PaymentId}", request.PaymentId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to ingest bank ACK: {ex.Message}"));
            }
        }

        public override async Task<IngestSettlementConfirmationResponse> IngestSettlementConfirmation(
            IngestSettlementConfirmationRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Ingesting settlement confirmation for payment {PaymentId}, clearing system: {ClearingSystem}",
                    request.PaymentId, request.ClearingSystem);

                if (!Guid.TryParse(request.PaymentId, out var paymentId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid PaymentId format"));
                }

                var payment = await _dbContext.Payments
                    .FirstOrDefaultAsync(p => p.Id == paymentId, context.CancellationToken);

                if (payment == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Payment {request.PaymentId} not found"));
                }

                var payloadHash = ComputePayloadHash(request.RawPayload);

                var existingConfirmation = await _dbContext.SettlementConfirmations
                    .FirstOrDefaultAsync(s => s.RawPayloadHash == payloadHash, context.CancellationToken);

                if (existingConfirmation != null)
                {
                    _logger.LogWarning("Duplicate settlement confirmation detected for payment {PaymentId}, hash: {Hash}",
                        request.PaymentId, payloadHash);
                    return new IngestSettlementConfirmationResponse
                    {
                        Success = true,
                        ConfirmationId = existingConfirmation.Id.ToString(),
                        PayloadHash = payloadHash,
                        StateChanged = false,
                        ErrorMessage = "Duplicate confirmation - already ingested"
                    };
                }

                var confirmation = new SettlementConfirmationEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = paymentId,
                    ClearingSystem = MapClearingSystemToString(request.ClearingSystem),
                    ClearingRef = request.ClearingRef,
                    ConfirmedAt = DateTime.TryParse(request.ConfirmedAt, out var confirmedAt) ? confirmedAt : DateTime.UtcNow,
                    Status = MapSettlementStatusToString(request.Status),
                    RawPayloadHash = payloadHash,
                    Source = request.Source,
                    CreatedAt = DateTime.UtcNow
                };

                _dbContext.SettlementConfirmations.Add(confirmation);

                var (stateChanged, newState, shouldFreeze) = await ReclassifyPaymentAsync(payment, context.CancellationToken);

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Settlement confirmation {ConfirmationId} ingested for payment {PaymentId}, state changed: {StateChanged}",
                    confirmation.Id, request.PaymentId, stateChanged);

                return new IngestSettlementConfirmationResponse
                {
                    Success = true,
                    ConfirmationId = confirmation.Id.ToString(),
                    PayloadHash = payloadHash,
                    StateChanged = stateChanged,
                    NewState = MapPaymentState(newState),
                    PaymentFrozen = shouldFreeze
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting settlement confirmation for payment {PaymentId}", request.PaymentId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to ingest settlement confirmation: {ex.Message}"));
            }
        }

        public override async Task<IngestPostingVisibilityResponse> IngestPostingVisibility(
            IngestPostingVisibilityRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Ingesting posting visibility for payment {PaymentId}, visible: {IsVisible}",
                    request.PaymentId, request.IsCustomerVisible);

                if (!Guid.TryParse(request.PaymentId, out var paymentId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid PaymentId format"));
                }

                var payment = await _dbContext.Payments
                    .FirstOrDefaultAsync(p => p.Id == paymentId, context.CancellationToken);

                if (payment == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Payment {request.PaymentId} not found"));
                }

                var visibility = new PostingVisibilityEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = paymentId,
                    IsCustomerVisible = request.IsCustomerVisible,
                    AvailableBalanceIndicated = request.AvailableBalanceIndicated,
                    LastCheckedAt = DateTime.UtcNow,
                    HoldCode = string.IsNullOrEmpty(request.HoldCode) ? null : request.HoldCode,
                    HoldReason = string.IsNullOrEmpty(request.HoldReason) ? null : request.HoldReason,
                    OpsTicket = string.IsNullOrEmpty(request.OpsTicket) ? null : request.OpsTicket,
                    Notes = string.IsNullOrEmpty(request.Notes) ? null : request.Notes,
                    CreatedAt = DateTime.UtcNow
                };

                _dbContext.PostingVisibilities.Add(visibility);

                var previousVisibilityState = payment.VisibilityState;
                var newVisibilityState = DetermineVisibilityState(visibility);
                var visibilityStateChanged = previousVisibilityState != newVisibilityState;

                payment.VisibilityState = newVisibilityState;

                bool triggerArmed = false;
                Guid? triggerId = null;

                if (payment.CurrentState == "SETTLED_CONFIRMED" && !request.IsCustomerVisible)
                {
                    payment.CurrentState = "SETTLED_POST_CREDIT_PENDING";

                    var trigger = new PostSettlementTriggerEntity
                    {
                        Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                        PaymentId = paymentId,
                        TriggerType = "POST_CREDIT_VISIBILITY_MONITOR",
                        Status = "ARMED",
                        ArmedAt = DateTime.UtcNow,
                        SlaDeadline = DateTime.UtcNow.Date.AddDays(1).AddSeconds(-1),
                        Severity = "HIGH",
                        CreatedAt = DateTime.UtcNow
                    };

                    _dbContext.PostSettlementTriggers.Add(trigger);
                    triggerArmed = true;
                    triggerId = trigger.Id;
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Posting visibility {VisibilityId} ingested for payment {PaymentId}",
                    visibility.Id, request.PaymentId);

                return new IngestPostingVisibilityResponse
                {
                    Success = true,
                    VisibilityId = visibility.Id.ToString(),
                    StateChanged = visibilityStateChanged,
                    NewVisibilityState = MapVisibilityState(newVisibilityState),
                    TriggerArmed = triggerArmed,
                    TriggerId = triggerId?.ToString() ?? ""
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting posting visibility for payment {PaymentId}", request.PaymentId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to ingest posting visibility: {ex.Message}"));
            }
        }

        public override async Task<RequestRerunResponse> RequestRerun(
            RequestRerunRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Processing rerun request for KoreId {KoreId} by actor {Actor}",
                    request.KoreId, request.Actor);

                if (!Guid.TryParse(request.KoreId, out var koreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid KoreId format"));
                }

                var payment = await _dbContext.Payments
                    .FirstOrDefaultAsync(p => p.KoreId == koreId, context.CancellationToken);

                if (payment == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Payment with KoreId {request.KoreId} not found"));
                }

                if (payment.IsFrozen)
                {
                    _logger.LogWarning("Rerun request rejected for frozen payment {PaymentId}", payment.Id);

                    var evidenceIds = await GetPaymentEvidenceIdsAsync(payment.Id, context.CancellationToken);

                    return new RequestRerunResponse
                    {
                        Success = false,
                        Allowed = false,
                        RejectionCode = "SETTLED_FROZEN_NO_RERUN",
                        RejectionMessage = $"Payment {request.KoreId} is frozen in state {payment.CurrentState}. " +
                            $"Rerun is not allowed for settled transactions. Freeze reason: {payment.FreezeReason}",
                        EvidenceIds = { evidenceIds.Select(id => id.ToString()) }
                    };
                }

                var allowedStates = new[] { "REJECTED", "RETURNED", "FAILED" };
                if (!allowedStates.Contains(payment.CurrentState))
                {
                    return new RequestRerunResponse
                    {
                        Success = false,
                        Allowed = false,
                        RejectionCode = "INVALID_STATE_FOR_RERUN",
                        RejectionMessage = $"Rerun is only allowed for payments in states: {string.Join(", ", allowedStates)}. " +
                            $"Current state: {payment.CurrentState}"
                    };
                }

                var lickVerified = await VerifyLickSignatureAsync(request.LickSignatureToken, payment.Id, "RERUN", context.CancellationToken);

                if (!lickVerified)
                {
                    return new RequestRerunResponse
                    {
                        Success = false,
                        Allowed = false,
                        LickVerified = false,
                        RejectionCode = "LICK_VERIFICATION_REQUIRED",
                        RejectionMessage = "LICK signature verification is required for rerun operations"
                    };
                }

                if (!request.SupervisorOverride)
                {
                    return new RequestRerunResponse
                    {
                        Success = false,
                        Allowed = false,
                        LickVerified = true,
                        RejectionCode = "SUPERVISOR_OVERRIDE_REQUIRED",
                        RejectionMessage = "Supervisor override is required for rerun operations"
                    };
                }

                var rerunRequestId = new Guid(RandomNumberGenerator.GetBytes(16));

                var transition = new PaymentStateTransitionEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = payment.Id,
                    FromState = payment.CurrentState,
                    ToState = "INITIATED",
                    Trigger = "RERUN_REQUEST",
                    Actor = request.Actor,
                    At = DateTime.UtcNow,
                    CorrelationId = Guid.TryParse(request.CorrelationId, out var corrId) ? corrId : new Guid(RandomNumberGenerator.GetBytes(16))
                };

                _dbContext.PaymentStateTransitions.Add(transition);

                payment.CurrentState = "INITIATED";
                payment.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Rerun request {RerunRequestId} approved for payment {PaymentId}",
                    rerunRequestId, payment.Id);

                return new RequestRerunResponse
                {
                    Success = true,
                    Allowed = true,
                    RerunRequestId = rerunRequestId.ToString(),
                    LickVerified = true
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing rerun request for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to process rerun request: {ex.Message}"));
            }
        }

        public override async Task<ResolveTriggerResponse> ResolveTrigger(
            ResolveTriggerRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Processing trigger resolution for trigger {TriggerId} by actor {Actor}",
                    request.TriggerId, request.Actor);

                if (!Guid.TryParse(request.TriggerId, out var triggerId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid TriggerId format"));
                }

                var trigger = await _dbContext.PostSettlementTriggers
                    .FirstOrDefaultAsync(t => t.Id == triggerId, context.CancellationToken);

                if (trigger == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Trigger {request.TriggerId} not found"));
                }

                if (trigger.Status == "RESOLVED")
                {
                    return new ResolveTriggerResponse
                    {
                        Success = true,
                        TriggerId = trigger.Id.ToString(),
                        LickVerified = trigger.LickVerified,
                        LickSignatureId = trigger.LickSignatureId?.ToString() ?? "",
                        ResolvedAt = trigger.ResolvedAt?.ToString("o") ?? "",
                        ErrorMessage = "Trigger already resolved"
                    };
                }

                var lickVerified = await VerifyLickSignatureAsync(request.LickSignatureToken, triggerId, "RESOLVE_TRIGGER", context.CancellationToken);

                if (!lickVerified)
                {
                    return new ResolveTriggerResponse
                    {
                        Success = false,
                        TriggerId = trigger.Id.ToString(),
                        LickVerified = false,
                        ErrorCode = "LICK_VERIFICATION_REQUIRED",
                        ErrorMessage = "LICK signature verification is required for trigger resolution"
                    };
                }

                var lickSignatureId = new Guid(RandomNumberGenerator.GetBytes(16));

                trigger.Status = "RESOLVED";
                trigger.ResolvedAt = DateTime.UtcNow;
                trigger.LickVerified = true;
                trigger.LickSignatureId = lickSignatureId;
                trigger.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Trigger {TriggerId} resolved by actor {Actor}", triggerId, request.Actor);

                return new ResolveTriggerResponse
                {
                    Success = true,
                    TriggerId = trigger.Id.ToString(),
                    LickVerified = true,
                    LickSignatureId = lickSignatureId.ToString(),
                    ResolvedAt = trigger.ResolvedAt?.ToString("o") ?? ""
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error resolving trigger {TriggerId}", request.TriggerId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to resolve trigger: {ex.Message}"));
            }
        }

        public override async Task<AcknowledgeEscalationResponse> AcknowledgeEscalation(
            AcknowledgeEscalationRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Processing escalation acknowledgment for escalation {EscalationId} by actor {Actor}",
                    request.EscalationId, request.Actor);

                if (!Guid.TryParse(request.EscalationId, out var escalationId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid EscalationId format"));
                }

                var escalation = await _dbContext.PostSettlementEscalations
                    .FirstOrDefaultAsync(e => e.Id == escalationId, context.CancellationToken);

                if (escalation == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Escalation {request.EscalationId} not found"));
                }

                if (escalation.Status == "CLOSED")
                {
                    return new AcknowledgeEscalationResponse
                    {
                        Success = true,
                        EscalationId = escalation.Id.ToString(),
                        NewStatus = Protos.PostSettlement.EscalationStatus.Closed,
                        AcknowledgedAt = escalation.UpdatedAt?.ToString("o") ?? "",
                        ErrorMessage = "Escalation already closed"
                    };
                }

                escalation.Status = "ACKED";
                escalation.AckedBy = request.Actor;
                escalation.AckedAt = DateTime.UtcNow;
                escalation.ResolutionNotes = request.AcknowledgmentNotes;
                escalation.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Escalation {EscalationId} acknowledged by actor {Actor}", escalationId, request.Actor);

                return new AcknowledgeEscalationResponse
                {
                    Success = true,
                    EscalationId = escalation.Id.ToString(),
                    NewStatus = Protos.PostSettlement.EscalationStatus.Acked,
                    AcknowledgedAt = escalation.AckedAt?.ToString("o") ?? ""
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acknowledging escalation {EscalationId}", request.EscalationId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to acknowledge escalation: {ex.Message}"));
            }
        }

        private async Task<(bool stateChanged, string newState, bool shouldFreeze)> ReclassifyPaymentAsync(
            PaymentEntity payment,
            System.Threading.CancellationToken ct)
        {
            var previousState = payment.CurrentState;

            var hasBeneficiaryCredited = await _dbContext.BankAcks
                .AnyAsync(a => a.PaymentId == payment.Id &&
                    a.BankRole == "BENEFICIARY_BANK" &&
                    a.AckStatus == "CREDITED", ct);

            var hasSettlementConfirmation = await _dbContext.SettlementConfirmations
                .AnyAsync(s => s.PaymentId == payment.Id &&
                    (s.Status == "PROCESSED" || s.Status == "FINAL"), ct);

            var hasRejection = await _dbContext.BankAcks
                .AnyAsync(a => a.PaymentId == payment.Id && a.AckStatus == "REJECTED", ct);

            var hasReturn = await _dbContext.BankAcks
                .AnyAsync(a => a.PaymentId == payment.Id && a.AckStatus == "RETURNED", ct);

            string newState = previousState;
            bool shouldFreeze = false;

            if (hasBeneficiaryCredited && hasSettlementConfirmation)
            {
                var latestVisibility = await _dbContext.PostingVisibilities
                    .Where(v => v.PaymentId == payment.Id)
                    .OrderByDescending(v => v.LastCheckedAt)
                    .FirstOrDefaultAsync(ct);

                if (latestVisibility != null)
                {
                    var hasHold = !string.IsNullOrEmpty(latestVisibility.HoldCode) ||
                                  !string.IsNullOrEmpty(latestVisibility.HoldReason);
                    var notVisible = !latestVisibility.IsCustomerVisible;

                    if (notVisible || hasHold)
                    {
                        newState = "SETTLED_POST_CREDIT_PENDING";
                    }
                    else
                    {
                        newState = "SETTLED_CONFIRMED";
                    }
                }
                else
                {
                    newState = "SETTLED_CONFIRMED";
                }
                shouldFreeze = true;
            }
            else if (hasRejection)
            {
                newState = "REJECTED";
            }
            else if (hasReturn)
            {
                newState = "RETURNED";
            }
            else if (hasSettlementConfirmation && !hasBeneficiaryCredited)
            {
                newState = "PENDING_CLEARING";
            }

            var stateChanged = previousState != newState;

            if (stateChanged)
            {
                var transition = new PaymentStateTransitionEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentId = payment.Id,
                    FromState = previousState,
                    ToState = newState,
                    Trigger = "RECLASSIFICATION",
                    Actor = "SYSTEM",
                    At = DateTime.UtcNow,
                    CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16))
                };

                _dbContext.PaymentStateTransitions.Add(transition);

                payment.CurrentState = newState;
                payment.UpdatedAt = DateTime.UtcNow;

                if (shouldFreeze && !payment.IsFrozen)
                {
                    payment.IsFrozen = true;
                    payment.FrozenAt = DateTime.UtcNow;
                    payment.FreezeReason = newState == "SETTLED_CONFIRMED"
                        ? "SETTLEMENT_CONFIRMED"
                        : "POST_CREDIT_PENDING";
                }
            }

            return (stateChanged, newState, shouldFreeze);
        }

        private async Task<List<Guid>> GetPaymentEvidenceIdsAsync(Guid paymentId, System.Threading.CancellationToken ct)
        {
            var evidenceIds = new List<Guid>();

            var ackIds = await _dbContext.BankAcks
                .Where(a => a.PaymentId == paymentId)
                .Select(a => a.Id)
                .ToListAsync(ct);
            evidenceIds.AddRange(ackIds);

            var settlementIds = await _dbContext.SettlementConfirmations
                .Where(s => s.PaymentId == paymentId)
                .Select(s => s.Id)
                .ToListAsync(ct);
            evidenceIds.AddRange(settlementIds);

            return evidenceIds;
        }

        private async Task<bool> VerifyLickSignatureAsync(string signatureToken, Guid entityId, string operation, System.Threading.CancellationToken ct)
        {
            if (string.IsNullOrEmpty(signatureToken))
            {
                _logger.LogWarning("Empty LICK signature token provided for entity {EntityId}", entityId);
                return false;
            }

            try
            {
                var httpClient = _httpClientFactory.CreateClient("LickClient");

                var verifyRequest = new
                {
                    signature = signatureToken,
                    entityId = entityId.ToString(),
                    operation = operation,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(verifyRequest),
                    Encoding.UTF8,
                    "application/json");

                var response = await httpClient.PostAsync($"{_lickEndpoint}/api/verify", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync(ct);
                    var verifyResponse = JsonSerializer.Deserialize<LickVerifyResponse>(responseBody);
                    return verifyResponse?.Verified ?? false;
                }

                _logger.LogWarning("LICK verification request failed with status {StatusCode} for entity {EntityId}",
                    response.StatusCode, entityId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK verification request failed for entity {EntityId}", entityId);
                return false;
            }
        }

        private static string ComputePayloadHash(string? rawPayload)
        {
            if (string.IsNullOrEmpty(rawPayload))
            {
                return $"EMPTY-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            }

            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(rawPayload);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToBase64String(hash);
        }

        private static string DetermineVisibilityState(PostingVisibilityEntity visibility)
        {
            var hasHold = !string.IsNullOrEmpty(visibility.HoldCode) ||
                          !string.IsNullOrEmpty(visibility.HoldReason);

            if (hasHold)
            {
                return "HELD_POST_CREDIT";
            }

            if (visibility.IsCustomerVisible)
            {
                return "VISIBLE";
            }

            return "NOT_VISIBLE";
        }

        private static string MapBankRoleToString(Protos.PostSettlement.BankRole role)
        {
            return role switch
            {
                Protos.PostSettlement.BankRole.SenderBank => "SENDER_BANK",
                Protos.PostSettlement.BankRole.ClearingSystem => "CLEARING_SYSTEM",
                Protos.PostSettlement.BankRole.BeneficiaryBank => "BENEFICIARY_BANK",
                _ => "UNKNOWN"
            };
        }

        private static string MapAckStatusToString(Protos.PostSettlement.AckStatus status)
        {
            return status switch
            {
                Protos.PostSettlement.AckStatus.Accepted => "ACCEPTED",
                Protos.PostSettlement.AckStatus.Processed => "PROCESSED",
                Protos.PostSettlement.AckStatus.Credited => "CREDITED",
                Protos.PostSettlement.AckStatus.Rejected => "REJECTED",
                Protos.PostSettlement.AckStatus.Returned => "RETURNED",
                _ => "UNKNOWN"
            };
        }

        private static string MapClearingSystemToString(Protos.PostSettlement.ClearingSystem system)
        {
            return system switch
            {
                Protos.PostSettlement.ClearingSystem.Fdw => "FDW",
                Protos.PostSettlement.ClearingSystem.Swift => "SWIFT",
                Protos.PostSettlement.ClearingSystem.Rtgs => "RTGS",
                Protos.PostSettlement.ClearingSystem.Ach => "ACH",
                Protos.PostSettlement.ClearingSystem.Other => "OTHER",
                _ => "OTHER"
            };
        }

        private static string MapSettlementStatusToString(Protos.PostSettlement.SettlementStatus status)
        {
            return status switch
            {
                Protos.PostSettlement.SettlementStatus.Pending => "PENDING",
                Protos.PostSettlement.SettlementStatus.Processed => "PROCESSED",
                Protos.PostSettlement.SettlementStatus.Settled => "SETTLED",
                Protos.PostSettlement.SettlementStatus.Final => "FINAL",
                _ => "PENDING"
            };
        }

        private static Protos.PostSettlement.PaymentState MapPaymentState(string? state)
        {
            return state switch
            {
                "INITIATED" => Protos.PostSettlement.PaymentState.Initiated,
                "SUBMITTED" => Protos.PostSettlement.PaymentState.Submitted,
                "EXECUTED_NO_ACK" => Protos.PostSettlement.PaymentState.ExecutedNoAck,
                "PENDING_CLEARING" => Protos.PostSettlement.PaymentState.PendingClearing,
                "SETTLED_CONFIRMED" => Protos.PostSettlement.PaymentState.SettledConfirmed,
                "SETTLED_POST_CREDIT_PENDING" => Protos.PostSettlement.PaymentState.SettledPostCreditPending,
                "REJECTED" => Protos.PostSettlement.PaymentState.Rejected,
                "RETURNED" => Protos.PostSettlement.PaymentState.Returned,
                "FAILED" => Protos.PostSettlement.PaymentState.Failed,
                _ => Protos.PostSettlement.PaymentState.Unspecified
            };
        }

        private static Protos.PostSettlement.VisibilityState MapVisibilityState(string? state)
        {
            return state switch
            {
                "UNKNOWN" => Protos.PostSettlement.VisibilityState.Unknown,
                "NOT_VISIBLE" => Protos.PostSettlement.VisibilityState.NotVisible,
                "VISIBLE" => Protos.PostSettlement.VisibilityState.Visible,
                "HELD_POST_CREDIT" => Protos.PostSettlement.VisibilityState.HeldPostCredit,
                _ => Protos.PostSettlement.VisibilityState.Unspecified
            };
        }

        private class LickVerifyResponse
        {
            public bool Verified { get; set; }
            public string? SignatureId { get; set; }
            public string? ErrorMessage { get; set; }
        }
    }
}
