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
    /// Unit tests for Silent Credit-Reject Detector (Scenario B)
    /// Tests detection of credit followed by rejection without notification
    /// </summary>
    public class SilentCreditRejectDetectorTests : IDisposable
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly SilentCreditRejectDetector _detector;
        private readonly MLGAnomalyHuntConfig _config;

        public SilentCreditRejectDetectorTests()
        {
            var options = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>()
                .UseInMemoryDatabase(databaseName: $"SilentCreditRejectTests_{Guid.NewGuid()}")
                .Options;

            _dbContext = new MLGAnomalyHuntDbContext(options);
            _config = CreateTestConfig();

            var logger = new Mock<ILogger<SilentCreditRejectDetector>>();
            _detector = new SilentCreditRejectDetector(_dbContext, logger.Object, _config);
        }

        private MLGAnomalyHuntConfig CreateTestConfig()
        {
            return new MLGAnomalyHuntConfig
            {
                TargetEntities = new TargetEntitiesConfig
                {
                    PrimaryEntityName = "Media Law Group",
                    RelatedEntities = new List<string> { "MLG", "Media Law" }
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
        public async Task DetectAsync_WithCreditThenRejectNoNotification_ShouldDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-001",
                BankCode = "FNB",
                BankName = "First National Bank",
                AccountToken = "****2222",
                IsIOLTA = false,
                AccountType = "CHECKING",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-001",
                BankCode = "FNB",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 150000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-5),
                UETR = "550e8400-e29b-41d4-a716-446655440002",
                Narrative = "Wire transfer",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-SCR-001",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-5),
                CreditType = "POSTED",
                Source = "STATEMENT",
                CreditAmount = 150000m,
                Currency = "ZAR",
                IsPosted = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            var rejection = new MLGRejectionEntity
            {
                RejectionId = "REJ-SCR-001",
                TransactionId = transaction.Id,
                RejectTimeUtc = DateTime.UtcNow.AddDays(-3),
                RejectCode = "AC04",
                RejectReason = "Account closed",
                Source = "SWIFT",
                RejectionType = "RETURN",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Rejections.Add(rejection);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.IsAnomaly);
            Assert.Equal(MLGScenarioType.SILENT_CREDIT_REJECT, result.ScenarioType);
            Assert.True(result.Severity >= CaseSeverity.HIGH);
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C1"));
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C2"));
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C3"));
        }

        [Fact]
        public async Task DetectAsync_WithCreditThenRejectWithNotification_ShouldNotDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-002",
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                AccountToken = "****3333",
                IsIOLTA = false,
                AccountType = "CHECKING",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-002",
                BankCode = "ABSA",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 80000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-4),
                Narrative = "Payment received",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-SCR-002",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-4),
                CreditType = "POSTED",
                Source = "STATEMENT",
                CreditAmount = 80000m,
                Currency = "ZAR",
                IsPosted = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            var creditNotification = new MLGNotificationEntity
            {
                NotificationId = "NOT-SCR-002A",
                TransactionId = transaction.Id,
                AccountId = account.Id,
                Channel = "EMAIL",
                NotifyTimeUtc = DateTime.UtcNow.AddDays(-4).AddHours(2),
                NotifyType = "CREDIT",
                EvidencePointer = "/notifications/NOT-SCR-002A.json",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Notifications.Add(creditNotification);

            var rejection = new MLGRejectionEntity
            {
                RejectionId = "REJ-SCR-002",
                TransactionId = transaction.Id,
                RejectTimeUtc = DateTime.UtcNow.AddDays(-2),
                RejectCode = "AM04",
                RejectReason = "Insufficient funds",
                Source = "SWIFT",
                RejectionType = "RETURN",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Rejections.Add(rejection);

            var rejectNotification = new MLGNotificationEntity
            {
                NotificationId = "NOT-SCR-002B",
                TransactionId = transaction.Id,
                AccountId = account.Id,
                Channel = "EMAIL",
                NotifyTimeUtc = DateTime.UtcNow.AddDays(-2).AddHours(4),
                NotifyType = "REJECT",
                EvidencePointer = "/notifications/NOT-SCR-002B.json",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Notifications.Add(rejectNotification);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.DoesNotContain(result.MatchedConditions, c => c.ConditionId == "SILENT_CREDIT_REJECT_C3");
        }

        [Fact]
        public async Task DetectAsync_WithProvisionalCreditThenReject_ShouldDetectTransientCredit()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-003",
                BankCode = "BOA",
                BankName = "Bank of America",
                AccountToken = "****4444",
                IsIOLTA = false,
                AccountType = "CHECKING",
                Currency = "USD",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-003",
                BankCode = "BOA",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 250000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-6),
                UETR = "550e8400-e29b-41d4-a716-446655440003",
                Narrative = "International wire",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var provisionalCredit = new MLGCreditEntity
            {
                CreditId = "CRD-SCR-003",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-6),
                CreditType = "PROVISIONAL",
                Source = "STATEMENT",
                CreditAmount = 250000m,
                Currency = "USD",
                IsProvisional = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(provisionalCredit);

            var rejection = new MLGRejectionEntity
            {
                RejectionId = "REJ-SCR-003",
                TransactionId = transaction.Id,
                RejectTimeUtc = DateTime.UtcNow.AddDays(-4),
                RejectCode = "NARR",
                RejectReason = "Narrative/reason not provided",
                Source = "SWIFT",
                RejectionType = "RECALL",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Rejections.Add(rejection);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.IsAnomaly);
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C4"));
        }

        [Fact]
        public async Task DetectAsync_WithGpiCreditedThenReturned_ShouldDetectGpiPattern()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-004",
                BankCode = "CIRCLE_ONE",
                BankName = "Circle One Credit Union",
                AccountToken = "****5555",
                IsIOLTA = false,
                AccountType = "CHECKING",
                Currency = "USD",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-004",
                BankCode = "CIRCLE_ONE",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-7),
                UETR = "550e8400-e29b-41d4-a716-446655440004",
                Narrative = "Wire transfer",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var gpiCredited = new MLGStatusEventEntity
            {
                EventId = "EVT-SCR-004A",
                TransactionId = transaction.Id,
                Source = "SWIFT_GPI",
                EventType = "GPI_MILESTONE",
                EventTimeUtc = DateTime.UtcNow.AddDays(-7),
                GpiStatus = "ACCC",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.StatusEvents.Add(gpiCredited);

            var gpiReturned = new MLGStatusEventEntity
            {
                EventId = "EVT-SCR-004B",
                TransactionId = transaction.Id,
                Source = "SWIFT_GPI",
                EventType = "GPI_MILESTONE",
                EventTimeUtc = DateTime.UtcNow.AddDays(-5),
                GpiStatus = "RJCT",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.StatusEvents.Add(gpiReturned);

            var rejection = new MLGRejectionEntity
            {
                RejectionId = "REJ-SCR-004",
                TransactionId = transaction.Id,
                RejectTimeUtc = DateTime.UtcNow.AddDays(-5),
                RejectCode = "RJCT",
                RejectReason = "Rejected by beneficiary bank",
                Source = "SWIFT_GPI",
                RejectionType = "REJECT",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Rejections.Add(rejection);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.True(result.IsAnomaly);
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C1"));
            Assert.True(result.MatchedConditions.Any(c => c.ConditionId == "SILENT_CREDIT_REJECT_C4"));
        }

        [Fact]
        public async Task DetectAsync_WithCreditOnly_ShouldNotDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-005",
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                AccountToken = "****6666",
                IsIOLTA = false,
                AccountType = "SAVINGS",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-005",
                BankCode = "CAPITEC",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 50000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                Narrative = "Salary deposit",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-SCR-005",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-2),
                CreditType = "POSTED",
                Source = "STATEMENT",
                CreditAmount = 50000m,
                Currency = "ZAR",
                IsPosted = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.False(result.IsAnomaly);
            Assert.DoesNotContain(result.MatchedConditions, c => c.ConditionId == "SILENT_CREDIT_REJECT_C2");
        }

        [Fact]
        public async Task DetectAsync_WithRejectionBeforeCredit_ShouldNotDetectAnomaly()
        {
            var account = new MLGAccountEntity
            {
                AccountId = "ACC-SCR-006",
                BankCode = "FNB",
                BankName = "First National Bank",
                AccountToken = "****7777",
                IsIOLTA = false,
                AccountType = "CHECKING",
                Currency = "ZAR",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Accounts.Add(account);
            await _dbContext.SaveChangesAsync();

            var transaction = new MLGTransactionEntity
            {
                TransactionId = "TXN-SCR-006",
                BankCode = "FNB",
                AccountId = account.Id,
                Direction = "CREDIT",
                Amount = 30000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-3),
                Narrative = "Transfer",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Transactions.Add(transaction);
            await _dbContext.SaveChangesAsync();

            var rejection = new MLGRejectionEntity
            {
                RejectionId = "REJ-SCR-006",
                TransactionId = transaction.Id,
                RejectTimeUtc = DateTime.UtcNow.AddDays(-4),
                RejectCode = "AC01",
                RejectReason = "Incorrect account number",
                Source = "BANK",
                RejectionType = "REJECT",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Rejections.Add(rejection);

            var credit = new MLGCreditEntity
            {
                CreditId = "CRD-SCR-006",
                TransactionId = transaction.Id,
                CreditTimeUtc = DateTime.UtcNow.AddDays(-3),
                CreditType = "POSTED",
                Source = "STATEMENT",
                CreditAmount = 30000m,
                Currency = "ZAR",
                IsPosted = true,
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.Credits.Add(credit);

            await _dbContext.SaveChangesAsync();

            var result = await _detector.AnalyzeTransactionAsync(transaction);

            Assert.DoesNotContain(result.MatchedConditions, c => c.ConditionId == "SILENT_CREDIT_REJECT_C2");
        }

        public void Dispose()
        {
            _dbContext.Database.EnsureDeleted();
            _dbContext.Dispose();
        }
    }
}
