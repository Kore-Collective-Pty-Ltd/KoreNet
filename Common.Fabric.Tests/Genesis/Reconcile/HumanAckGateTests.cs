using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Genesis.Reconcile;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Genesis.Reconcile
{
    public class HumanAckGateTests
    {
        private readonly Mock<ILogger<SentinelGenesisReconcileTrigger>> _loggerMock;
        private readonly Mock<IGenesisReconcilePlanner> _plannerMock;
        private readonly Mock<IGenesisReconcileJobEnqueuer> _jobEnqueuerMock;
        private readonly Mock<IGenesisReconcileAuditService> _auditServiceMock;
        private readonly Mock<IGenesisReconcileOpsNotifier> _opsNotifierMock;
        private readonly Mock<IKillSwitchService> _killSwitchMock;
        private readonly Mock<IUniversalLickService> _lickServiceMock;
        private readonly Mock<IAuditTrail> _auditTrailMock;
        private readonly IOptions<GenesisReconcileConfig> _configOptions;
        private readonly SentinelGenesisReconcileTrigger _trigger;

        public HumanAckGateTests()
        {
            _loggerMock = new Mock<ILogger<SentinelGenesisReconcileTrigger>>();
            _plannerMock = new Mock<IGenesisReconcilePlanner>();
            _jobEnqueuerMock = new Mock<IGenesisReconcileJobEnqueuer>();
            _auditServiceMock = new Mock<IGenesisReconcileAuditService>();
            _opsNotifierMock = new Mock<IGenesisReconcileOpsNotifier>();
            _killSwitchMock = new Mock<IKillSwitchService>();
            _lickServiceMock = new Mock<IUniversalLickService>();
            _auditTrailMock = new Mock<IAuditTrail>();
            _configOptions = Options.Create(new GenesisReconcileConfig
            {
                HumanAckRequired = true,
                NoRecredit = true,
                ResendPolicy = "INCOMPLETE_ONLY",
                PreserveRefs = true
            });

            _killSwitchMock.Setup(x => x.GetStatusAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new KillSwitchStatus { IsEnabled = false });

            _lickServiceMock.Setup(x => x.ValidateLickSignatureAsync(
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LickValidationResult { IsValid = true });

            _lickServiceMock.Setup(x => x.SignPayloadAsync(
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync("mock-signature");

            _plannerMock.Setup(x => x.ComputeConfigHash(It.IsAny<GenesisReconcileConfig>()))
                .Returns("config-hash-123");

            _trigger = new SentinelGenesisReconcileTrigger(
                _loggerMock.Object,
                _plannerMock.Object,
                _jobEnqueuerMock.Object,
                _auditServiceMock.Object,
                _opsNotifierMock.Object,
                _killSwitchMock.Object,
                _lickServiceMock.Object,
                _auditTrailMock.Object,
                _configOptions);
        }

        [Fact]
        public async Task ProcessTrigger_ExecuteMode_RequiresHumanAck()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-001",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    RequireHumanAck = true,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-001",
                TotalTransactions = 10,
                CompletedCount = 5,
                IncompleteAckCount = 3,
                StuckPendingCount = 2,
                Actions = new List<ReconcileAction>
                {
                    new() { ActionId = "A1", TransactionId = "T1", ActionType = "RESEND_BANK_ACK" },
                    new() { ActionId = "A2", TransactionId = "T2", ActionType = "RESUME_WORKFLOW" }
                },
                BankBreakdown = new Dictionary<string, int> { { "ABSA", 3 }, { "FNB", 2 } }
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var result = await _trigger.ProcessTriggerAsync(trigger);

            Assert.True(result.Success);
            Assert.Equal(GenesisReconcilePhase.HUMAN_ACK_GATE, result.Phase);
            Assert.NotNull(result.AckRequest);
            Assert.Contains("ACK: RUN_GENESIS_RECONCILE", result.AckRequest.RequiredAckPhrase);
            Assert.True(result.AckRequest.NoRecreditConfirmed);
            Assert.True(result.AckRequest.IncompleteOnlyConfirmed);
            Assert.True(result.AckRequest.PreserveRefsConfirmed);

            _jobEnqueuerMock.Verify(x => x.EnqueueJobAsync(
                It.IsAny<GenesisReconcileJobMessage>(),
                It.IsAny<CancellationToken>()), Times.Never);
        }

        [Fact]
        public async Task ProcessTrigger_DryRunMode_DoesNotRequireHumanAck()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-002",
                Request = new GenesisReconcileRequest
                {
                    Environment = "uat",
                    Mode = GenesisReconcileMode.DRY_RUN,
                    RequireHumanAck = true,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-002",
                TotalTransactions = 5,
                CompletedCount = 3,
                IncompleteAckCount = 2,
                Actions = new List<ReconcileAction>
                {
                    new() { ActionId = "A1", TransactionId = "T1", ActionType = "RESEND_BANK_ACK" }
                }
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var result = await _trigger.ProcessTriggerAsync(trigger);

            Assert.True(result.Success);
            Assert.Equal(GenesisReconcilePhase.DRY_RUN_REPORT, result.Phase);
            Assert.Null(result.AckRequest);

            _jobEnqueuerMock.Verify(x => x.EnqueueJobAsync(
                It.IsAny<GenesisReconcileJobMessage>(),
                It.IsAny<CancellationToken>()), Times.Never);
        }

        [Fact]
        public async Task ValidateHumanAck_CorrectPhrase_ReturnsValid()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-003",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    RequireHumanAck = true,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-003",
                TotalTransactions = 5,
                Actions = new List<ReconcileAction>()
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var triggerResult = await _trigger.ProcessTriggerAsync(trigger);
            var runId = triggerResult.RunId;

            var ackResponse = new HumanAckResponse
            {
                RunId = runId,
                AckPhrase = $"ACK: RUN_GENESIS_RECONCILE {runId}",
                AcknowledgedBy = "test-operator"
            };

            var validationResult = await _trigger.ValidateHumanAckAsync(ackResponse);

            Assert.True(validationResult.IsValid);
        }

        [Fact]
        public async Task ValidateHumanAck_IncorrectPhrase_ReturnsInvalid()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-004",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    RequireHumanAck = true,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-004",
                TotalTransactions = 5,
                Actions = new List<ReconcileAction>()
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var triggerResult = await _trigger.ProcessTriggerAsync(trigger);
            var runId = triggerResult.RunId;

            var ackResponse = new HumanAckResponse
            {
                RunId = runId,
                AckPhrase = "WRONG PHRASE",
                AcknowledgedBy = "test-operator"
            };

            var validationResult = await _trigger.ValidateHumanAckAsync(ackResponse);

            Assert.False(validationResult.IsValid);
            Assert.Equal("INVALID_ACK_PHRASE", validationResult.ErrorCode);
        }

        [Fact]
        public async Task ValidateHumanAck_UnknownRunId_ReturnsInvalid()
        {
            var ackResponse = new HumanAckResponse
            {
                RunId = "UNKNOWN-RUN-ID",
                AckPhrase = "ACK: RUN_GENESIS_RECONCILE UNKNOWN-RUN-ID",
                AcknowledgedBy = "test-operator"
            };

            var validationResult = await _trigger.ValidateHumanAckAsync(ackResponse);

            Assert.False(validationResult.IsValid);
            Assert.Equal("RUN_NOT_FOUND", validationResult.ErrorCode);
        }

        [Fact]
        public async Task ContinueAfterAck_ValidAck_EnqueuesJobs()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-005",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    RequireHumanAck = true,
                    NotifyOps = false,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                    MaxBatchSize = 100
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-005",
                TotalTransactions = 10,
                CompletedCount = 5,
                IncompleteAckCount = 5,
                Actions = new List<ReconcileAction>
                {
                    new() { ActionId = "A1", TransactionId = "T1", ActionType = "RESEND_BANK_ACK", IdempotencyKey = "key1" },
                    new() { ActionId = "A2", TransactionId = "T2", ActionType = "RESEND_BANK_ACK", IdempotencyKey = "key2" },
                    new() { ActionId = "A3", TransactionId = "T3", ActionType = "RESEND_BANK_ACK", IdempotencyKey = "key3" }
                }
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var triggerResult = await _trigger.ProcessTriggerAsync(trigger);
            var runId = triggerResult.RunId;

            var ackResponse = new HumanAckResponse
            {
                RunId = runId,
                AckPhrase = $"ACK: RUN_GENESIS_RECONCILE {runId}",
                AcknowledgedBy = "test-operator"
            };

            var continueResult = await _trigger.ContinueAfterAckAsync(runId, ackResponse);

            Assert.True(continueResult.Success);
            Assert.Equal(GenesisReconcilePhase.POST_RUN, continueResult.Phase);
            Assert.NotNull(continueResult.Certificate);

            _jobEnqueuerMock.Verify(x => x.EnqueueJobAsync(
                It.IsAny<GenesisReconcileJobMessage>(),
                It.IsAny<CancellationToken>()), Times.AtLeastOnce);
        }

        [Fact]
        public async Task ContinueAfterAck_InvalidAck_DoesNotEnqueueJobs()
        {
            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-006",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    RequireHumanAck = true,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var plan = new ReconcilePlan
            {
                RunId = "GR-TEST-006",
                TotalTransactions = 5,
                Actions = new List<ReconcileAction>
                {
                    new() { ActionId = "A1", TransactionId = "T1", ActionType = "RESEND_BANK_ACK" }
                }
            };

            _plannerMock.Setup(x => x.CreatePlanAsync(
                It.IsAny<GenesisReconcileRequest>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(plan);

            var triggerResult = await _trigger.ProcessTriggerAsync(trigger);
            var runId = triggerResult.RunId;

            var ackResponse = new HumanAckResponse
            {
                RunId = runId,
                AckPhrase = "INVALID PHRASE",
                AcknowledgedBy = "test-operator"
            };

            var continueResult = await _trigger.ContinueAfterAckAsync(runId, ackResponse);

            Assert.False(continueResult.Success);
            Assert.Equal(GenesisReconcilePhase.HUMAN_ACK_GATE, continueResult.Phase);
            Assert.Equal("INVALID_ACK_PHRASE", continueResult.ErrorCode);

            _jobEnqueuerMock.Verify(x => x.EnqueueJobAsync(
                It.IsAny<GenesisReconcileJobMessage>(),
                It.IsAny<CancellationToken>()), Times.Never);
        }

        [Fact]
        public async Task ProcessTrigger_KillSwitchEnabled_ReturnsError()
        {
            _killSwitchMock.Setup(x => x.GetStatusAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new KillSwitchStatus
                {
                    IsEnabled = true,
                    Reason = "Emergency maintenance"
                });

            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerTypeValue = "KRPT.Sentinel.GenesisReconcile.v1",
                TriggerIdValue = "KRPT-TEST-007",
                Request = new GenesisReconcileRequest
                {
                    Environment = "prod",
                    Mode = GenesisReconcileMode.EXECUTE,
                    TargetScope = new TargetScope { Type = TargetScopeType.ALL }
                },
                SignerId = "test-signer"
            };

            var result = await _trigger.ProcessTriggerAsync(trigger);

            Assert.False(result.Success);
            Assert.Equal("KILL_SWITCH_ENABLED", result.ErrorCode);
            Assert.Contains("Emergency maintenance", result.ErrorMessage);
        }
    }
}
