using Xunit;
using KoreNet.Common.Models;
using KoreNet.Common.Enums;

namespace KoreNet.Tests.Execution
{
    public class ExecutionGateTests
    {
        [Fact]
        public void ExecutionGate_ApprovedTransaction_ReturnsTrue()
        {
            var transaction = new TransactionRecord
            {
                Amount = 50000,
                Currency = "USD",
                ComplianceStatus = ComplianceStatus.Approved,
                Rail = RailType.Internal,
                Jurisdiction = JurisdictionType.Domestic
            };

            var result = ExecutionGate.CanExecute(transaction);
            Assert.True(result);
        }

        [Fact]
        public void ExecutionGate_RejectedTransaction_ReturnsFalse()
        {
            var transaction = new TransactionRecord
            {
                Amount = 50000,
                Currency = "USD",
                ComplianceStatus = ComplianceStatus.Rejected,
                Rail = RailType.External,
                Jurisdiction = JurisdictionType.International
            };

            var result = ExecutionGate.CanExecute(transaction);
            Assert.False(result);
        }
    }

    public static class ExecutionGate
    {
        public static bool CanExecute(TransactionRecord transaction)
        {
            return transaction.ComplianceStatus == ComplianceStatus.Approved && transaction.Rail == RailType.Internal;
        }
    }
}
