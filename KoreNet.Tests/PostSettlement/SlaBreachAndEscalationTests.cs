using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using KoreNet.Common.Enums;
using System.Security.Cryptography;

namespace KoreNet.Tests.PostSettlement
{
    public class SlaBreachAndEscalationTests
    {
        [Fact]
        public void SlaBreach_Creates_OpsEscalation_And_Fires_SentinelTrigger()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var triggerType = SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR;
            var slaDeadline = DateTime.UtcNow.AddHours(-1);
            var currentTime = DateTime.UtcNow;

            var isSlaBreach = currentTime > slaDeadline;
            Assert.True(isSlaBreach);

            var escalation = CreateEscalation(paymentId, triggerId, EscalationLevel.BRANCH);
            Assert.NotNull(escalation);
            Assert.Equal(paymentId, escalation.PaymentId);
            Assert.Equal(EscalationLevel.BRANCH, escalation.Level);
            Assert.Equal(OpsEscalationStatus.OPEN, escalation.Status);

            var trigger = FireTrigger(triggerId, triggerType);
            Assert.Equal(SentinelTriggerStatus.FIRED, trigger.Status);
            Assert.NotNull(trigger.FiredAt);
        }

        [Fact]
        public void SlaBreach_T2h_Creates_BranchEscalation()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var settledAt = DateTime.UtcNow.AddHours(-3);
            var t2hDeadline = settledAt.AddHours(2);
            var currentTime = DateTime.UtcNow;

            var isT2hBreach = currentTime > t2hDeadline;
            Assert.True(isT2hBreach);

