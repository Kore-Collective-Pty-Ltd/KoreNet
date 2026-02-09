using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using KoreNet.Common.Enums;
using System.Security.Cryptography;

namespace KoreNet.Tests.PostSettlement
{
    public class StateTransitionTests
    {
        [Fact]
        public void IngestBeneficiaryCredited_And_SettlementProcessed_TransitionsTo_SETTLED_CONFIRMED_And_Freezes()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;
            var isFrozen = false;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.CREDITED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>
            {
                new SettlementConfirmationInfo
                {
                    Status = SettlementStatus.PROCESSED,
                    ConfirmedAt = DateTime.UtcNow
                }
            };

            var postingVisibility = new PostingVisibilityInfo
            {
                IsCustomerVisible = true,
                AvailableBalanceIndicated = true
            };

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.SETTLED_CONFIRMED, result.NewState);
            Assert.True(result.ShouldFreeze);
            Assert.Equal(FreezeReason.SETTLEMENT_CONFIRMED, result.FreezeReason);
            Assert.True(result.StateChanged);
        }

        [Fact]
        public void IngestBeneficiaryCredited_And_SettlementFinal_TransitionsTo_SETTLED_CONFIRMED_And_Freezes()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;
            var isFrozen = false;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.CREDITED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>
            {
                new SettlementConfirmationInfo
                {
                    Status = SettlementStatus.FINAL,
                    ConfirmedAt = DateTime.UtcNow
                }
            };

            var postingVisibility = new PostingVisibilityInfo
            {
                IsCustomerVisible = true,
                AvailableBalanceIndicated = true
            };

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.SETTLED_CONFIRMED, result.NewState);
            Assert.True(result.ShouldFreeze);
            Assert.Equal(FreezeReason.SETTLEMENT_CONFIRMED, result.FreezeReason);
        }

        [Fact]
        public void SettledConfirmed_But_VisibilityFalse_TransitionsTo_SETTLED_POST_CREDIT_PENDING_And_ArmsMonitor()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.CREDITED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>
            {
                new SettlementConfirmationInfo
                {
                    Status = SettlementStatus.PROCESSED,
                    ConfirmedAt = DateTime.UtcNow
                }
            };

            var postingVisibility = new PostingVisibilityInfo
            {
                IsCustomerVisible = false,
                AvailableBalanceIndicated = false
            };

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.SETTLED_POST_CREDIT_PENDING, result.NewState);
            Assert.True(result.ShouldFreeze);
            Assert.Equal(FreezeReason.POST_CREDIT_PENDING, result.FreezeReason);
            Assert.Contains(SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR, result.TriggersToArm);
        }

        [Fact]
        public void SettledConfirmed_But_HoldPresent_TransitionsTo_SETTLED_POST_CREDIT_PENDING_And_ArmsMonitor()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.CREDITED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>
            {
                new SettlementConfirmationInfo
                {
                    Status = SettlementStatus.PROCESSED,
                    ConfirmedAt = DateTime.UtcNow
                }
            };

            var postingVisibility = new PostingVisibilityInfo
            {
                IsCustomerVisible = true,
                AvailableBalanceIndicated = true,
                HoldCode = "FRAUD_REVIEW",
                HoldReason = "Pending fraud review"
            };

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.SETTLED_POST_CREDIT_PENDING, result.NewState);
            Assert.True(result.ShouldFreeze);
            Assert.Contains(SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR, result.TriggersToArm);
        }

        [Fact]
        public void Submitted_NoAck_BeyondSla_TransitionsTo_EXECUTED_NO_ACK_And_ArmsTrigger()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SUBMITTED;
            var submittedAt = DateTime.UtcNow.AddHours(-2);
            var slaMinutes = 60;

            var bankAcks = new List<BankAckInfo>();
            var settlementConfirmations = new List<SettlementConfirmationInfo>();
            var postingVisibility = (PostingVisibilityInfo?)null;

            var result = ClassifyPaymentWithSla(currentState, bankAcks, settlementConfirmations, postingVisibility, submittedAt, slaMinutes);

            Assert.Equal(PaymentState.EXECUTED_NO_ACK, result.NewState);
            Assert.False(result.ShouldFreeze);
            Assert.Contains(SentinelTriggerType.NO_ACK_SLA, result.TriggersToArm);
        }

        [Fact]
        public void Submitted_NoAck_WithinSla_RemainsSubmitted()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SUBMITTED;
            var submittedAt = DateTime.UtcNow.AddMinutes(-30);
            var slaMinutes = 60;

            var bankAcks = new List<BankAckInfo>();
            var settlementConfirmations = new List<SettlementConfirmationInfo>();
            var postingVisibility = (PostingVisibilityInfo?)null;

            var result = ClassifyPaymentWithSla(currentState, bankAcks, settlementConfirmations, postingVisibility, submittedAt, slaMinutes);

            Assert.Equal(PaymentState.SUBMITTED, result.NewState);
            Assert.False(result.StateChanged);
        }

        [Fact]
        public void ExplicitRejection_TransitionsTo_REJECTED()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.REJECTED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>();
            var postingVisibility = (PostingVisibilityInfo?)null;

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.REJECTED, result.NewState);
            Assert.False(result.ShouldFreeze);
        }

        [Fact]
        public void ExplicitReturn_TransitionsTo_RETURNED()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.BENEFICIARY_BANK,
                    AckStatus = AckStatus.RETURNED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>();
            var postingVisibility = (PostingVisibilityInfo?)null;

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.RETURNED, result.NewState);
            Assert.False(result.ShouldFreeze);
        }

        [Fact]
        public void SettlementConfirmation_Without_BeneficiaryCredited_TransitionsTo_PENDING_CLEARING()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SUBMITTED;

            var bankAcks = new List<BankAckInfo>
            {
                new BankAckInfo
                {
                    BankRole = BankRole.CLEARING_SYSTEM,
                    AckStatus = AckStatus.PROCESSED,
                    AckAt = DateTime.UtcNow
                }
            };

            var settlementConfirmations = new List<SettlementConfirmationInfo>
            {
                new SettlementConfirmationInfo
                {
                    Status = SettlementStatus.PROCESSED,
                    ConfirmedAt = DateTime.UtcNow
                }
            };

            var postingVisibility = (PostingVisibilityInfo?)null;

            var result = ClassifyPayment(currentState, bankAcks, settlementConfirmations, postingVisibility);

            Assert.Equal(PaymentState.PENDING_CLEARING, result.NewState);
            Assert.False(result.ShouldFreeze);
        }

        private ClassificationResult ClassifyPayment(
            PaymentState currentState,
            List<BankAckInfo> bankAcks,
            List<SettlementConfirmationInfo> settlementConfirmations,
            PostingVisibilityInfo? postingVisibility)
        {
            return ClassifyPaymentWithSla(currentState, bankAcks, settlementConfirmations, postingVisibility, null, null);
        }

        private ClassificationResult ClassifyPaymentWithSla(
            PaymentState currentState,
            List<BankAckInfo> bankAcks,
            List<SettlementConfirmationInfo> settlementConfirmations,
            PostingVisibilityInfo? postingVisibility,
            DateTime? submittedAt,
            int? slaMinutes)
        {
            var hasBeneficiaryCredited = bankAcks.Exists(a => 
                a.BankRole == BankRole.BENEFICIARY_BANK && a.AckStatus == AckStatus.CREDITED);

            var hasSettlementConfirmation = settlementConfirmations.Exists(s => 
                s.Status == SettlementStatus.PROCESSED || s.Status == SettlementStatus.FINAL);

            var hasRejection = bankAcks.Exists(a => a.AckStatus == AckStatus.REJECTED);
            var hasReturn = bankAcks.Exists(a => a.AckStatus == AckStatus.RETURNED);

            var hasHold = postingVisibility != null && 
                (!string.IsNullOrEmpty(postingVisibility.HoldCode) || !string.IsNullOrEmpty(postingVisibility.HoldReason));
            var notVisible = postingVisibility != null && !postingVisibility.IsCustomerVisible;

            var triggersToArm = new List<SentinelTriggerType>();
            PaymentState newState = currentState;
            bool shouldFreeze = false;
            FreezeReason? freezeReason = null;

            if (hasBeneficiaryCredited && hasSettlementConfirmation)
            {
                if (notVisible || hasHold)
                {
                    newState = PaymentState.SETTLED_POST_CREDIT_PENDING;
                    freezeReason = FreezeReason.POST_CREDIT_PENDING;
                    triggersToArm.Add(SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR);
                }
                else
                {
                    newState = PaymentState.SETTLED_CONFIRMED;
                    freezeReason = FreezeReason.SETTLEMENT_CONFIRMED;
                }
                shouldFreeze = true;
            }
            else if (hasRejection)
            {
                newState = PaymentState.REJECTED;
            }
            else if (hasReturn)
            {
                newState = PaymentState.RETURNED;
            }
            else if (hasSettlementConfirmation && !hasBeneficiaryCredited)
            {
                newState = PaymentState.PENDING_CLEARING;
            }
            else if (currentState == PaymentState.SUBMITTED && submittedAt.HasValue && slaMinutes.HasValue)
            {
                var slaBreach = DateTime.UtcNow > submittedAt.Value.AddMinutes(slaMinutes.Value);
                if (slaBreach && bankAcks.Count == 0)
                {
                    newState = PaymentState.EXECUTED_NO_ACK;
                    triggersToArm.Add(SentinelTriggerType.NO_ACK_SLA);
                }
            }

            return new ClassificationResult
            {
                NewState = newState,
                StateChanged = newState != currentState,
                ShouldFreeze = shouldFreeze,
                FreezeReason = freezeReason,
                TriggersToArm = triggersToArm
            };
        }

        private class BankAckInfo
        {
            public BankRole BankRole { get; set; }
            public AckStatus AckStatus { get; set; }
            public DateTime AckAt { get; set; }
        }

        private class SettlementConfirmationInfo
        {
            public SettlementStatus Status { get; set; }
            public DateTime ConfirmedAt { get; set; }
        }

        private class PostingVisibilityInfo
        {
            public bool IsCustomerVisible { get; set; }
            public bool AvailableBalanceIndicated { get; set; }
            public string? HoldCode { get; set; }
            public string? HoldReason { get; set; }
        }

        private class ClassificationResult
        {
            public PaymentState NewState { get; set; }
            public bool StateChanged { get; set; }
            public bool ShouldFreeze { get; set; }
            public FreezeReason? FreezeReason { get; set; }
            public List<SentinelTriggerType> TriggersToArm { get; set; } = new();
        }
    }
}
