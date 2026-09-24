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
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;
using MLG.AnomalyHunt.Module.Services;

namespace MLG.AnomalyHunt.Module.Tests
{
    /// <summary>
    /// Unit tests for Correlation Engine
    /// Tests correlation by UETR, IMAD/OMAD, ACH trace, and fuzzy matching
    /// </summary>
    public class CorrelationEngineTests : IDisposable
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly CorrelationEngine _correlationEngine;
        private readonly MLGAnomalyHuntConfig _config;

        public CorrelationEngineTests()
        {
            var options = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>()
                .UseInMemoryDatabase(databaseName: $"CorrelationTests_{Guid.NewGuid()}")
                .Options;

            _dbContext = new MLGAnomalyHuntDbContext(options);
            _config = CreateTestConfig();

            var logger = new Mock<ILogger<CorrelationEngine>>();
            _correlationEngine = new CorrelationEngine(_dbContext, logger.Object, _config);
        }

        private MLGAnomalyHuntConfig CreateTestConfig()
        {
            return new MLGAnomalyHuntConfig
            {
                IdentifierCorrelation = new IdentifierCorrelationConfig
                {
                    EnableUETR = true,
                    EnableIMAD_OMAD = true,
                    EnableACHTrace = true,
                    EnableSEPAEndToEnd = true,
                    EnableInternalTxnId = true,
                    EnableFuzzyMatching = true,
                    AmountTolerancePercent = 1.0,
                    DateToleranceDays = 3,
                    FuzzyMatchConfidenceThreshold = 0.7
                }
            };
        }

        [Fact]
        public async Task CorrelateByUETR_WithMatchingUETR_ShouldCorrelateWithHighConfidence()
        {
            var uetr = "550e8400-e29b-41d4-a716-446655440000";

            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-001",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                UETR = uetr,
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-002",
                BankCode = "FNB",
                Direction = "DEBIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                UETR = uetr,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Single(results);
            Assert.Equal(CorrelationType.UETR_EXACT, results[0].CorrelationType);
            Assert.Equal(1.0m, results[0].ConfidenceScore);
        }

        [Fact]
        public async Task CorrelateByIMAD_WithMatchingIMAD_ShouldCorrelate()
        {
            var imad = "20260109ABSA1234567890";

            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-003",
                BankCode = "BOA",
                Direction = "CREDIT",
                Amount = 500000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                IMAD = imad,
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-004",
                BankCode = "CIRCLE_ONE",
                Direction = "DEBIT",
                Amount = 500000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                IMAD = imad,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Single(results);
            Assert.Equal(CorrelationType.IMAD_OMAD_EXACT, results[0].CorrelationType);
            Assert.True(results[0].ConfidenceScore >= 0.98m);
        }

        [Fact]
        public async Task CorrelateByACHTrace_WithMatchingTrace_ShouldCorrelate()
        {
            var achTrace = "123456789012345";

            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-005",
                BankCode = "BOA",
                Direction = "CREDIT",
                Amount = 25000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                ACHTraceNumber = achTrace,
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-006",
                BankCode = "CIRCLE_ONE",
                Direction = "DEBIT",
                Amount = 25000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                ACHTraceNumber = achTrace,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Single(results);
            Assert.Equal(CorrelationType.ACH_TRACE_EXACT, results[0].CorrelationType);
            Assert.True(results[0].ConfidenceScore >= 0.97m);
        }

        [Fact]
        public async Task CorrelateByFuzzy_WithSimilarAmountAndDate_ShouldCorrelateWithLowerConfidence()
        {
            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-007",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                CounterpartyName = "MEDIA LAW GROUP",
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-008",
                BankCode = "FNB",
                Direction = "DEBIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-2),
                CounterpartyName = "MEDIA LAW GROUP PTY LTD",
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Single(results);
            Assert.Equal(CorrelationType.FUZZY_AMOUNT_DATE_COUNTERPARTY, results[0].CorrelationType);
            Assert.True(results[0].ConfidenceScore < 0.9m);
            Assert.True(results[0].ConfidenceScore >= 0.5m);
        }

        [Fact]
        public async Task CorrelateByFuzzy_WithDifferentCurrency_ShouldNotCorrelate()
        {
            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-009",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-010",
                BankCode = "BOA",
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "USD",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Empty(results);
        }

        [Fact]
        public async Task CorrelateByFuzzy_WithLargeAmountDifference_ShouldNotCorrelate()
        {
            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-011",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 100000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-012",
                BankCode = "FNB",
                Direction = "CREDIT",
                Amount = 150000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Empty(results);
        }

        [Fact]
        public async Task CorrelateByMT103Ref_WithMatchingRef_ShouldCorrelate()
        {
            var mt103Ref = "REF123456789";

            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-013",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 75000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                MT103Reference = mt103Ref,
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-014",
                BankCode = "FNB",
                Direction = "DEBIT",
                Amount = 75000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                MT103Reference = mt103Ref,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            var results = await _correlationEngine.CorrelateTransactionsAsync();

            Assert.Single(results);
            Assert.Equal(CorrelationType.MT103_REF_EXACT, results[0].CorrelationType);
        }

        [Fact]
        public async Task GetCorrelatedTransactions_WithExistingCorrelation_ShouldReturnCorrelatedTransactions()
        {
            var uetr = "550e8400-e29b-41d4-a716-446655440099";

            var txn1 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-015",
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 200000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                UETR = uetr,
                CreatedAt = DateTime.UtcNow
            };

            var txn2 = new MLGTransactionEntity
            {
                TransactionId = "TXN-CORR-016",
                BankCode = "FNB",
                Direction = "DEBIT",
                Amount = 200000m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.AddDays(-1),
                UETR = uetr,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Transactions.AddRange(txn1, txn2);
            await _dbContext.SaveChangesAsync();

            await _correlationEngine.CorrelateTransactionsAsync();

            var correlatedTxns = await _correlationEngine.GetCorrelatedTransactionsAsync(txn1.Id);

            Assert.Single(correlatedTxns);
            Assert.Equal(txn2.Id, correlatedTxns[0].Id);
        }

        public void Dispose()
        {
            _dbContext.Database.EnsureDeleted();
            _dbContext.Dispose();
        }
    }
}
