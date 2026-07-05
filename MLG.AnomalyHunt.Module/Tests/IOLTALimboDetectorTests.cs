using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Detectors;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Tests
{
    /// <summary>
    /// Unit tests for IOLTA Limbo Detector (Scenario A)
    /// Tests detection of bank-held funds in limbo destined for lawyer trust accounts
    /// </summary>
    public class IOLTALimboDetectorTests : IDisposable
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly IOLTALimboDetector _detector;
        private readonly MLGAnomalyHuntConfig _config;

        public IOLTALimboDetectorTests()
        {
            var options = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>()
                .UseInMemoryDatabase(databaseName: $"IOLTALimboTests_{Guid.NewGuid()}")
                .Options;

            _dbContext = new MLGAnomalyHuntDbContext(options);
            _config = CreateTestConfig();

            var logger = new Mock<ILogger<IOLTALimboDetector>>();
            _detector = new IOLTALimboDetector(_dbContext, logger.Object, _config);
        }

        private MLGAnomalyHuntConfig CreateTestConfig()
        {
            return new MLGAnomalyHuntConfig
            {
                TargetEntities = new TargetEntitiesConfig
                {
                    PrimaryEntityName = "Media Law Group",
                    RelatedEntities = new List<string> { "MLG", "Media Law", "Attorney Trust" }
                },
                DetectionThresholds = new DetectionThresholdsConfig
                {
                    SLACreditNoticeHours = 24,
                    SLARejectNoticeHours = 24,
                    LimboHoldHours = 12
                }
            };
        }

        [Fact]
        public async Task DetectAsync_WithIOLTAAccountAndCustodyIndicatorsAndBlockedSettlement_ShouldDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-001",
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                AccountToken = "****1234",
                IsIOLTA = true,
                IsTrustAccount = true,
                AccountType = "IOLTA",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-001",
                BankCode = "ABSA",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                BookingDate = DateTime.UtcNow.AddDays(-2),
                Narrative = "Settlement funds for IOLTA trust",
                UETR = "550e8400-e29b-41d4-a716-446655440000",
                IsSettlementRelated = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-001",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-2),
                CreditType = "PROVISIONAL",
                Source = "STATEMENT",
                CreditAmount = 100000m,
                Currency = "ZAR",
                IsProvisional = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            var statusEvent = new MLGStatusEventEntity
            {
                EventId = "EVT-001",
                TransactionId = transaction.Id,
                Source = "BANK_INTERNAL",
                EventType = "STATUS_CHANGE",
                EventTimeUtc = DateTime.UtcNow.AddDays(-1),
                BankInternalStatus = "COMPLIANCE HOLD",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.StatusEvents.Add(statusEvent);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.IsAnomaly);
            Assert.Equal(MLGScenarioType.IOLTA_LIMBO, result.ScenarioType);
            Assert.True(result.Severity >= CaseSeverity.MEDIUM);
            Assert.NotEmpty(result.MatchedConditions);
        }

        [Fact]
        public async Task DetectAsync_WithNonIOLTAAccount_ShouldNotDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-002",
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                AccountToken = "****5678",
                IsIOLTA = false,
                IsTrustAccount = false,
                AccountType = "OPERATING",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-002",
                BankCode = "ABSA",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 50000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                Narrative = "Regular payment",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.False(result.IsAnomaly);
        }

        [Fact]
        public async Task DetectAsync_WithIOLTAKeywordInNarrative_ShouldDetectAsIOLTADestination()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-003",
                BankCode = "FNB",
                BankName = "First National Bank",
                AccountToken = "****9012",
                IsIOLTA = false,
                IsTrustAccount = false,
                AccountType = "CHECKING",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-003",
                BankCode = "FNB",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 75000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                Narrative = "IOLTA TRUST DEPOSIT - CLIENT SETTLEMENT",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-003",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-2),
                CreditType = "SUSPENSE",
                Source = "STATEMENT",
                CreditAmount = 75000m,
                Currency = "ZAR",
                IsSuspense = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "IOLTA_LIMBO_C1"));
        }

        [Fact]
        public async Task DetectAsync_WithProperNotification_ShouldNotFlagMissingNotice()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-004",
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                AccountToken = "****3456",
                IsIOLTA = true,
                IsTrustAccount = true,
                AccountType = "IOLTA",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-004",
                BankCode = "CAPITEC",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 200000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                Narrative = "Trust deposit",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-004",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-1),
                CreditType = "POSTED",
                Source = "STATEMENT",
                CreditAmount = 200000m,
                Currency = "ZAR",
                IsPosted = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            var notification = new MLGNotificationEntity
            {
                NotificationId = "NOT-004",
                TransactionId = transaction.Id,
                AccountId = account.Id,
                Channel = "EMAIL",
                NotifyTimeUtc = DateTime.UtcNow.AddDays(-1).AddHours(1),
                NotifyType = "CREDIT",
                EvidencePointer = "/notifications/NOT-004.json",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Notifications.Add(notification);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.DoesNotContain(result.MatchedConditions, c => c.ConditionId == "IOLTA_LIMBO_C4");
        }

        [Fact]
        public async Task DetectAsync_WithGpiMilestoneReceived_ShouldDetectCustodyIndicator()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-005",
                BankCode = "BOA",
                BankName = "Bank of America",
                AccountToken = "****7890",
                IsIOLTA = true,
                IsTrustAccount = true,
                AccountType = "IOLTA",
                Currency = "USD",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-005",
                BankCode = "BOA",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 500000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-3),
                UETR = "550e8400-e29b-41d4-a716-446655440001",
                Narrative = "Wire transfer - settlement",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var gpiEvent = new MLGStatusEventEntity
            {
                EventId = "EVT-005",
                TransactionId = transaction.Id,
                Source = "SWIFT_GPI",
                EventType = "GPI_MILESTONE",
                EventTimeUtc = DateTime.UtcNow.AddDays(-3),
                GpiStatus = "ACCC",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.StatusEvents.Add(gpiEvent);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "IOLTA_LIMBO_C2"));
        }

        [Fact]
        public async Task DetectAsync_MultipleTransactions_ShouldProcessAll()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-006",
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                AccountToken = "****1111",
                IsIOLTA = true,
                IsTrustAccount = true,
                AccountType = "IOLTA",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            for (int i = 0; i < 5; i++)
            {
                var txn = new MLGTransactionEntity
                {
                    TransactionId = $"TXN-BATCH-{i}",
                    BankCode = "ABSA",
                    AccountId = account.Id,
                    Direction = "CREDIT",
                    Amount = 10000m * (i + 1),
                    Currency = "ZAR",
                    ValueDate = DateTime.UtcNow.AddDays(-i - 1),
                    Narrative = "Trust deposit",
                    CreatedAt = DateTime.UtcNow
                };
                _dbContext.Transactions.Add(txn);
            }
            await _dbContext.SaveChangesAsync();

            var windowStart = DateTime.UtcNow.AddDays(-10);
            var windowEnd = DateTime.UtcNow;

            var results = await _detector.DetectAsync(windowStart, windowEnd, "ABSA");

            Assert.NotNull(results);
        }

        public void Dispose()
        {
            _dbContext.Database.EnsureDeleted();
            _dbContext.Dispose();
        }
    }
}
