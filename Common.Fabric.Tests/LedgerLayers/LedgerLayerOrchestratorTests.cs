using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.LedgerLayers.Orchestrator;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.LedgerLayers
{
    public class LedgerLayerOrchestratorTests
    {
        private readonly Mock<ILogger<LedgerLayerOrchestrator>> _loggerMock = new();
        private readonly Mock<IAuditTrail> _auditTrailMock = new();
        private readonly Mock<IKoreIdService> _koreIdServiceMock = new();
        private readonly Mock<ISLTLedgerLayer> _sltLayerMock = new();
        private readonly Mock<IDLTLedgerLayer> _dltLayerMock = new();
        private readonly Mock<IBELLedgerLayer> _belLayerMock = new();
        private readonly LedgerLayerOrchestrator _orchestrator;

        public LedgerLayerOrchestratorTests()
        {
            _koreIdServiceMock
                .Setup(x => x.GenerateKoreId(It.IsAny<KoreIdType>()))
                .Returns("KORE-ORCH-TEST-001");
            _auditTrailMock
                .Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);

            SetupDefaultLayerMocks();

            _orchestrator = new LedgerLayerOrchestrator(
                _loggerMock.Object,
                _auditTrailMock.Object,
                _koreIdServiceMock.Object,
                _sltLayerMock.Object,
                _dltLayerMock.Object,
                _belLayerMock.Object);
        }

        [Fact]
        public async Task PostToAllLayersAsync_AllLayersSucceed_ReturnsSuccess()
        {
            var request = CreateTestRequest();

            var result = await _orchestrator.PostToAllLayersAsync(request);

            Assert.True(result.Success);
            Assert.NotEmpty(result.OrchestrationId);
            Assert.NotEmpty(result.ConsolidatedHash);
            Assert.NotEmpty(result.LickSignature);
            Assert.Equal(3, result.LayerResults.Count);
            Assert.True(result.LayerResults.ContainsKey(LedgerLayerType.SLT));
            Assert.True(result.LayerResults.ContainsKey(LedgerLayerType.DLT));
            Assert.True(result.LayerResults.ContainsKey(LedgerLayerType.BEL));
        }

        [Fact]
        public async Task PostToAllLayersAsync_OneLayerFails_ReturnsFailure()
        {
            _dltLayerMock.Setup(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LayerPostingResult
                {
                    Success = false,
                    Layer = LedgerLayerType.DLT,
                    Errors = new List<string> { "Consensus failed" }
                });

            var request = CreateTestRequest();

            var result = await _orchestrator.PostToAllLayersAsync(request);

            Assert.False(result.Success);
            Assert.NotEmpty(result.Errors);
        }

        [Fact]
        public async Task PostToAllLayersAsync_PostsToAllThreeLayersInParallel()
        {
            var request = CreateTestRequest();

            await _orchestrator.PostToAllLayersAsync(request);

            _sltLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Once);
            _dltLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Once);
            _belLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Once);
        }

        [Fact]
        public async Task PostToLayerAsync_SLT_PostsOnlyToSLT()
        {
            var request = CreateTestRequest();

            var result = await _orchestrator.PostToLayerAsync(request, LedgerLayerType.SLT);

            Assert.True(result.Success);
            Assert.Single(result.LayerResults);
            Assert.True(result.LayerResults.ContainsKey(LedgerLayerType.SLT));
            _sltLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Once);
            _dltLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Never);
            _belLayerMock.Verify(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>()), Times.Never);
        }

        [Fact]
        public async Task ReconcileAcrossLayersAsync_AllLayersMatch_ReturnsReconciled()
        {
            var result = await _orchestrator.ReconcileAcrossLayersAsync(
                "ACC-001", DateTime.UtcNow.AddHours(-1), DateTime.UtcNow);

            Assert.True(result.IsReconciled);
            Assert.Equal(0, result.MismatchedEntries);
            Assert.Equal(3, result.LayersReconciled.Count);
        }

        [Fact]
        public async Task ReconcileAcrossLayersAsync_LayersMismatch_ReturnsBreaks()
        {
            _dltLayerMock.Setup(x => x.ReconcileAsync(It.IsAny<string>(), It.IsAny<DateTime>(), It.IsAny<DateTime>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LayerReconciliationResult
                {
                    IsReconciled = true,
                    BalanceDifference = 100m,
                    LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.DLT }
                });

            var result = await _orchestrator.ReconcileAcrossLayersAsync(
                "ACC-001", DateTime.UtcNow.AddHours(-1), DateTime.UtcNow);

            Assert.False(result.IsReconciled);
            Assert.True(result.Breaks.Count > 0);
        }

        [Fact]
        public async Task GetAllLayerHealthAsync_ReturnsAllThreeLayerStatuses()
        {
            var health = await _orchestrator.GetAllLayerHealthAsync();

            Assert.Equal(3, health.Count);
            Assert.True(health.ContainsKey(LedgerLayerType.SLT));
            Assert.True(health.ContainsKey(LedgerLayerType.DLT));
            Assert.True(health.ContainsKey(LedgerLayerType.BEL));
            Assert.True(health[LedgerLayerType.SLT].IsOperational);
            Assert.True(health[LedgerLayerType.DLT].IsOperational);
            Assert.True(health[LedgerLayerType.BEL].IsOperational);
        }

        [Fact]
        public async Task VerifyAcrossLayersAsync_AllLayersVerified_ReturnsVerified()
        {
            var result = await _orchestrator.VerifyAcrossLayersAsync("TX-001");

            Assert.True(result.IsVerified);
            Assert.NotEmpty(result.CryptographicProof);
            Assert.True(result.ConfirmationCount > 0);
            Assert.Empty(result.ValidationErrors);
        }

        [Fact]
        public async Task VerifyAcrossLayersAsync_OneLayerFails_ReturnsNotVerified()
        {
            _belLayerMock.Setup(x => x.VerifyEntryAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LedgerVerificationResult
                {
                    IsVerified = false,
                    Layer = LedgerLayerType.BEL,
                    ValidationErrors = new List<string> { "Anchor not found" }
                });

            var result = await _orchestrator.VerifyAcrossLayersAsync("TX-001");

            Assert.False(result.IsVerified);
            Assert.NotEmpty(result.ValidationErrors);
        }

        [Fact]
        public async Task SyncLayersAsync_ValidSourceAndTarget_ReturnsSuccess()
        {
            var result = await _orchestrator.SyncLayersAsync(LedgerLayerType.SLT, LedgerLayerType.DLT, "TX-001");

            Assert.True(result.Success);
            Assert.Equal(LedgerLayerType.SLT, result.SourceLayer);
            Assert.Equal(LedgerLayerType.DLT, result.TargetLayer);
            Assert.NotEmpty(result.SyncHash);
        }

        [Fact]
        public async Task SyncLayersAsync_NoSourceEntries_ReturnsFailure()
        {
            _sltLayerMock.Setup(x => x.QueryEntriesAsync(It.IsAny<LedgerQueryRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LedgerQueryResult { Success = true, Entries = new List<LedgerEntry>() });

            var result = await _orchestrator.SyncLayersAsync(LedgerLayerType.SLT, LedgerLayerType.DLT, "TX-NONE");

            Assert.False(result.Success);
            Assert.NotEmpty(result.Errors);
        }

        [Fact]
        public async Task PostToAllLayersAsync_ReconciliationRunsAfterPosting()
        {
            var request = CreateTestRequest();

            var result = await _orchestrator.PostToAllLayersAsync(request);

            Assert.True(result.IsFullyReconciled);
            _sltLayerMock.Verify(x => x.ReconcileAsync(
                It.IsAny<string>(), It.IsAny<DateTime>(), It.IsAny<DateTime>(), It.IsAny<CancellationToken>()), Times.Once);
        }

        [Fact]
        public async Task PostToAllLayersAsync_LogsAuditTrail()
        {
            var request = CreateTestRequest();

            await _orchestrator.PostToAllLayersAsync(request);

            _auditTrailMock.Verify(
                x => x.LogAsync("OrchestratedPostingCompleted", It.IsAny<object>()),
                Times.Once);
        }

        [Fact]
        public async Task PostToAllLayersAsync_SetsProcessingTime()
        {
            var request = CreateTestRequest();

            var result = await _orchestrator.PostToAllLayersAsync(request);

            Assert.True(result.TotalProcessingTime.TotalMilliseconds >= 0);
            Assert.True(result.CompletedAt > DateTime.MinValue);
        }

        [Fact]
        public async Task PostToAllLayersAsync_SetsBroadcastTargets()
        {
            var request = CreateTestRequest();

            var result = await _orchestrator.PostToAllLayersAsync(request);

            Assert.NotEmpty(result.BroadcastTargets);
            Assert.Contains("KoreNetwork", result.BroadcastTargets);
            Assert.Contains("ULL-GLOBAL-NETWORK", result.BroadcastTargets);
        }

        private void SetupDefaultLayerMocks()
        {
            var sltResult = new LayerPostingResult
            {
                Success = true,
                Layer = LedgerLayerType.SLT,
                PostingId = "SLT-POST-001",
                LickSignature = "slt-sig-test",
                CurrentState = LedgerLayerState.VISIBLE
            };
            var dltResult = new LayerPostingResult
            {
                Success = true,
                Layer = LedgerLayerType.DLT,
                PostingId = "DLT-POST-001",
                LickSignature = "dlt-sig-test",
                BlockHash = "dlt-block-hash",
                CurrentState = LedgerLayerState.VISIBLE
            };
            var belResult = new LayerPostingResult
            {
                Success = true,
                Layer = LedgerLayerType.BEL,
                PostingId = "BEL-POST-001",
                LickSignature = "bel-sig-test",
                BlockHash = "bel-anchor-hash",
                CurrentState = LedgerLayerState.VISIBLE
            };

            _sltLayerMock.Setup(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(sltResult);
            _dltLayerMock.Setup(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(dltResult);
            _belLayerMock.Setup(x => x.PostEntryAsync(It.IsAny<LedgerPostingRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(belResult);

            _sltLayerMock.Setup(x => x.LayerType).Returns(LedgerLayerType.SLT);
            _dltLayerMock.Setup(x => x.LayerType).Returns(LedgerLayerType.DLT);
            _belLayerMock.Setup(x => x.LayerType).Returns(LedgerLayerType.BEL);

            var reconResult = new LayerReconciliationResult
            {
                IsReconciled = true,
                BalanceDifference = 0m,
                LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.SLT }
            };

            _sltLayerMock.Setup(x => x.ReconcileAsync(It.IsAny<string>(), It.IsAny<DateTime>(), It.IsAny<DateTime>(), It.IsAny<CancellationToken>())).ReturnsAsync(reconResult);
            _dltLayerMock.Setup(x => x.ReconcileAsync(It.IsAny<string>(), It.IsAny<DateTime>(), It.IsAny<DateTime>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LayerReconciliationResult { IsReconciled = true, BalanceDifference = 0m, LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.DLT } });
            _belLayerMock.Setup(x => x.ReconcileAsync(It.IsAny<string>(), It.IsAny<DateTime>(), It.IsAny<DateTime>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LayerReconciliationResult { IsReconciled = true, BalanceDifference = 0m, LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.BEL } });

            _sltLayerMock.Setup(x => x.GetHealthStatusAsync(It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerLayerHealthStatus { Layer = LedgerLayerType.SLT, IsOperational = true, Status = "OPERATIONAL" });
            _dltLayerMock.Setup(x => x.GetHealthStatusAsync(It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerLayerHealthStatus { Layer = LedgerLayerType.DLT, IsOperational = true, Status = "OPERATIONAL" });
            _belLayerMock.Setup(x => x.GetHealthStatusAsync(It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerLayerHealthStatus { Layer = LedgerLayerType.BEL, IsOperational = true, Status = "OPERATIONAL" });

            _sltLayerMock.Setup(x => x.VerifyEntryAsync(It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerVerificationResult { IsVerified = true, Layer = LedgerLayerType.SLT, CryptographicProof = "slt-proof", ConfirmationCount = 1 });
            _dltLayerMock.Setup(x => x.VerifyEntryAsync(It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerVerificationResult { IsVerified = true, Layer = LedgerLayerType.DLT, CryptographicProof = "dlt-proof", MerkleRoot = "dlt-merkle", ConfirmationCount = 10 });
            _belLayerMock.Setup(x => x.VerifyEntryAsync(It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerVerificationResult { IsVerified = true, Layer = LedgerLayerType.BEL, CryptographicProof = "bel-proof", ConfirmationCount = 10 });

            _sltLayerMock.Setup(x => x.QueryEntriesAsync(It.IsAny<LedgerQueryRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerQueryResult { Success = true, Entries = new List<LedgerEntry> { new LedgerEntry { EntryId = "E1" } }, TotalCount = 1 });
            _dltLayerMock.Setup(x => x.QueryEntriesAsync(It.IsAny<LedgerQueryRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerQueryResult { Success = true, Entries = new List<LedgerEntry> { new LedgerEntry { EntryId = "E2" } }, TotalCount = 1 });
            _belLayerMock.Setup(x => x.QueryEntriesAsync(It.IsAny<LedgerQueryRequest>(), It.IsAny<CancellationToken>())).ReturnsAsync(new LedgerQueryResult { Success = true, Entries = new List<LedgerEntry> { new LedgerEntry { EntryId = "E3" } }, TotalCount = 1 });
        }

        private static LedgerPostingRequest CreateTestRequest(string? txId = null)
        {
            return new LedgerPostingRequest
            {
                TransactionId = txId ?? "ORCH-TX-TEST-001",
                DebitAccountId = "DEBIT-ACC-001",
                CreditAccountId = "CREDIT-ACC-001",
                VaultId = "VAULT-001",
                Amount = 10000m,
                Currency = "USD",
                Description = "Orchestrator test transaction",
                RequestedBy = "unit-test",
                RequireAllLayers = true
            };
        }
    }
}