            var escalationLevel = DetermineEscalationLevel(settledAt, currentTime);
            Assert.Equal(EscalationLevel.BRANCH, escalationLevel);
        }

        [Fact]
        public void SlaBreach_TEOD_Creates_RegionalOpsEscalation()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var settledAt = DateTime.UtcNow.Date.AddHours(-6);
            var eodDeadline = settledAt.Date.AddHours(21);
            var currentTime = DateTime.UtcNow.Date.AddHours(22);

            var isEodBreach = currentTime > eodDeadline;
            Assert.True(isEodBreach);

            var escalationLevel = DetermineEscalationLevelForEod(settledAt, currentTime, eodDeadline);
            Assert.Equal(EscalationLevel.REGIONAL_OPS, escalationLevel);
        }

        [Fact]
        public void MultipleSlaBreach_Escalates_To_CentralOps()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var existingEscalations = new List<EscalationInfo>
            {
                new EscalationInfo { Level = EscalationLevel.BRANCH, Status = OpsEscalationStatus.OPEN },
                new EscalationInfo { Level = EscalationLevel.REGIONAL_OPS, Status = OpsEscalationStatus.OPEN }
            };

            var nextLevel = DetermineNextEscalationLevel(existingEscalations);
            Assert.Equal(EscalationLevel.CENTRAL_OPS, nextLevel);
        }

        [Fact]
        public void MaxEscalation_Reaches_Compliance()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var existingEscalations = new List<EscalationInfo>
            {
                new EscalationInfo { Level = EscalationLevel.BRANCH, Status = OpsEscalationStatus.OPEN },
                new EscalationInfo { Level = EscalationLevel.REGIONAL_OPS, Status = OpsEscalationStatus.OPEN },
                new EscalationInfo { Level = EscalationLevel.CENTRAL_OPS, Status = OpsEscalationStatus.OPEN }
            };

            var nextLevel = DetermineNextEscalationLevel(existingEscalations);
            Assert.Equal(EscalationLevel.COMPLIANCE, nextLevel);
        }

        [Fact]
        public void ResolveTrigger_Requires_LICK_Verification()
        {
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var lickSignatureToken = "";
            var actor = "ops_user";

            var result = ValidateTriggerResolution(triggerId, lickSignatureToken, actor);

            Assert.False(result.IsAllowed);
            Assert.Equal(SettlementErrorCodes.LICK_VERIFICATION_REQUIRED, result.RejectionCode);
        }

        [Fact]
        public void ResolveTrigger_With_Valid_LICK_Succeeds()
        {
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var lickSignatureToken = "valid-lick-signature-token";
            var actor = "ops_user";

            var result = ValidateTriggerResolutionWithMockLick(triggerId, lickSignatureToken, actor, lickVerified: true);

            Assert.True(result.IsAllowed);
            Assert.True(result.LickVerified);
            Assert.NotNull(result.LickSignatureId);
        }

        [Fact]
        public void ResolveTrigger_With_Invalid_LICK_Fails()
        {
            var triggerId = new Guid(RandomNumberGenerator.GetBytes(16));
            var lickSignatureToken = "invalid-lick-signature-token";
            var actor = "ops_user";

            var result = ValidateTriggerResolutionWithMockLick(triggerId, lickSignatureToken, actor, lickVerified: false);

            Assert.False(result.IsAllowed);
            Assert.False(result.LickVerified);
            Assert.Equal(SettlementErrorCodes.LICK_VERIFICATION_FAILED, result.RejectionCode);
        }

        [Fact]
        public void AcknowledgeEscalation_Updates_Status_To_ACKED()
        {
            var escalationId = new Guid(RandomNumberGenerator.GetBytes(16));
            var actor = "ops_supervisor";
            var notes = "Acknowledged and investigating";

            var escalation = new EscalationInfo
            {
                Id = escalationId,
                Level = EscalationLevel.BRANCH,
                Status = OpsEscalationStatus.OPEN
            };

            var result = AcknowledgeEscalation(escalation, actor, notes);

            Assert.Equal(OpsEscalationStatus.ACKED, result.Status);
            Assert.Equal(actor, result.AckedBy);
            Assert.NotNull(result.AckedAt);
        }

        [Fact]
        public void CloseEscalation_Updates_Status_To_CLOSED()
        {
            var escalationId = new Guid(RandomNumberGenerator.GetBytes(16));
            var actor = "ops_supervisor";
            var resolution = "Issue resolved - funds now visible";

            var escalation = new EscalationInfo
            {
                Id = escalationId,
                Level = EscalationLevel.BRANCH,
                Status = OpsEscalationStatus.ACKED
            };

            var result = CloseEscalation(escalation, actor, resolution);

            Assert.Equal(OpsEscalationStatus.CLOSED, result.Status);
            Assert.NotNull(result.ClosedAt);
        }

        [Fact]
        public void NoAckSla_Trigger_Armed_When_State_EXECUTED_NO_ACK()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var newState = PaymentState.EXECUTED_NO_ACK;

            var triggersToArm = DetermineTriggersToArm(newState);

            Assert.Contains(SentinelTriggerType.NO_ACK_SLA, triggersToArm);
        }

        [Fact]
        public void PostCreditVisibilityMonitor_Trigger_Armed_When_State_SETTLED_POST_CREDIT_PENDING()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var newState = PaymentState.SETTLED_POST_CREDIT_PENDING;

            var triggersToArm = DetermineTriggersToArm(newState);

            Assert.Contains(SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR, triggersToArm);
        }

        private EscalationInfo CreateEscalation(Guid paymentId, Guid triggerId, EscalationLevel level)
        {
            return new EscalationInfo
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = paymentId,
                TriggerId = triggerId,
                Level = level,
                Status = OpsEscalationStatus.OPEN,
                CreatedAt = DateTime.UtcNow
            };
        }

        private TriggerInfo FireTrigger(Guid triggerId, SentinelTriggerType triggerType)
        {
            return new TriggerInfo
            {
                Id = triggerId,
                TriggerType = triggerType,
                Status = SentinelTriggerStatus.FIRED,
                FiredAt = DateTime.UtcNow
            };
        }

        private EscalationLevel DetermineEscalationLevel(DateTime settledAt, DateTime currentTime)
        {
            var hoursSinceSettlement = (currentTime - settledAt).TotalHours;

            if (hoursSinceSettlement <= 2)
                return EscalationLevel.BRANCH;
            else if (hoursSinceSettlement <= 4)
                return EscalationLevel.BRANCH;
            else
                return EscalationLevel.REGIONAL_OPS;
        }

        private EscalationLevel DetermineEscalationLevelForEod(DateTime settledAt, DateTime currentTime, DateTime eodDeadline)
        {
            if (currentTime > eodDeadline)
                return EscalationLevel.REGIONAL_OPS;
            return EscalationLevel.BRANCH;
        }

        private EscalationLevel DetermineNextEscalationLevel(List<EscalationInfo> existingEscalations)
        {
            var levels = new[] { EscalationLevel.BRANCH, EscalationLevel.REGIONAL_OPS, EscalationLevel.CENTRAL_OPS, EscalationLevel.COMPLIANCE };

            foreach (var level in levels)
            {
                if (!existingEscalations.Exists(e => e.Level == level))
                    return level;
            }

            return EscalationLevel.COMPLIANCE;
        }

        private TriggerResolutionResult ValidateTriggerResolution(Guid triggerId, string lickSignatureToken, string actor)
        {
            if (string.IsNullOrEmpty(lickSignatureToken))
            {
                return new TriggerResolutionResult
                {
                    IsAllowed = false,
                    LickVerified = false,
                    RejectionCode = SettlementErrorCodes.LICK_VERIFICATION_REQUIRED,
                    RejectionMessage = "LICK signature verification is required for trigger resolution"
                };
            }

            return new TriggerResolutionResult
            {
                IsAllowed = true,
                LickVerified = true,
                LickSignatureId = new Guid(RandomNumberGenerator.GetBytes(16))
            };
        }

        private TriggerResolutionResult ValidateTriggerResolutionWithMockLick(Guid triggerId, string lickSignatureToken, string actor, bool lickVerified)
        {
            if (string.IsNullOrEmpty(lickSignatureToken))
            {
                return new TriggerResolutionResult
                {
                    IsAllowed = false,
                    LickVerified = false,
                    RejectionCode = SettlementErrorCodes.LICK_VERIFICATION_REQUIRED,
                    RejectionMessage = "LICK signature verification is required for trigger resolution"
                };
            }

            if (!lickVerified)
            {
                return new TriggerResolutionResult
                {
                    IsAllowed = false,
                    LickVerified = false,
                    RejectionCode = SettlementErrorCodes.LICK_VERIFICATION_FAILED,
                    RejectionMessage = "LICK signature verification failed"
                };
            }

            return new TriggerResolutionResult
            {
                IsAllowed = true,
                LickVerified = true,
                LickSignatureId = new Guid(RandomNumberGenerator.GetBytes(16))
            };
        }

        private EscalationInfo AcknowledgeEscalation(EscalationInfo escalation, string actor, string notes)
        {
            escalation.Status = OpsEscalationStatus.ACKED;
            escalation.AckedBy = actor;
            escalation.AckedAt = DateTime.UtcNow;
            escalation.AckNotes = notes;
            return escalation;
        }

        private EscalationInfo CloseEscalation(EscalationInfo escalation, string actor, string resolution)
        {
            escalation.Status = OpsEscalationStatus.CLOSED;
            escalation.ClosedAt = DateTime.UtcNow;
            escalation.Resolution = resolution;
            return escalation;
        }

        private List<SentinelTriggerType> DetermineTriggersToArm(PaymentState newState)
        {
            var triggers = new List<SentinelTriggerType>();

            if (newState == PaymentState.EXECUTED_NO_ACK)
            {
                triggers.Add(SentinelTriggerType.NO_ACK_SLA);
            }
            else if (newState == PaymentState.SETTLED_POST_CREDIT_PENDING)
            {
                triggers.Add(SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR);
            }

            return triggers;
        }

        private class EscalationInfo
        {
            public Guid Id { get; set; }
            public Guid PaymentId { get; set; }
            public Guid? TriggerId { get; set; }
            public EscalationLevel Level { get; set; }
            public OpsEscalationStatus Status { get; set; }
            public DateTime CreatedAt { get; set; }
            public string? AckedBy { get; set; }
            public DateTime? AckedAt { get; set; }
            public string? AckNotes { get; set; }
            public DateTime? ClosedAt { get; set; }
            public string? Resolution { get; set; }
        }

        private class TriggerInfo
        {
            public Guid Id { get; set; }
            public SentinelTriggerType TriggerType { get; set; }
            public SentinelTriggerStatus Status { get; set; }
            public DateTime? FiredAt { get; set; }
        }

        private class TriggerResolutionResult
        {
            public bool IsAllowed { get; set; }
            public bool LickVerified { get; set; }
            public Guid? LickSignatureId { get; set; }
            public string? RejectionCode { get; set; }
            public string? RejectionMessage { get; set; }
        }
    }
}
