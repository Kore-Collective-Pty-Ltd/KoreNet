using System;
using System.Collections.Generic;
using Common.Fabric.RetroOps.Hashing;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.RetroOps
{
    public class HashingTests
    {
        private readonly DeterministicReceiptHasher _hasher = new(new Mock<ILogger<DeterministicReceiptHasher>>().Object);

        [Fact]
        public void ComputeReceiptHash_SameReceipt_ProducesSameHash()
        {
            var receipt = CreateTestReceipt();
            
            var hash1 = _hasher.ComputeReceiptHash(receipt);
            var hash2 = _hasher.ComputeReceiptHash(receipt);

            Assert.Equal(hash1, hash2);
        }

        [Fact]
        public void ComputeReceiptHash_DifferentReceipt_ProducesDifferentHash()
        {
            var receipt1 = CreateTestReceipt();
            var receipt2 = CreateTestReceipt();
            receipt2.TxId = "TX002";

            var hash1 = _hasher.ComputeReceiptHash(receipt1);
            var hash2 = _hasher.ComputeReceiptHash(receipt2);

            Assert.NotEqual(hash1, hash2);
        }

        [Fact]
        public void ComputeReceiptHash_ReturnsValidSha256Hash()
        {
            var receipt = CreateTestReceipt();
            
            var hash = _hasher.ComputeReceiptHash(receipt);

            Assert.Equal(64, hash.Length);
            Assert.Matches("^[a-f0-9]+$", hash);
        }

        [Fact]
        public void ComputeMasterHash_SameInputs_ProducesSameHash()
        {
            var perTxHashes = new List<string> { "hash1", "hash2", "hash3" };
            var summary = CreateTestSummary();

            var masterHash1 = _hasher.ComputeMasterHash(perTxHashes, summary);
            var masterHash2 = _hasher.ComputeMasterHash(perTxHashes, summary);

            Assert.Equal(masterHash1, masterHash2);
        }

        [Fact]
        public void ComputeMasterHash_DifferentOrder_ProducesSameHash()
        {
            var perTxHashes1 = new List<string> { "hash1", "hash2", "hash3" };
            var perTxHashes2 = new List<string> { "hash3", "hash1", "hash2" };
            var summary = CreateTestSummary();

            var masterHash1 = _hasher.ComputeMasterHash(perTxHashes1, summary);
            var masterHash2 = _hasher.ComputeMasterHash(perTxHashes2, summary);

            Assert.Equal(masterHash1, masterHash2);
        }

        [Fact]
        public void ComputeMasterHash_DifferentHashes_ProducesDifferentMasterHash()
        {
            var perTxHashes1 = new List<string> { "hash1", "hash2", "hash3" };
            var perTxHashes2 = new List<string> { "hash1", "hash2", "hash4" };
            var summary = CreateTestSummary();

            var masterHash1 = _hasher.ComputeMasterHash(perTxHashes1, summary);
            var masterHash2 = _hasher.ComputeMasterHash(perTxHashes2, summary);

            Assert.NotEqual(masterHash1, masterHash2);
        }

        [Fact]
        public void ComputeMasterHash_DifferentSummary_ProducesDifferentMasterHash()
        {
            var perTxHashes = new List<string> { "hash1", "hash2", "hash3" };
            var summary1 = CreateTestSummary();
            var summary2 = CreateTestSummary();
            summary2.ReconciledCount = 100;

            var masterHash1 = _hasher.ComputeMasterHash(perTxHashes, summary1);
            var masterHash2 = _hasher.ComputeMasterHash(perTxHashes, summary2);

            Assert.NotEqual(masterHash1, masterHash2);
        }

        [Fact]
        public void ComputeReceiptHash_ExcludesSignatureFields()
        {
            var receipt1 = CreateTestReceipt();
            receipt1.ReceiptHash = "should_be_excluded";
            
            var receipt2 = CreateTestReceipt();
            receipt2.ReceiptHash = "different_value";

            var hash1 = _hasher.ComputeReceiptHash(receipt1);
            var hash2 = _hasher.ComputeReceiptHash(receipt2);

            Assert.Equal(hash1, hash2);
        }

        [Fact]
        public void ComputeReceiptHash_StableDateFormat()
        {
            var receipt1 = CreateTestReceipt();
            receipt1.ProcessedAt = DateTime.Parse("2025-01-01T12:00:00.0000000Z").ToUniversalTime();
            
            var receipt2 = CreateTestReceipt();
            receipt2.ProcessedAt = DateTime.Parse("2025-01-01T12:00:00Z").ToUniversalTime();

            var hash1 = _hasher.ComputeReceiptHash(receipt1);
            var hash2 = _hasher.ComputeReceiptHash(receipt2);

            Assert.Equal(hash1, hash2);
        }

        [Fact]
        public void ComputeReceiptHash_StableNumericFormat()
        {
            var receipt1 = CreateTestReceipt();
            receipt1.Amount = 1000.00m;
            
            var receipt2 = CreateTestReceipt();
            receipt2.Amount = 1000.000000m;

            var hash1 = _hasher.ComputeReceiptHash(receipt1);
            var hash2 = _hasher.ComputeReceiptHash(receipt2);

            Assert.Equal(hash1, hash2);
        }

        private static RetroOpsReceipt CreateTestReceipt()
        {
            return new RetroOpsReceipt
            {
                ReceiptId = "RCP001",
                RunId = "RUN001",
                TxId = "TX001",
                Uetr = "UETR001",
                OriginalReleaseTs = DateTime.Parse("2025-01-01T10:00:00Z"),
                Amount = 1000.00m,
                Currency = "USD",
                Status = "reconciled",
                Stage = "complete",
                ProcessedAt = DateTime.Parse("2025-01-01T12:00:00Z")
            };
        }

        private static RetroOpsRunSummary CreateTestSummary()
        {
            return new RetroOpsRunSummary
            {
                RunId = "RUN001",
                ScannedCount = 100,
                QualifiedCount = 80,
                ReconciledCount = 75,
                SkippedSettledCount = 3,
                SkippedAlreadyExecutedCount = 2,
                ExceptionCount = 0,
                TotalAmountProcessed = 1000000.00m,
                StartedAt = DateTime.Parse("2025-01-01T10:00:00Z"),
                CompletedAt = DateTime.Parse("2025-01-01T12:00:00Z")
            };
        }
    }
}
