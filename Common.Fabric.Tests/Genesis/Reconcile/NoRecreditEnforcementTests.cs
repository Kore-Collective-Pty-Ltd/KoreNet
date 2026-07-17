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
    public class NoRecreditEnforcementTests
    {
        private readonly Mock<ILogger<GenesisReconcilePlanner>> _loggerMock;
        private readonly Mock<ICoreLedgerDataService> _coreLedgerMock;
        private readonly Mock<IKoreLedgerDataService> _koreLedgerMock;
        private readonly Mock<IAuditTrail> _auditTrailMock;
        private readonly IOptions<GenesisReconcileConfig> _configOptions;
        private readonly GenesisReconcilePlanner _planner;

        public NoRecreditEnforcementTests()
        {
            _loggerMock = new Mock<ILogger<GenesisReconcilePlanner>>();
            _coreLedgerMock = new Mock<ICoreLedgerDataService>();
            _koreLedgerMock = new Mock<IKoreLedgerDataService>();
            _auditTrailMock = new Mock<IAuditTrail>();
            _configOptions = Options.Create(new GenesisReconcileConfig
            {
                NoRecredit = true,
                ResendPolicy = "INCOMPLETE_ONLY",
                PreserveRefs = true
            });

            _planner = new GenesisReconcilePlanner(
                _loggerMock.Object,
                _coreLedgerMock.Object,
                _koreLedgerMock.Object,
                _auditTrailMock.Object,
                _configOptions);
        }

        [Fact]
        public void ClassifyTransaction_SettledTransaction_ReturnsCompleted()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-SETTLED-001",
                BankCode = "ABSA",
                Currency = "ZAR",
                Amount = 100000m,
                CoreLedgerStatus = "SETTLED",
                KoreLedgerStatus = "VERIFIED",
                HasBankAck = true,
                HasOpsNotification = true
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.COMPLETED, result);
        }

        [Fact]
        public void ClassifyTransaction_PostedAndSynced_ReturnsCompleted()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-POSTED-001",
                BankCode = "FNB",
                Currency = "ZAR",
                Amount = 50000m,
                CoreLedgerStatus = "POSTED",
                KoreLedgerStatus = "SYNCED",
                HasBankAck = true,
                HasOpsNotification = true
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.COMPLETED, result);
        }

        [Fact]
        public void ClassifyTransaction_PostedAndAnchored_ReturnsCompleted()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-ANCHORED-001",
                BankCode = "STANDARD",
                Currency = "ZAR",
                Amount = 75000m,
                CoreLedgerStatus = "POSTED",
                KoreLedgerStatus = "ANCHORED",
                HasBankAck = true,
                HasOpsNotification = true
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.COMPLETED, result);
        }

        [Fact]
        public async Task CreatePlanAsync_SettledTransactions_NoActionsGenerated()
        {
            var runId = "GR-NORECREDIT-001";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "SETTLED", HasBankAck = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "SETTLED", HasBankAck = true },
                new() { TransactionId = "TXN-003", BankCode = "STANDARD", Currency = "ZAR", Amount = 300000m, Status = "SETTLED", HasBankAck = true }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "VERIFIED", HasOpsNotification = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "VERIFIED", HasOpsNotification = true },
                new() { TransactionId = "TXN-003", BankCode = "STANDARD", Currency = "ZAR", Amount = 300000m, Status = "VERIFIED", HasOpsNotification = true }
            };

            _coreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(coreTxns);

            _koreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(koreTxns);

            var plan = await _planner.CreatePlanAsync(request, runId);

            Assert.Equal(3, plan.TotalTransactions);
            Assert.Equal(3, plan.CompletedCount);
            Assert.Empty(plan.Actions);
        }

        [Fact]
        public async Task CreatePlanAsync_MixedTransactions_OnlyIncompleteActionsGenerated()
        {
            var runId = "GR-NORECREDIT-002";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-SETTLED", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "SETTLED", HasBankAck = true },
                new() { TransactionId = "TXN-INCOMPLETE", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "POSTED", HasBankAck = false }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-SETTLED", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "VERIFIED", HasOpsNotification = true },
                new() { TransactionId = "TXN-INCOMPLETE", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "SYNCED", HasOpsNotification = true }
            };

            _coreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(coreTxns);

            _koreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(koreTxns);

            var plan = await _planner.CreatePlanAsync(request, runId);

            Assert.Equal(2, plan.TotalTransactions);
            Assert.Equal(1, plan.CompletedCount);
            Assert.Single(plan.Actions);
            Assert.Equal("TXN-INCOMPLETE", plan.Actions[0].TransactionId);
        }

        [Fact]
        public async Task CreatePlanAsync_ActionTypes_AreResendNotCreate()
        {
            var runId = "GR-NORECREDIT-003";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "POSTED", HasBankAck = false },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "PENDING", HasBankAck = true, WorkflowStage = "EXECUTE" }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 100000m, Status = "SYNCED", HasOpsNotification = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 200000m, Status = "PROCESSING", HasOpsNotification = false }
            };

            _coreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(coreTxns);

            _koreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(koreTxns);

            var plan = await _planner.CreatePlanAsync(request, runId);

            foreach (var action in plan.Actions)
            {
                Assert.DoesNotContain("CREATE", action.ActionType);
                Assert.DoesNotContain("NEW", action.ActionType);
                Assert.True(
                    action.ActionType.StartsWith("RESEND") ||
                    action.ActionType.StartsWith("RESUME") ||
                    action.ActionType.StartsWith("RETRY"),
                    $"Action type {action.ActionType} should be a resend/resume/retry operation, not a create operation");
            }
        }

        [Fact]
        public async Task CreatePlanAsync_DataRequiredTransactions_FlaggedButNoActions()
        {
            var runId = "GR-NORECREDIT-004";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-MISSING-DATA", BankCode = "", Currency = "ZAR", Amount = 100000m, Status = "POSTED", HasBankAck = false }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-MISSING-DATA", BankCode = "", Currency = "ZAR", Amount = 100000m, Status = "SYNCED", HasOpsNotification = true }
            };

            _coreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(coreTxns);

            _koreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(koreTxns);

            var plan = await _planner.CreatePlanAsync(request, runId);

            Assert.Equal(1, plan.TotalTransactions);
            Assert.Equal(1, plan.DataRequiredCount);
            Assert.Empty(plan.Actions);
            Assert.Single(plan.Exceptions);
            Assert.Equal("TXN-MISSING-DATA", plan.Exceptions[0].TransactionId);
        }

        [Fact]
        public async Task CreatePlanAsync_ZeroAmountTransactions_Excluded()
        {
            var runId = "GR-NORECREDIT-005";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE,
                MinAmount = 0
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-ZERO", BankCode = "ABSA", Currency = "ZAR", Amount = 0m, Status = "POSTED", HasBankAck = false },
                new() { TransactionId = "TXN-POSITIVE", BankCode = "FNB", Currency = "ZAR", Amount = 100m, Status = "POSTED", HasBankAck = false }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-ZERO", BankCode = "ABSA", Currency = "ZAR", Amount = 0m, Status = "SYNCED", HasOpsNotification = true },
                new() { TransactionId = "TXN-POSITIVE", BankCode = "FNB", Currency = "ZAR", Amount = 100m, Status = "SYNCED", HasOpsNotification = true }
            };

            _coreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(coreTxns);

            _koreLedgerMock.Setup(x => x.GetTransactionsAsync(
                It.IsAny<string>(),
                It.IsAny<TargetScope>(),
                It.IsAny<TimeWindow?>(),
                It.IsAny<decimal>(),
                It.IsAny<List<string>?>(),
                It.IsAny<CancellationToken>()))
                .ReturnsAsync(koreTxns);

            var plan = await _planner.CreatePlanAsync(request, runId);

            Assert.Single(plan.Actions);
            Assert.Equal("TXN-POSITIVE", plan.Actions[0].TransactionId);
        }
    }
}
