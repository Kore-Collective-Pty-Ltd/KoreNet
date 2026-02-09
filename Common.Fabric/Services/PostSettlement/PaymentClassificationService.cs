using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Enums;

namespace Common.Fabric.Services.PostSettlement
{
    public class PaymentClassificationService : IPaymentClassificationService
    {
        private readonly ILogger<PaymentClassificationService> _logger;

        public PaymentClassificationService(ILogger<PaymentClassificationService> logger)
        {
            _logger = logger;
        }

        public async Task<PaymentClassificationResult> ClassifyPaymentAsync(Guid paymentId, CancellationToken ct = default)
        {
            _logger.LogWarning("ClassifyPaymentAsync called with paymentId only - context must be provided for full classification");
            return new PaymentClassificationResult
            {
                Success = false,
                PaymentId = paymentId,
                ErrorMessage = "Payment context must be provided for classification. Use ClassifyPaymentAsync(context) overload."
            };
        }

        public async Task<PaymentClassificationResult> ClassifyPaymentAsync(PaymentClassificationContext context, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Classifying payment {PaymentId} (KoreId: {KoreId})", context.PaymentId, context.KoreId);

                var newState = await DetermineStateAsync(context, ct);
                var newVisibilityState = await DetermineVisibilityStateAsync(context, ct);
                var shouldFreeze = await ShouldFreezePaymentAsync(newState, ct);
                var freezeReason = shouldFreeze ? await GetFreezeReasonAsync(newState, ct) : (FreezeReason?)null;

                var stateChanged = newState != context.CurrentState || newVisibilityState != context.CurrentVisibilityState;

                var result = new PaymentClassificationResult
                {
                    Success = true,
                    PaymentId = context.PaymentId,
                    PreviousState = context.CurrentState,
                    NewState = newState,
                    PreviousVisibilityState = context.CurrentVisibilityState,
                    NewVisibilityState = newVisibilityState,
                    StateChanged = stateChanged,
                    ShouldFreeze = shouldFreeze && !context.IsFrozen,
                    FreezeReason = freezeReason,
                    ClassificationReason = GetClassificationReason(context, newState, newVisibilityState),
                    ClassifiedAt = DateTime.UtcNow
                };

                DetermineTriggersToArm(context, newState, newVisibilityState, result);
                CollectEvidenceIds(context, result);

                _logger.LogInformation(
                    "Payment {PaymentId} classified: {PreviousState} -> {NewState}, Visibility: {PreviousVisibility} -> {NewVisibility}, Freeze: {ShouldFreeze}",
                    context.PaymentId, context.CurrentState, newState, context.CurrentVisibilityState, newVisibilityState, result.ShouldFreeze);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to classify payment {PaymentId}", context.PaymentId);
                return new PaymentClassificationResult
                {
                    Success = false,
                    PaymentId = context.PaymentId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<PaymentState> DetermineStateAsync(PaymentClassificationContext context, CancellationToken ct = default)
        {
            var hasBeneficiaryCredited = context.BankAcks.Any(a =>
                a.BankRole == BankRole.BENEFICIARY_BANK && a.AckStatus == AckStatus.CREDITED);

            var hasSettlementConfirmation = context.SettlementConfirmations.Any(s =>
                s.Status == KoreNet.Common.Enums.SettlementStatus.PROCESSED || s.Status == KoreNet.Common.Enums.SettlementStatus.FINAL);

            var hasRejection = context.BankAcks.Any(a => a.AckStatus == AckStatus.REJECTED);
            var hasReturn = context.BankAcks.Any(a => a.AckStatus == AckStatus.RETURNED);

            if (hasBeneficiaryCredited && hasSettlementConfirmation)
            {
                if (context.PostingVisibility != null)
                {
                    var hasHold = !string.IsNullOrEmpty(context.PostingVisibility.HoldCode) ||
                                  !string.IsNullOrEmpty(context.PostingVisibility.HoldReason);
                    var notVisible = !context.PostingVisibility.IsCustomerVisible;

                    if (notVisible || hasHold)
                    {
                        return Task.FromResult(PaymentState.SETTLED_POST_CREDIT_PENDING); // Production: sync result wrapped
                    }
                }
                return Task.FromResult(PaymentState.SETTLED_CONFIRMED); // Production: sync result wrapped
            }

            if (hasRejection)
            {
                return Task.FromResult(PaymentState.REJECTED); // Production: sync result wrapped
            }

            if (hasReturn)
            {
                return Task.FromResult(PaymentState.RETURNED); // Production: sync result wrapped
            }

            if (hasSettlementConfirmation && !hasBeneficiaryCredited)
            {
                return Task.FromResult(PaymentState.PENDING_CLEARING); // Production: sync result wrapped
            }

            if (context.CurrentState == PaymentState.SUBMITTED)
            {
                var timeSinceSubmission = context.SubmittedAt.HasValue
                    ? DateTime.UtcNow - context.SubmittedAt.Value
                    : TimeSpan.Zero;

                var hasAnyAck = context.BankAcks.Any();

                if (!hasAnyAck && timeSinceSubmission > context.AckSlaThreshold)
                {
                    return Task.FromResult(PaymentState.EXECUTED_NO_ACK); // Production: sync result wrapped
                }
            }

            if (context.BankAcks.Any(a => a.AckStatus == AckStatus.ACCEPTED || a.AckStatus == AckStatus.PROCESSED))
            {
                return Task.FromResult(PaymentState.PENDING_CLEARING); // Production: sync result wrapped
            }

            return Task.FromResult(context.CurrentState); // Production: sync result wrapped
        }

        public Task<VisibilityState> DetermineVisibilityStateAsync(PaymentClassificationContext context, CancellationToken ct = default)
        {
            if (context.PostingVisibility == null)
            {
                return Task.FromResult(VisibilityState.UNKNOWN); // Production: sync result wrapped
            }

            var hasHold = !string.IsNullOrEmpty(context.PostingVisibility.HoldCode) ||
                          !string.IsNullOrEmpty(context.PostingVisibility.HoldReason);

            if (hasHold)
            {
                return Task.FromResult(VisibilityState.HELD_POST_CREDIT); // Production: sync result wrapped
            }

            if (context.PostingVisibility.IsCustomerVisible)
            {
                return Task.FromResult(VisibilityState.VISIBLE); // Production: sync result wrapped
            }

            return Task.FromResult(VisibilityState.NOT_VISIBLE); // Production: sync result wrapped
        }

        public Task<bool> ShouldFreezePaymentAsync(PaymentState state, CancellationToken ct = default)
        {
            var frozenStates = new[]
            {
                PaymentState.SETTLED_CONFIRMED,
                PaymentState.SETTLED_POST_CREDIT_PENDING
            };

            return Task.FromResult(frozenStates.Contains(state));
        }

        public Task<FreezeReason> GetFreezeReasonAsync(PaymentState state, CancellationToken ct = default)
        {
            return state switch
            {
                PaymentState.SETTLED_CONFIRMED => Task.FromResult(FreezeReason.SETTLEMENT_CONFIRMED),
                PaymentState.SETTLED_POST_CREDIT_PENDING => Task.FromResult(FreezeReason.POST_CREDIT_PENDING),
                _ => Task.FromResult(FreezeReason.MANUAL_FREEZE)
            };
        }

        private string GetClassificationReason(PaymentClassificationContext context, PaymentState newState, VisibilityState newVisibilityState)
        {
            return newState switch
            {
                PaymentState.SETTLED_CONFIRMED =>
                    "Beneficiary bank CREDITED acknowledgment received AND settlement confirmation (PROCESSED/FINAL) exists",
                PaymentState.SETTLED_POST_CREDIT_PENDING =>
                    "Settlement confirmed but posting visibility is false or hold is present",
                PaymentState.EXECUTED_NO_ACK =>
                    $"Payment submitted but no acknowledgment received beyond SLA threshold ({context.AckSlaThreshold.TotalHours}h)",
                PaymentState.PENDING_CLEARING =>
                    "Settlement confirmation received, awaiting beneficiary credit",
                PaymentState.REJECTED =>
                    "Explicit REJECTED acknowledgment received from bank",
                PaymentState.RETURNED =>
                    "Payment was RETURNED after initial acceptance",
                _ => $"State maintained at {newState}"
            };
        }

        private void DetermineTriggersToArm(PaymentClassificationContext context, PaymentState newState, VisibilityState newVisibilityState, PaymentClassificationResult result)
        {
            if (newState == PaymentState.SETTLED_POST_CREDIT_PENDING && context.CurrentState != PaymentState.SETTLED_POST_CREDIT_PENDING)
            {
                result.ShouldArmTrigger = true;
                result.TriggerTypeToArm = SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR;
            }
            else if (newState == PaymentState.EXECUTED_NO_ACK && context.CurrentState != PaymentState.EXECUTED_NO_ACK)
            {
                result.ShouldArmTrigger = true;
                result.TriggerTypeToArm = SentinelTriggerType.NO_ACK_SLA;
            }
            else if ((newState == PaymentState.REJECTED || newState == PaymentState.RETURNED || newState == PaymentState.FAILED) &&
                     context.CurrentState != newState)
            {
                result.ShouldArmTrigger = true;
                result.TriggerTypeToArm = SentinelTriggerType.REJECTED_RERUN_ALLOWED;
            }
        }

        private void CollectEvidenceIds(PaymentClassificationContext context, PaymentClassificationResult result)
        {
            foreach (var ack in context.BankAcks)
            {
                result.EvidenceIds.Add(ack.Id);
            }

            foreach (var settlement in context.SettlementConfirmations)
            {
                result.EvidenceIds.Add(settlement.Id);
            }

            if (context.PostingVisibility != null)
            {
                result.EvidenceIds.Add(context.PostingVisibility.Id);
            }
        }
    }
}
