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
    public class GenesisReconcilePlannerTests
    {
        private readonly Mock<ILogger<GenesisReconcilePlanner>> _loggerMock;
        private readonly Mock<ICoreLedgerDataService> _coreLedgerMock;
        private readonly Mock<IKoreLedgerDataService> _koreLedgerMock;
        private readonly Mock<IAuditTrail> _auditTrailMock;
        private readonly IOptions<GenesisReconcileConfig> _configOptions;
        private readonly GenesisReconcilePlanner _planner;

        public GenesisReconcilePlannerTests()
        {
            _loggerMock = new Mock<ILogger<GenesisReconcilePlanner>>();
            _coreLedgerMock = new Mock<ICoreLedgerDataService>();
            _koreLedgerMock = new Mock<IKoreLedgerDataService>();
            _auditTrailMock = new Mock<IAuditTrail>();
            _configOptions = Options.Create(new GenesisReconcileConfig());

            _planner = new GenesisReconcilePlanner(
                _loggerMock.Object,
                _coreLedgerMock.Object,
                _koreLedgerMock.Object,
                _auditTrailMock.Object,
                _configOptions);
        }

        [Fact]
        public void ClassifyTransaction_CompletedTransaction_ReturnsCompleted()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-001",
                BankCode = "ABSA",
                Currency = "ZAR",
                Amount = 1000m,
                CoreLedgerStatus = "POSTED",
                KoreLedgerStatus = "SYNCED",
                HasBankAck = true,
                HasOpsNotification = true
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.COMPLETED, result);
        }

        [Fact]
        public void ClassifyTransaction_MissingBankAck_ReturnsIncompleteAck()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-002",
                BankCode = "FNB",
                Currency = "ZAR",
                Amount = 2000m,
                CoreLedgerStatus = "POSTED",
                KoreLedgerStatus = "SYNCED",
                HasBankAck = false,
                HasOpsNotification = true
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.INCOMPLETE_ACK, result);
        }

        [Fact]
        public void ClassifyTransaction_MissingOpsNotification_ReturnsIncompleteOpsNotify()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-003",
                BankCode = "STANDARD",
                Currency = "ZAR",
                Amount = 3000m,
                CoreLedgerStatus = "POSTED",
                KoreLedgerStatus = "SYNCED",
                HasBankAck = true,
                HasOpsNotification = false
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.INCOMPLETE_OPS_NOTIFY, result);
        }

        [Fact]
        public void ClassifyTransaction_StuckPending_ReturnsStuckPending()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-004",
                BankCode = "NEDBANK",
                Currency = "ZAR",
                Amount = 4000m,
                CoreLedgerStatus = "PENDING",
                KoreLedgerStatus = "PROCESSING",
                HasBankAck = true,
                HasOpsNotification = true,
                WorkflowStage = "EXECUTE"
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.STUCK_PENDING, result);
        }

        [Fact]
        public void ClassifyTransaction_MissingRequiredData_ReturnsDataRequired()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-005",
                BankCode = "",
                Currency = "ZAR",
                Amount = 5000m
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.DATA_REQUIRED, result);
        }

        [Fact]
        public void ClassifyTransaction_ZeroAmount_ReturnsDataRequired()
        {
            var transaction = new ReconcileTransaction
            {
                TransactionId = "TXN-006",
                BankCode = "ABSA",
                Currency = "ZAR",
                Amount = 0m
            };

            var result = _planner.ClassifyTransaction(transaction);

            Assert.Equal(TransactionClassification.DATA_REQUIRED, result);
        }

        [Fact]
        public void GenerateIdempotencyKey_SameInputs_ReturnsSameKey()
        {
            var key1 = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_BANK_ACK", "UETR-123", "v1");
            var key2 = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_BANK_ACK", "UETR-123", "v1");

            Assert.Equal(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentTransactionId_ReturnsDifferentKey()
        {
            var key1 = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_BANK_ACK", "UETR-123", "v1");
            var key2 = _planner.GenerateIdempotencyKey("TXN-002", "RESEND_BANK_ACK", "UETR-123", "v1");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentActionType_ReturnsDifferentKey()
        {
            var key1 = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_BANK_ACK", "UETR-123", "v1");
            var key2 = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_OPS_NOTIFY", "UETR-123", "v1");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_NullPreservedRef_ReturnsValidKey()
        {
            var key = _planner.GenerateIdempotencyKey("TXN-001", "RESEND_BANK_ACK", null, "v1");

            Assert.NotNull(key);
            Assert.NotEmpty(key);
            Assert.Equal(64, key.Length);
        }

        [Fact]
        public void ComputeConfigHash_SameConfig_ReturnsSameHash()
        {
            var config = new GenesisReconcileConfig
            {
                NoRecredit = true,
                ResendPolicy = "INCOMPLETE_ONLY",
                PreserveRefs = true
            };

            var hash1 = _planner.ComputeConfigHash(config);
            var hash2 = _planner.ComputeConfigHash(config);

            Assert.Equal(hash1, hash2);
        }

        [Fact]
        public void ComputeConfigHash_DifferentConfig_ReturnsDifferentHash()
        {
            var config1 = new GenesisReconcileConfig { NoRecredit = true };
            var config2 = new GenesisReconcileConfig { NoRecredit = false };

            var hash1 = _planner.ComputeConfigHash(config1);
            var hash2 = _planner.ComputeConfigHash(config2);

            Assert.NotEqual(hash1, hash2);
        }

        [Fact]
        public async Task CreatePlanAsync_WithMixedTransactions_ClassifiesCorrectly()
        {
            var runId = "GR-TEST-001";
            var request = new GenesisReconcileRequest
            {
                Environment = "uat",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.DRY_RUN
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "POSTED", HasBankAck = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 2000m, Status = "POSTED", HasBankAck = false },
                new() { TransactionId = "TXN-003", BankCode = "STANDARD", Currency = "ZAR", Amount = 3000m, Status = "PENDING", HasBankAck = true, WorkflowStage = "EXECUTE" }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "SYNCED", HasOpsNotification = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 2000m, Status = "SYNCED", HasOpsNotification = true },
                new() { TransactionId = "TXN-003", BankCode = "STANDARD", Currency = "ZAR", Amount = 3000m, Status = "PROCESSING", HasOpsNotification = true }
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
            Assert.Equal(1, plan.CompletedCount);
            Assert.Equal(1, plan.IncompleteAckCount);
            Assert.Equal(1, plan.StuckPendingCount);
            Assert.Equal(2, plan.Actions.Count);
        }

        [Fact]
        public async Task CreatePlanAsync_CompletedTransactionsSkipped_NoActionsGenerated()
        {
            var runId = "GR-TEST-002";
            var request = new GenesisReconcileRequest
            {
                Environment = "prod",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.EXECUTE
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "SETTLED", HasBankAck = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 2000m, Status = "POSTED", HasBankAck = true }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "VERIFIED", HasOpsNotification = true },
                new() { TransactionId = "TXN-002", BankCode = "FNB", Currency = "ZAR", Amount = 2000m, Status = "ANCHORED", HasOpsNotification = true }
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
            Assert.Equal(2, plan.CompletedCount);
            Assert.Empty(plan.Actions);
        }

        [Fact]
        public async Task CreatePlanAsync_ActionsHaveIdempotencyKeys()
        {
            var runId = "GR-TEST-003";
            var request = new GenesisReconcileRequest
            {
                Environment = "uat",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.DRY_RUN
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "POSTED", HasBankAck = false, UETR = "UETR-001" }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "SYNCED", HasOpsNotification = true }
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
            var action = plan.Actions[0];
            Assert.NotNull(action.IdempotencyKey);
            Assert.NotEmpty(action.IdempotencyKey);
            Assert.Equal(64, action.IdempotencyKey.Length);
            Assert.Equal("UETR-001", action.UETR);
        }

        [Fact]
        public async Task CreatePlanAsync_PreservesReferences()
        {
            var runId = "GR-TEST-004";
            var request = new GenesisReconcileRequest
            {
                Environment = "uat",
                TargetScope = new TargetScope { Type = TargetScopeType.ALL },
                Mode = GenesisReconcileMode.DRY_RUN
            };

            var coreTxns = new List<CoreLedgerTransaction>
            {
                new()
                {
                    TransactionId = "TXN-001",
                    BankCode = "ABSA",
                    Currency = "ZAR",
                    Amount = 1000m,
                    Status = "POSTED",
                    HasBankAck = false,
                    UETR = "UETR-PRESERVE-001",
                    InternalRef = "INT-REF-001",
                    Hash = "HASH-001"
                }
            };

            var koreTxns = new List<KoreLedgerTransaction>
            {
                new() { TransactionId = "TXN-001", BankCode = "ABSA", Currency = "ZAR", Amount = 1000m, Status = "SYNCED", HasOpsNotification = true }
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
            var action = plan.Actions[0];
            Assert.Equal("UETR-PRESERVE-001", action.UETR);
            Assert.Equal("INT-REF-001", action.InternalRef);
            Assert.Equal("HASH-001", action.PreservedHash);
        }
    }
}
