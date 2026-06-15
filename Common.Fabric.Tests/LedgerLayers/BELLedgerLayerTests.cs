using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.BEL;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.LedgerLayers
{
    public class BELLedgerLayerTests
    {
        private readonly Mock<ILogger<BELLedgerLayer>> _loggerMock = new();
        private readonly Mock<IAuditTrail> _auditTrailMock = new();
        private readonly Mock<IKoreIdService> _koreIdServiceMock = new();
        private readonly BELLedgerLayer _belLayer;

        public BELLedgerLayerTests()
        {
            _koreIdServiceMock
                .Setup(x => x.GenerateKoreId(It.IsAny<KoreIdType>()))
                .Returns("KORE-BEL-TEST-001");
            _auditTrailMock
                .Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            _belLayer = new BELLedgerLayer(_loggerMock.Object, _auditTrailMock.Object, _koreIdServiceMock.Object);
        }

        [Fact]
        public void LayerType_ReturnsBEL()
        {
            Assert.Equal(LedgerLayerType.BEL, _belLayer.LayerType);
        }

        [Fact]
        public async Task PostEntryAsync_ValidRequest_ReturnsSuccessWithBlockchainAnchor()
        {
            var request = CreateTestRequest();

            var result = await _belLayer.PostEntryAsync(request);

            Assert.True(result.Success);
            Assert.Equal(LedgerLayerType.BEL, result.Layer);
            Assert.NotEmpty(result.BlockHash);
            Assert.NotEmpty(result.LickSignature);
            Assert.True((bool)result.Metadata["immutable"]);
            Assert.True((bool)result.Metadata["blockchainAnchored"]);
        }

        [Fact]
        public async Task AnchorToBlockchainAsync_ReturnsValidAnchorHash()
        {
            var anchorHash = await _belLayer.AnchorToBlockchainAsync("TX-001", "data-hash-001");

            Assert.NotEmpty(anchorHash);
        }

        [Fact]
        public async Task VerifyOnChainAsync_AnchoredTransaction_ReturnsVerified()
        {
            var request = CreateTestRequest();
            await _belLayer.PostEntryAsync(request);

            var verification = await _belLayer.VerifyOnChainAsync(request.TransactionId, "korechain-mainnet");

            Assert.True(verification.IsVerified);
            Assert.Equal(LedgerLayerType.BEL, verification.Layer);
            Assert.NotEmpty(verification.CryptographicProof);
        }

        [Fact]
        public async Task VerifyOnChainAsync_UnknownTransaction_ReturnsNotVerified()
        {
            var verification = await _belLayer.VerifyOnChainAsync("NON-EXISTENT", "ethereum");

            Assert.False(verification.IsVerified);
        }

        [Fact]
        public async Task DeploySmartContractAsync_ReturnsContractAddress()
        {
            var parameters = new Dictionary<string, object>
            {
                ["escrowAmount"] = 1000000m,
                ["beneficiary"] = "ACC-001"
            };

            var contractAddress = await _belLayer.DeploySmartContractAsync("EscrowContract", parameters);

            Assert.NotEmpty(contractAddress);
            Assert.StartsWith("0x", contractAddress);
        }

        [Fact]
        public async Task ExecuteSmartContractAsync_DeployedContract_ReturnsExecutionHash()
        {
            var parameters = new Dictionary<string, object> { ["amount"] = 500m };
            var contractAddress = await _belLayer.DeploySmartContractAsync("EscrowContract", parameters);

            var executionHash = await _belLayer.ExecuteSmartContractAsync(
                contractAddress, "release", new Dictionary<string, object>());

            Assert.NotEmpty(executionHash);
        }

        [Fact]
        public async Task ExecuteSmartContractAsync_UnknownContract_ReturnsEmpty()
        {
            var executionHash = await _belLayer.ExecuteSmartContractAsync(
                "0xNONEXISTENT", "release", new Dictionary<string, object>());

            Assert.Empty(executionHash);
        }

        [Fact]
        public async Task GetSupportedChainsAsync_ReturnsMultipleChains()
        {
            var chains = await _belLayer.GetSupportedChainsAsync();

            Assert.NotEmpty(chains);
            Assert.Contains("ethereum", chains);
            Assert.Contains("bitcoin", chains);
            Assert.Contains("polygon", chains);
        }

        [Fact]
        public async Task VerifyEntryAsync_PostedTransaction_ReturnsVerified()
        {
            var request = CreateTestRequest();
            await _belLayer.PostEntryAsync(request);

            var verification = await _belLayer.VerifyEntryAsync(request.TransactionId);

            Assert.True(verification.IsVerified);
            Assert.Equal(LedgerLayerType.BEL, verification.Layer);
        }

        [Fact]
        public async Task ReconcileAsync_PostedEntries_ReturnsReconciled()
        {
            var request = CreateTestRequest();
            await _belLayer.PostEntryAsync(request);

            var reconResult = await _belLayer.ReconcileAsync(
                "DEBIT-ACC-001",
                DateTime.UtcNow.AddMinutes(-5),
                DateTime.UtcNow.AddMinutes(5));

            Assert.True(reconResult.IsReconciled);
            Assert.Contains(LedgerLayerType.BEL, reconResult.LayersReconciled);
        }

        [Fact]
        public async Task AdvanceStateAsync_AnchorsStateChangeOnChain()
        {
            var request = CreateTestRequest();
            await _belLayer.PostEntryAsync(request);

            var newState = await _belLayer.AdvanceStateAsync(request.TransactionId, LedgerLayerState.FINAL);

            Assert.Equal(LedgerLayerState.FINAL, newState);
        }

        [Fact]
        public async Task GetHealthStatusAsync_ReturnsOperationalWithChains()
        {
            var health = await _belLayer.GetHealthStatusAsync();

            Assert.Equal(LedgerLayerType.BEL, health.Layer);
            Assert.True(health.IsOperational);
            Assert.Equal("OPERATIONAL", health.Status);
            Assert.Equal(10, health.ActiveNodes);
            Assert.True((bool)health.Metrics["immutabilityGuaranteed"]);
            Assert.True((bool)health.Metrics["smartContractsEnabled"]);
        }

        [Fact]
        public async Task PostEntryAsync_LogsAuditTrail()
        {
            var request = CreateTestRequest();

            await _belLayer.PostEntryAsync(request);

            _auditTrailMock.Verify(
                x => x.LogAsync("BELEntryPosted", It.IsAny<object>()),
                Times.Once);
            _auditTrailMock.Verify(
                x => x.LogAsync("BELBlockchainAnchored", It.IsAny<object>()),
                Times.AtLeastOnce);
        }

        [Fact]
        public async Task PostEntryAsync_SetsImmutabilityMetadata()
        {
            var request = CreateTestRequest();

            var result = await _belLayer.PostEntryAsync(request);

            Assert.True(result.DebitEntry.Metadata.ContainsKey("immutable"));
            Assert.True(result.DebitEntry.Metadata.ContainsKey("blockchainAnchored"));
        }

        private static LedgerPostingRequest CreateTestRequest(string? txId = null)
        {
            return new LedgerPostingRequest
            {
                TransactionId = txId ?? "BEL-TX-TEST-001",
                DebitAccountId = "DEBIT-ACC-001",
                CreditAccountId = "CREDIT-ACC-001",
                VaultId = "VAULT-001",
                Amount = 25000m,
                Currency = "USD",
                Description = "BEL test transaction",
                RequestedBy = "unit-test"
            };
        }
    }
}
