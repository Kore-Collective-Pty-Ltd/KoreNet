using System;
using System.Collections.Generic;
using System.Linq;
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
    public class PostSettlementQueryGrpcService : PaymentQueryService.PaymentQueryServiceBase
    {
        private readonly ILogger<PostSettlementQueryGrpcService> _logger;
        private readonly FabricDbContext _dbContext;

        public PostSettlementQueryGrpcService(
            ILogger<PostSettlementQueryGrpcService> logger,
            FabricDbContext dbContext)
        {
            _logger = logger;
            _dbContext = dbContext;
        }

        public override async Task<GetPaymentStatusResponse> GetPaymentStatus(
            GetPaymentStatusRequest request,
            ServerCallContext context)
        {
            try
            {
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

                return new GetPaymentStatusResponse
                {
                    Success = true,
                    PaymentId = payment.Id.ToString(),
                    KoreId = payment.KoreId.ToString(),
                    CurrentState = MapPaymentState(payment.CurrentState),
                    VisibilityState = MapVisibilityState(payment.VisibilityState),
                    IsFrozen = payment.IsFrozen,
                    FrozenAt = payment.FrozenAt?.ToString("o") ?? "",
                    FreezeReason = payment.FreezeReason ?? "",
                    Rail = MapPaymentRail(payment.Rail),
                    Amount = payment.Amount.ToString("F2"),
                    Currency = payment.Currency,
                    SenderInstitution = payment.SenderInstitution ?? "",
                    ReceiverInstitution = payment.ReceiverInstitution ?? "",
                    Uetr = payment.UETR?.ToString() ?? "",
                    FedwireRef = payment.FedwireRef ?? ""
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get payment status: {ex.Message}"));
            }
        }

        public override async Task<ListPostCreditPendingResponse> ListPostCreditPending(
            ListPostCreditPendingRequest request,
            ServerCallContext context)
        {
            try
            {
                var pageSize = request.PageSize > 0 ? Math.Min(request.PageSize, 100) : 20;

                var query = _dbContext.Payments
                    .Where(p => p.CurrentState == "SETTLED_POST_CREDIT_PENDING");

                if (request.RailFilter != Protos.PostSettlement.PaymentRail.Unspecified)
                {
                    var railFilter = MapPaymentRailToString(request.RailFilter);
                    query = query.Where(p => p.Rail == railFilter);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var payments = await query
                    .OrderByDescending(p => p.CreatedAt)
                    .Take(pageSize)
                    .ToListAsync(context.CancellationToken);

                var response = new ListPostCreditPendingResponse
                {
                    Success = true,
                    TotalCount = totalCount
                };

                foreach (var payment in payments)
                {
                    response.Payments.Add(new PaymentSummary
                    {
                        PaymentId = payment.Id.ToString(),
                        KoreId = payment.KoreId.ToString(),
                        CurrentState = MapPaymentState(payment.CurrentState),
                        VisibilityState = MapVisibilityState(payment.VisibilityState),
                        IsFrozen = payment.IsFrozen,
                        Rail = MapPaymentRail(payment.Rail),
                        Amount = payment.Amount.ToString("F2"),
                        Currency = payment.Currency
                    });
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing post-credit pending payments");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list payments: {ex.Message}"));
            }
        }

        public override async Task<GetPaymentHistoryResponse> GetPaymentHistory(
            GetPaymentHistoryRequest request,
            ServerCallContext context)
        {
            try
            {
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

                var transitions = await _dbContext.PaymentStateTransitions
                    .Where(t => t.PaymentId == payment.Id)
                    .OrderByDescending(t => t.At)
                    .Take(100)
                    .ToListAsync(context.CancellationToken);

                var response = new GetPaymentHistoryResponse
                {
                    Success = true,
                    PaymentId = payment.Id.ToString(),
                    KoreId = payment.KoreId.ToString()
                };

                foreach (var transition in transitions)
                {
                    var stateTransition = new StateTransition
                    {
                        TransitionId = transition.Id.ToString(),
                        FromState = MapPaymentState(transition.FromState),
                        ToState = MapPaymentState(transition.ToState),
                        Trigger = transition.Trigger ?? "",
                        Actor = transition.Actor ?? "",
                        At = transition.At.ToString("o"),
                        CorrelationId = transition.CorrelationId.ToString()
                    };

                    if (!string.IsNullOrEmpty(transition.EvidenceRefs))
                    {
                        try
                        {
                            var evidenceIds = JsonSerializer.Deserialize<List<string>>(transition.EvidenceRefs);
                            if (evidenceIds != null)
                            {
                                stateTransition.EvidenceIds.AddRange(evidenceIds);
                            }
                        }
                        catch { }
                    }

                    response.Transitions.Add(stateTransition);
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment history for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get payment history: {ex.Message}"));
            }
        }

        public override async Task<GetPaymentEvidencesResponse> GetPaymentEvidences(
            GetPaymentEvidencesRequest request,
            ServerCallContext context)
        {
            try
            {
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

                var bankAcks = await _dbContext.BankAcks
                    .Where(a => a.PaymentId == payment.Id)
                    .ToListAsync(context.CancellationToken);

                var settlements = await _dbContext.SettlementConfirmations
                    .Where(s => s.PaymentId == payment.Id)
                    .ToListAsync(context.CancellationToken);

                var visibilities = await _dbContext.PostingVisibilities
                    .Where(v => v.PaymentId == payment.Id)
                    .ToListAsync(context.CancellationToken);

                var response = new GetPaymentEvidencesResponse
                {
                    Success = true,
                    PaymentId = payment.Id.ToString()
                };

                foreach (var ack in bankAcks)
                {
                    response.BankAcks.Add(new BankAckEvidence
                    {
                        Id = ack.Id.ToString(),
                        BankRole = MapBankRole(ack.BankRole),
                        BankName = ack.BankName ?? "",
                        Swift = ack.Swift ?? "",
                        AckStatus = MapAckStatus(ack.AckStatus),
                        AckRef = ack.AckRef ?? "",
                        AckAt = ack.AckAt.ToString("o")
                    });
                }

                foreach (var settlement in settlements)
                {
                    response.Settlements.Add(new SettlementEvidence
                    {
                        Id = settlement.Id.ToString(),
                        ClearingSystem = MapClearingSystem(settlement.ClearingSystem),
                        ClearingRef = settlement.ClearingRef ?? "",
                        ConfirmedAt = settlement.ConfirmedAt.ToString("o"),
                        Status = MapSettlementStatus(settlement.Status)
                    });
                }

                foreach (var visibility in visibilities)
                {
                    response.Visibilities.Add(new VisibilityEvidence
                    {
                        Id = visibility.Id.ToString(),
                        IsCustomerVisible = visibility.IsCustomerVisible,
                        AvailableBalanceIndicated = visibility.AvailableBalanceIndicated,
                        LastCheckedAt = visibility.LastCheckedAt.ToString("o"),
                        HoldCode = visibility.HoldCode ?? "",
                        HoldReason = visibility.HoldReason ?? ""
                    });
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment evidences for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get payment evidences: {ex.Message}"));
            }
        }

        public override async Task<GetTriggerStatusResponse> GetTriggerStatus(
            GetTriggerStatusRequest request,
            ServerCallContext context)
        {
            try
            {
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

                return new GetTriggerStatusResponse
                {
                    Success = true,
                    TriggerId = trigger.Id.ToString(),
                    PaymentId = trigger.PaymentId?.ToString() ?? "",
                    TriggerType = MapTriggerType(trigger.TriggerType),
                    Status = MapTriggerStatus(trigger.Status),
                    ArmedAt = trigger.ArmedAt.ToString("o"),
                    FiredAt = trigger.FiredAt?.ToString("o") ?? "",
                    ResolvedAt = trigger.ResolvedAt?.ToString("o") ?? "",
                    SlaDeadline = trigger.SlaDeadline?.ToString("o") ?? "",
                    LickVerified = trigger.LickVerified,
                    LickSignatureId = trigger.LickSignatureId?.ToString() ?? ""
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting trigger status for TriggerId {TriggerId}", request.TriggerId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get trigger status: {ex.Message}"));
            }
        }

        public override async Task<ListActiveEscalationsResponse> ListActiveEscalations(
            ListActiveEscalationsRequest request,
            ServerCallContext context)
        {
            try
            {
                var pageSize = request.PageSize > 0 ? Math.Min(request.PageSize, 100) : 20;

                var query = _dbContext.PostSettlementEscalations
                    .Where(e => e.Status == "OPEN" || e.Status == "ACKED");

                if (request.LevelFilter != Protos.PostSettlement.EscalationLevel.Unspecified)
                {
                    var levelFilter = MapEscalationLevelToString(request.LevelFilter);
                    query = query.Where(e => e.Level == levelFilter);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var escalations = await query
                    .OrderByDescending(e => e.CreatedAt)
                    .Take(pageSize)
                    .ToListAsync(context.CancellationToken);

                var response = new ListActiveEscalationsResponse
                {
                    Success = true,
                    TotalCount = totalCount
                };

                foreach (var escalation in escalations)
                {
                    var payment = await _dbContext.Payments
                        .FirstOrDefaultAsync(p => p.Id == escalation.PaymentId, context.CancellationToken);

                    response.Escalations.Add(new Protos.PostSettlement.EscalationSummary
                    {
                        EscalationId = escalation.Id.ToString(),
                        PaymentId = escalation.PaymentId.ToString(),
                        KoreId = payment?.KoreId.ToString() ?? "",
                        Level = MapEscalationLevel(escalation.Level),
                        Status = MapEscalationStatus(escalation.Status),
                        Reason = escalation.Reason ?? "",
                        CreatedAt = escalation.CreatedAt.ToString("o"),
                        TriggerId = escalation.TriggerId?.ToString() ?? ""
                    });
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing active escalations");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list escalations: {ex.Message}"));
            }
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

        private static Protos.PostSettlement.PaymentRail MapPaymentRail(string? rail)
        {
            return rail switch
            {
                "FEDWIRE" => Protos.PostSettlement.PaymentRail.Fedwire,
                "SWIFT" => Protos.PostSettlement.PaymentRail.Swift,
                "ISO20022" => Protos.PostSettlement.PaymentRail.Iso20022,
                "UMA" => Protos.PostSettlement.PaymentRail.Uma,
                "INTERNAL" => Protos.PostSettlement.PaymentRail.Internal,
                _ => Protos.PostSettlement.PaymentRail.Unspecified
            };
        }

        private static string MapPaymentRailToString(Protos.PostSettlement.PaymentRail rail)
        {
            return rail switch
            {
                Protos.PostSettlement.PaymentRail.Fedwire => "FEDWIRE",
                Protos.PostSettlement.PaymentRail.Swift => "SWIFT",
                Protos.PostSettlement.PaymentRail.Iso20022 => "ISO20022",
                Protos.PostSettlement.PaymentRail.Uma => "UMA",
                Protos.PostSettlement.PaymentRail.Internal => "INTERNAL",
                _ => ""
            };
        }

        private static Protos.PostSettlement.BankRole MapBankRole(string? role)
        {
            return role switch
            {
                "SENDER_BANK" => Protos.PostSettlement.BankRole.SenderBank,
                "CLEARING_SYSTEM" => Protos.PostSettlement.BankRole.ClearingSystem,
                "BENEFICIARY_BANK" => Protos.PostSettlement.BankRole.BeneficiaryBank,
                _ => Protos.PostSettlement.BankRole.Unspecified
            };
        }

        private static Protos.PostSettlement.AckStatus MapAckStatus(string? status)
        {
            return status switch
            {
                "ACCEPTED" => Protos.PostSettlement.AckStatus.Accepted,
                "PROCESSED" => Protos.PostSettlement.AckStatus.Processed,
                "CREDITED" => Protos.PostSettlement.AckStatus.Credited,
                "REJECTED" => Protos.PostSettlement.AckStatus.Rejected,
                "RETURNED" => Protos.PostSettlement.AckStatus.Returned,
                _ => Protos.PostSettlement.AckStatus.Unspecified
            };
        }

        private static Protos.PostSettlement.ClearingSystem MapClearingSystem(string? system)
        {
            return system switch
            {
                "FDW" => Protos.PostSettlement.ClearingSystem.Fdw,
                "SWIFT" => Protos.PostSettlement.ClearingSystem.Swift,
                "RTGS" => Protos.PostSettlement.ClearingSystem.Rtgs,
                "ACH" => Protos.PostSettlement.ClearingSystem.Ach,
                "OTHER" => Protos.PostSettlement.ClearingSystem.Other,
                _ => Protos.PostSettlement.ClearingSystem.Unspecified
            };
        }

        private static Protos.PostSettlement.SettlementStatus MapSettlementStatus(string? status)
        {
            return status switch
            {
                "PENDING" => Protos.PostSettlement.SettlementStatus.Pending,
                "PROCESSED" => Protos.PostSettlement.SettlementStatus.Processed,
                "SETTLED" => Protos.PostSettlement.SettlementStatus.Settled,
                "FINAL" => Protos.PostSettlement.SettlementStatus.Final,
                _ => Protos.PostSettlement.SettlementStatus.Unspecified
            };
        }

        private static Protos.PostSettlement.TriggerType MapTriggerType(string? type)
        {
            return type switch
            {
                "POST_CREDIT_VISIBILITY_MONITOR" => Protos.PostSettlement.TriggerType.PostCreditVisibilityMonitor,
                "NO_ACK_SLA" => Protos.PostSettlement.TriggerType.NoAckSla,
                "REJECTED_RERUN_ALLOWED" => Protos.PostSettlement.TriggerType.RejectedRerunAllowed,
                "MT950_MONITOR" => Protos.PostSettlement.TriggerType.Mt950Monitor,
                "CAMT_MONITOR" => Protos.PostSettlement.TriggerType.CamtMonitor,
                _ => Protos.PostSettlement.TriggerType.Unspecified
            };
        }

        private static Protos.PostSettlement.TriggerStatus MapTriggerStatus(string? status)
        {
            return status switch
            {
                "ARMED" => Protos.PostSettlement.TriggerStatus.Armed,
                "FIRED" => Protos.PostSettlement.TriggerStatus.Fired,
                "RESOLVED" => Protos.PostSettlement.TriggerStatus.Resolved,
                _ => Protos.PostSettlement.TriggerStatus.Unspecified
            };
        }

        private static Protos.PostSettlement.EscalationLevel MapEscalationLevel(string? level)
        {
            return level switch
            {
                "BRANCH" => Protos.PostSettlement.EscalationLevel.Branch,
                "REGIONAL_OPS" => Protos.PostSettlement.EscalationLevel.RegionalOps,
                "CENTRAL_OPS" => Protos.PostSettlement.EscalationLevel.CentralOps,
                "COMPLIANCE" => Protos.PostSettlement.EscalationLevel.Compliance,
                _ => Protos.PostSettlement.EscalationLevel.Unspecified
            };
        }

        private static string MapEscalationLevelToString(Protos.PostSettlement.EscalationLevel level)
        {
            return level switch
            {
                Protos.PostSettlement.EscalationLevel.Branch => "BRANCH",
                Protos.PostSettlement.EscalationLevel.RegionalOps => "REGIONAL_OPS",
                Protos.PostSettlement.EscalationLevel.CentralOps => "CENTRAL_OPS",
                Protos.PostSettlement.EscalationLevel.Compliance => "COMPLIANCE",
                _ => ""
            };
        }

        private static Protos.PostSettlement.EscalationStatus MapEscalationStatus(string? status)
        {
            return status switch
            {
                "OPEN" => Protos.PostSettlement.EscalationStatus.Open,
                "ACKED" => Protos.PostSettlement.EscalationStatus.Acked,
                "CLOSED" => Protos.PostSettlement.EscalationStatus.Closed,
                _ => Protos.PostSettlement.EscalationStatus.Unspecified
            };
        }
    }
}
