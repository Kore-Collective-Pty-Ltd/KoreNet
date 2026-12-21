using Xunit;
using KoreNet.Common.Models;
using KoreNet.Common.Enums;

namespace KoreNet.Tests.Scoring
{
    public class TransactionScoringGateTests
    {
        [Fact]
        public void ScoreTransaction_CompliantTransaction_ReturnsHighScore()
        {
            var transaction = new TransactionRecord
            {
                Amount = 100000,
                Currency = "USD",
                ComplianceStatus = ComplianceStatus.Approved,
                Rail = RailType.Internal,
                Jurisdiction = JurisdictionType.Domestic
            };

            var score = TransactionScoringGate.ScoreTransaction(transaction);
            Assert.True(score >= 90);
        }

        [Fact]
        public void ScoreTransaction_NonCompliantTransaction_ReturnsLowScore()
        {
            var transaction = new TransactionRecord
            {
                Amount = 100000,
                Currency = "USD",
                ComplianceStatus = ComplianceStatus.Rejected,
                Rail = RailType.External,
                Jurisdiction = JurisdictionType.International
            };

            var score = TransactionScoringGate.ScoreTransaction(transaction);
            Assert.True(score <= 50);
        }
    }

    public static class TransactionScoringGate
    {
        public static int ScoreTransaction(TransactionRecord transaction)
        {
            int score = 100;
            if (transaction.ComplianceStatus != ComplianceStatus.Approved)
                score -= 50;
            if (transaction.Rail == RailType.External)
                score -= 20;
            if (transaction.Jurisdiction == JurisdictionType.International)
                score -= 10;
            return score;
        }
    }
}
