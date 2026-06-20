using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.DLT;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.LedgerLayers
{
    public class DLTLedgerLayerTests
    {
        private readonly Mock<ILogger<DLTLedgerLayer>> _loggerMock = new();
        private readonly Mock<IAuditTrail> _auditTrailMock = new();
        private readonly Mock<IKoreIdService> _koreIdServiceMock = new();
        private readonly DLTLedgerLayer _dltLayer;

        public DLTLedgerLayerTests()
        {
            _koreIdServiceMock
                .Setup(x => x.GenerateKoreId(It.IsAny<KoreIdType>()))
                .Returns("KORE-DLT-TEST-001");
            _auditTrailMock
                .Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            _dltLayer = new DLTLedgerLayer(_loggerMock.Object, _auditTrailMock.Object, _koreIdServiceMock.Object);
        }

        [Fact]
        public void LayerType_ReturnsDLT()
        {
            Assert.Equal(LedgerLayerType.DLT, _dltLayer.LayerType);
        }

        [Fact]
        public async Task PostEntryAsync_ValidRequest_ReturnsSuccessWithConsensus()
        {
            var request = CreateTestRequest();

            var result = await _dltLayer.PostEntryAsync(request);

            Assert.True(result.Success);
            Assert.Equal(LedgerLayerType.DLT, result.Layer);
            Assert.NotEmpty(result.BlockHash);
            Assert.NotEmpty(result.LickSignature);
            Assert.True(result.Metadata.ContainsKey("blockNumber"));
            Assert.True(result.Metadata.ContainsKey("consensusState"));
        }

        [Fact]
        public async Task PostEntryAsync_CreatesBlockWithEntries()
        {
            var request = CreateTestRequest();

            var result = await _dltLayer.PostEntryAsync(request);

            Assert.True(result.Success);
            Assert.NotNull(result.DebitEntry);
            Assert.NotNull(result.CreditEntry);
            Assert.Equal(LedgerEntryType.Debit, result.DebitEntry.EntryType);
            Assert.Equal(LedgerEntryType.Credit, result.CreditEntry.EntryType);
        }

        [Fact]
        public async Task GetConsensusStateAsync_AfterPosting_ReturnsConfirmed()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var consensusState = await _dltLayer.GetConsensusStateAsync(request.TransactionId);

            Assert.Equal(ConsensusState.CONFIRMED, consensusState);
        }

        [Fact]
        public async Task GetConsensusStateAsync_UnknownTransaction_ReturnsPending()
        {
            var consensusState = await _dltLayer.GetConsensusStateAsync("NON-EXISTENT");

            Assert.Equal(ConsensusState.PENDING, consensusState);
        }

        [Fact]
        public async Task ValidateConsensusAsync_ConfirmedTransaction_ReturnsTrue()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var isValid = await _dltLayer.ValidateConsensusAsync(request.TransactionId, 6);

            Assert.True(isValid);
        }

        [Fact]
        public async Task GetMerkleRootAsync_AfterPosting_ReturnsNonEmpty()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var merkleRoot = await _dltLayer.GetMerkleRootAsync();

            Assert.NotEmpty(merkleRoot);
        }

        [Fact]
        public async Task VerifyEntryAsync_PostedTransaction_ReturnsVerified()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var verification = await _dltLayer.VerifyEntryAsync(request.TransactionId);

            Assert.True(verification.IsVerified);
            Assert.Equal(LedgerLayerType.DLT, verification.Layer);
            Assert.NotEmpty(verification.MerkleRoot);
            Assert.True(verification.ConfirmationCount > 0);
        }

        [Fact]
        public async Task VerifyEntryAsync_UnknownTransaction_ReturnsNotVerified()
        {
            var verification = await _dltLayer.VerifyEntryAsync("NON-EXISTENT");

            Assert.False(verification.IsVerified);
        }

        [Fact]
        public async Task ReconcileAsync_PostedEntries_ReturnsReconciled()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var reconResult = await _dltLayer.ReconcileAsync(
                "DEBIT-ACC-001",
                DateTime.UtcNow.AddMinutes(-5),
                DateTime.UtcNow.AddMinutes(5));

            Assert.True(reconResult.IsReconciled);
            Assert.Contains(LedgerLayerType.DLT, reconResult.LayersReconciled);
        }

        [Fact]
        public async Task SyncWithLedgerAsync_ReturnsSuccessfulSync()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var syncResult = await _dltLayer.SyncWithLedgerAsync("ULL", request.TransactionId);

            Assert.True(syncResult.Success);
            Assert.Equal(LedgerLayerType.DLT, syncResult.SourceLayer);
            Assert.NotEmpty(syncResult.SyncHash);
        }

        [Fact]
        public async Task SyncCrossLayerAsync_ReturnsSuccessfulSync()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var syncResult = await _dltLayer.SyncCrossLayerAsync(LedgerLayerType.BEL, request.TransactionId);

            Assert.True(syncResult.Success);
            Assert.Equal(LedgerLayerType.DLT, syncResult.SourceLayer);
            Assert.Equal(LedgerLayerType.BEL, syncResult.TargetLayer);
        }

        [Fact]
        public async Task GetHealthStatusAsync_ReturnsOperationalWithNodes()
        {
            var health = await _dltLayer.GetHealthStatusAsync();

            Assert.Equal(LedgerLayerType.DLT, health.Layer);
            Assert.True(health.IsOperational);
            Assert.Equal("OPERATIONAL", health.Status);
            Assert.Equal(10, health.ActiveNodes);
        }

        [Fact]
        public async Task AdvanceStateAsync_UpdatesState()
        {
            var request = CreateTestRequest();
            await _dltLayer.PostEntryAsync(request);

            var newState = await _dltLayer.AdvanceStateAsync(request.TransactionId, LedgerLayerState.SETTLED);

            Assert.Equal(LedgerLayerState.SETTLED, newState);
        }

        [Fact]
        public async Task PostEntryAsync_LogsAuditTrail()
        {
            var request = CreateTestRequest();

            await _dltLayer.PostEntryAsync(request);

            _auditTrailMock.Verify(
                x => x.LogAsync("DLTEntryPosted", It.IsAny<object>()),
                Times.Once);
            _auditTrailMock.Verify(
                x => x.LogAsync("DLTConsensusCompleted", It.IsAny<object>()),
                Times.Once);
        }

        [Fact]
        public async Task PostEntryAsync_DistributedAcrossAllNodes()
        {
            var request = CreateTestRequest();

            var result = await _dltLayer.PostEntryAsync(request);

            Assert.True(result.Metadata.ContainsKey("nodesConfirmed"));
            Assert.Equal(10, (int)result.Metadata["nodesConfirmed"]);
        }

        private static LedgerPostingRequest CreateTestRequest(string? txId = null)
        {
            return new LedgerPostingRequest
            {
                TransactionId = txId ?? "DLT-TX-TEST-001",
                DebitAccountId = "DEBIT-ACC-001",
                CreditAccountId = "CREDIT-ACC-001",
                VaultId = "VAULT-001",
                Amount = 5000m,
                Currency = "USD",
                Description = "DLT test transaction",
                RequestedBy = "unit-test"
            };
        }
    }
}
