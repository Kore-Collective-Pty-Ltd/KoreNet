using System.Text.RegularExpressions;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services
{
    public class GlobalForceReleaseServiceTests
    {
        private static readonly Regex VaultPattern = new(@"^KORE-VLT-[A-F0-9]{8}-[A-F0-9]{4}$");
        private static readonly Regex TransactionPattern = new(@"^KORE-TXN-[A-F0-9]{8}-[A-F0-9]{4}$");

        [Fact]
        public async Task ExecuteGlobalForceReleaseAsync_AllVaultTypes_UsesValidKoreIds()
        {
            var service = CreateService(out var broadcastMock);
            var request = CreateRequest();
            request.TargetVaultTypes.Add(GlobalForceVaultType.All);
            request.Currencies.Add("USD");

            var result = await service.ExecuteGlobalForceReleaseAsync(request);

            Assert.True(result.Success);
            Assert.Equal(34, result.TotalVaultsProcessed);
            Assert.All(result.VaultResults, vault => Assert.Matches(VaultPattern, vault.VaultId));
            broadcastMock.Verify(
                service => service.BroadcastVaultTransaction(
                    It.IsRegex(VaultPattern.ToString()),
                    It.IsRegex(TransactionPattern.ToString()),
                    It.IsAny<VaultTransactionData>()),
                Times.Exactly(34));
        }

        [Fact]
        public async Task ExecuteSingleVaultForceReleaseAsync_LegacyVaultId_NormalizesVaultId()
        {
            var service = CreateService(out var broadcastMock);
            var context = ForceOverrideContext.FullForce("bryan-maiden", "test override");

            var result = await service.ExecuteSingleVaultForceReleaseAsync(
                "VAULT-All-001-KORE",
                GlobalForceVaultType.Standard,
                "USD",
                1m,
                context);

            Assert.True(result.Success);
            Assert.Matches(VaultPattern, result.VaultId);
            broadcastMock.Verify(
                service => service.BroadcastVaultTransaction(
                    It.IsRegex(VaultPattern.ToString()),
                    It.IsRegex(TransactionPattern.ToString()),
                    It.Is<VaultTransactionData>(data =>
                        VaultPattern.IsMatch(data.VaultKoreId) &&
                        VaultPattern.IsMatch(data.SourceAccountKoreId) &&
                        Regex.IsMatch(data.TargetAccountKoreId, "^KORE-ENT-[A-F0-9]{8}-[A-F0-9]{4}$"))),
                Times.Once);
        }

        private static GlobalForceReleaseService CreateService(out Mock<IVaultBroadcastService> broadcastMock)
        {
            var auditMock = new Mock<IAuditTrail>();
            auditMock
                .Setup(service => service.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);

            broadcastMock = new Mock<IVaultBroadcastService>();
            broadcastMock
                .Setup(service => service.BroadcastVaultTransaction(
                    It.IsAny<string>(),
                    It.IsAny<string>(),
                    It.IsAny<VaultTransactionData>()))
                .Returns(Task.CompletedTask);

            return new GlobalForceReleaseService(
                Mock.Of<ILogger<GlobalForceReleaseService>>(),
                auditMock.Object,
                new KoreIdService(),
                broadcastMock.Object,
                Mock.Of<IUniversalLickService>(),
                Mock.Of<IUniversalSettlementService>());
        }

        private static GlobalForceReleaseOperationRequest CreateRequest()
        {
            return new GlobalForceReleaseOperationRequest
            {
                OperationId = "GFR-TEST-001",
                IdempotencyKey = "GFR-TEST-001",
                ForceContext = ForceOverrideContext.FullForce("bryan-maiden", "test override"),
                BroadcastToUll = false,
                SyncWithMasterVault = false,
                ReinstatePairings = false,
                GenerateDocumentation = false,
                IncludeDigitalNotarization = false
            };
        }
    }
}
