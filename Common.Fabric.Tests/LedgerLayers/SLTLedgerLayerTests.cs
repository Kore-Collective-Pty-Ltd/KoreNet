using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.LedgerLayers.SLT;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.LedgerLayers
{
    public class SLTLedgerLayerTests
    {
        private readonly Mock<ILogger<SLTLedgerLayer>> _loggerMock = new();
        private readonly Mock<IAuditTrail> _auditTrailMock = new();
        private readonly Mock<IKoreIdService> _koreIdServiceMock = new();
        private readonly SLTLedgerLayer _sltLayer;

        public SLTLedgerLayerTests()
        {
            _koreIdServiceMock
                .Setup(x => x.GenerateKoreId(It.IsAny<KoreIdType>()))
                .Returns("KORE-TEST-001");
            _auditTrailMock
                .Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            _sltLayer = new SLTLedgerLayer(_loggerMock.Object, _auditTrailMock.Object, _koreIdServiceMock.Object);
        }

        [Fact]
        public void LayerType_ReturnsSLT()
        {
            Assert.Equal(LedgerLayerType.SLT, _sltLayer.LayerType);
        }

        [Fact]
        public async Task PostEntryAsync_ValidRequest_ReturnsSuccess()
        {
            var request = CreateTestRequest();

            var result = await _sltLayer.PostEntryAsync(request);

            Assert.True(result.Success);
            Assert.Equal(LedgerLayerType.SLT, result.Layer);
            Assert.Equal(request.TransactionId, result.TransactionId);
            Assert.NotEmpty(result.PostingId);
            Assert.NotEmpty(result.LickSignature);
        }

        [Fact]
        public async Task PostDoubleEntryAsync_CreatesDebitAndCreditEntries()
        {
            var request = CreateTestRequest();

            var result = await _sltLayer.PostDoubleEntryAsync(request);

            Assert.True(result.Success);
            Assert.NotNull(result.DebitEntry);
            Assert.NotNull(result.CreditEntry);
            Assert.Equal(LedgerEntryType.Debit, result.DebitEntry.EntryType);
            Assert.Equal(LedgerEntryType.Credit, result.CreditEntry.EntryType);
            Assert.Equal(request.Amount, result.DebitEntry.Amount);
            Assert.Equal(request.Amount, result.CreditEntry.Amount);
        }

        [Fact]
        public async Task PostDoubleEntryAsync_UpdatesAccountBalances()
        {
            var request = CreateTestRequest();

            await _sltLayer.PostDoubleEntryAsync(request);

            var debitBalance = await _sltLayer.GetAccountBalanceAsync("DEBIT-ACC-001", "USD");
            var creditBalance = await _sltLayer.GetAccountBalanceAsync("CREDIT-ACC-001", "USD");

            Assert.Equal(-1000m, debitBalance);
            Assert.Equal(1000m, creditBalance);
        }

        [Fact]
        public async Task ValidateDoubleEntryIntegrityAsync_BalancedEntries_ReturnsTrue()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostDoubleEntryAsync(request);

            var isValid = await _sltLayer.ValidateDoubleEntryIntegrityAsync(request.TransactionId);

            Assert.True(isValid);
        }

        [Fact]
        public async Task ValidateDoubleEntryIntegrityAsync_NoEntries_ReturnsFalse()
        {
            var isValid = await _sltLayer.ValidateDoubleEntryIntegrityAsync("NON-EXISTENT-TX");

            Assert.False(isValid);
        }

        [Fact]
        public async Task VerifyEntryAsync_PostedTransaction_ReturnsVerified()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostEntryAsync(request);

            var verification = await _sltLayer.VerifyEntryAsync(request.TransactionId);

            Assert.True(verification.IsVerified);
            Assert.Equal(LedgerLayerType.SLT, verification.Layer);
            Assert.NotEmpty(verification.CryptographicProof);
            Assert.Equal(1, verification.ConfirmationCount);
        }

        [Fact]
        public async Task ReconcileAsync_PostedEntries_ReturnsReconciled()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostDoubleEntryAsync(request);

            var reconResult = await _sltLayer.ReconcileAsync(
                "DEBIT-ACC-001",
                DateTime.UtcNow.AddMinutes(-5),
                DateTime.UtcNow.AddMinutes(5));

            Assert.True(reconResult.IsReconciled);
            Assert.True(reconResult.TotalEntries > 0);
            Assert.Contains(LedgerLayerType.SLT, reconResult.LayersReconciled);
        }

        [Fact]
        public async Task AdvanceStateAsync_UpdatesEntryState()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostEntryAsync(request);

            var newState = await _sltLayer.AdvanceStateAsync(request.TransactionId, LedgerLayerState.SPENDABLE);

            Assert.Equal(LedgerLayerState.SPENDABLE, newState);
        }

        [Fact]
        public async Task GetHealthStatusAsync_ReturnsOperational()
        {
            var health = await _sltLayer.GetHealthStatusAsync();

            Assert.Equal(LedgerLayerType.SLT, health.Layer);
            Assert.True(health.IsOperational);
            Assert.Equal("OPERATIONAL", health.Status);
            Assert.Equal(1, health.ActiveNodes);
        }

        [Fact]
        public async Task QueryEntriesAsync_ByTransactionId_ReturnsMatchingEntries()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostDoubleEntryAsync(request);

            var query = new LedgerQueryRequest { TransactionId = request.TransactionId };
            var result = await _sltLayer.QueryEntriesAsync(query);

            Assert.True(result.Success);
            Assert.Equal(2, result.TotalCount);
        }

        [Fact]
        public async Task GetAccountStatementAsync_ReturnsEntriesInOrder()
        {
            var request = CreateTestRequest();
            await _sltLayer.PostDoubleEntryAsync(request);

            var statement = await _sltLayer.GetAccountStatementAsync(
                "DEBIT-ACC-001",
                DateTime.UtcNow.AddMinutes(-5),
                DateTime.UtcNow.AddMinutes(5));

            Assert.NotEmpty(statement);
            Assert.All(statement, e => Assert.Equal("DEBIT-ACC-001", e.AccountId));
        }

        [Fact]
        public async Task PostDoubleEntryAsync_SetsLickSignatures()
        {
            var request = CreateTestRequest();

            var result = await _sltLayer.PostDoubleEntryAsync(request);

            Assert.NotEmpty(result.DebitEntry.LickSignature);
            Assert.NotEmpty(result.CreditEntry.LickSignature);
            Assert.NotEmpty(result.LickSignature);
        }

        [Fact]
        public async Task PostDoubleEntryAsync_AssignsSequentialSequenceNumbers()
        {
            var request1 = CreateTestRequest("TX-001");
            var request2 = CreateTestRequest("TX-002");

            var result1 = await _sltLayer.PostDoubleEntryAsync(request1);
            var result2 = await _sltLayer.PostDoubleEntryAsync(request2);

            Assert.True(result1.Success);
            Assert.True(result2.Success);
            Assert.NotEqual(result1.PostingId, result2.PostingId);
        }

        [Fact]
        public async Task PostDoubleEntryAsync_LogsAuditTrail()
        {
            var request = CreateTestRequest();

            await _sltLayer.PostDoubleEntryAsync(request);

            _auditTrailMock.Verify(
                x => x.LogAsync("SLTDoubleEntryPosted", It.IsAny<object>()),
                Times.Once);
        }

        private static LedgerPostingRequest CreateTestRequest(string? txId = null)
        {
            return new LedgerPostingRequest
            {
                TransactionId = txId ?? "TX-TEST-001",
                DebitAccountId = "DEBIT-ACC-001",
                CreditAccountId = "CREDIT-ACC-001",
                VaultId = "VAULT-001",
                Amount = 1000m,
                Currency = "USD",
                Description = "Test transaction",
                RequestedBy = "unit-test"
            };
        }
    }
}
