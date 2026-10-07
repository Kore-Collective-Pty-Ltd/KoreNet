using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.KoreChain;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class EscrowEvidenceTests
{
    [Theory]
    [InlineData("ethereum")]
    [InlineData("TRON")]
    [InlineData("KORECHAIN")]
    public async Task MissingContractNeverInventsAddressOrCallsProvider(string chain)
    {
        var gateway = new Mock<IProductionBlockchainGateway>(MockBehavior.Strict);
        var blockchain = new Mock<IProductionBlockchainService>(MockBehavior.Strict);
        var anchor = new Mock<IKoreChainClient>(MockBehavior.Strict);
        var escrowContract = new Mock<IKoreChainEscrowContractClient>(MockBehavior.Strict);
        var service = new EscrowSmartContractService(NullLogger<EscrowSmartContractService>.Instance,
            gateway.Object, blockchain.Object, anchor.Object, escrowContract.Object, new ConfigurationBuilder().Build());

        var result = await service.LockFundsAsync(new EscrowLockRequest {
            Blockchain = chain, Amount = 10m, Currency = "ZAR", KoreId = "test-reference",
            CorrelationId = "test-correlation"
        });

        Assert.False(result.Success);
        Assert.Equal("CONTRACT_NOT_CONFIGURED", result.Status);
        Assert.True(string.IsNullOrEmpty(result.ContractAddress));
        Assert.True(string.IsNullOrEmpty(result.TransactionHash));
        gateway.VerifyNoOtherCalls();
        blockchain.VerifyNoOtherCalls();
        anchor.VerifyNoOtherCalls();
        escrowContract.VerifyNoOtherCalls();
    }

    [Fact]
    public void AnchoringIsNotAnEscrowLock()
    {
        Assert.False(new EscrowLockResponse { Status = "ANCHORED_ONLY" }.Success);
        Assert.False(new EscrowLockResponse { Status = "TRANSFER_CONFIRMED" }.Success);
    }

    [Fact]
    public async Task MissingCurrencyIsNotSilentlyChangedToUsd()
    {
        var service = new EscrowSmartContractService(NullLogger<EscrowSmartContractService>.Instance,
            Mock.Of<IProductionBlockchainGateway>(), Mock.Of<IProductionBlockchainService>(),
            Mock.Of<IKoreChainClient>(), Mock.Of<IKoreChainEscrowContractClient>(), new ConfigurationBuilder().Build());
        var response = await service.CreateEscrowAsync(new global::Common.Fabric.Services.CreateEscrowRequest {
            EscrowId = "test-escrow", Amount = 10m
        });
        Assert.False(response.Success);
        Assert.Equal("INVALID_CURRENCY", response.Status);
    }

    [Fact]
    public async Task PerChainAddressWithoutKoreChainContractFailsClosedBeforeAnyChainCall()
    {
        var anchor = new Mock<IKoreChainClient>(MockBehavior.Strict);
        var escrowContract = new Mock<IKoreChainEscrowContractClient>(MockBehavior.Strict);
        var gateway = new Mock<IProductionBlockchainGateway>(MockBehavior.Strict);
        var address = "0x" + new string('1', 40);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> {
            ["Blockchain:ethereum:EscrowContractAddress"] = address,
            ["Escrow:UseKoreChainAnchoring"] = "true"
        }).Build();
        var service = new EscrowSmartContractService(NullLogger<EscrowSmartContractService>.Instance,
            gateway.Object, Mock.Of<IProductionBlockchainService>(), anchor.Object, escrowContract.Object, configuration);

        var result = await service.CreateEscrowAsync(new global::Common.Fabric.Services.CreateEscrowRequest {
            EscrowId = "test-request", Chain = "ethereum", Currency = "ZAR", Amount = 10m, Beneficiary = "test-beneficiary"
        });

        Assert.False(result.Success);
        Assert.Equal("CONTRACT_NOT_CONFIGURED", result.Status);
        Assert.True(string.IsNullOrEmpty(result.TransactionHash));
        gateway.VerifyNoOtherCalls();
        anchor.VerifyNoOtherCalls();
        escrowContract.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task VerifiedContractLockPreservesCurrencyAndAnchorsEvidence()
    {
        var anchor = new Mock<IKoreChainClient>();
        AnchorRequest? recorded = null;
        anchor.Setup(client => client.AnchorTamperLockAsync(It.IsAny<AnchorRequest>(), It.IsAny<CancellationToken>()))
            .Callback<AnchorRequest, CancellationToken>((request, token) => recorded = request)
            .ReturnsAsync(new AnchorResult("test-anchor", "test-anchor-transaction", DateTimeOffset.UtcNow, "test-network", null));
        var gateway = new Mock<IProductionBlockchainGateway>(MockBehavior.Strict);
        var koreChainAddress = "0x" + new string('2', 40);
        var escrowContract = new Mock<IKoreChainEscrowContractClient>(MockBehavior.Strict);
        escrowContract.Setup(client => client.CreateFiatEscrowLockAsync(
                "test-request", "test-beneficiary", 10m, "ZAR", koreChainAddress, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KoreChainEscrowLockResult {
                Success = true, EscrowId = "escrow-1", ContractAddress = koreChainAddress, TransactionHash = "test-lock-transaction"
            });
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> {
            ["Blockchain:ethereum:EscrowContractAddress"] = "0x" + new string('1', 40),
            ["Blockchain:korechain:EscrowContractAddress"] = koreChainAddress,
            ["Escrow:UseKoreChainAnchoring"] = "true"
        }).Build();
        var service = new EscrowSmartContractService(NullLogger<EscrowSmartContractService>.Instance,
            gateway.Object, Mock.Of<IProductionBlockchainService>(), anchor.Object, escrowContract.Object, configuration);

        var result = await service.CreateEscrowAsync(new global::Common.Fabric.Services.CreateEscrowRequest {
            EscrowId = "test-request", Chain = "ethereum", Currency = "ZAR", Amount = 10m, Beneficiary = "test-beneficiary"
        });

        Assert.True(result.Success);
        Assert.Equal("LOCKED", result.Status);
        Assert.Equal("KORECHAIN", result.Blockchain);
        Assert.Equal(koreChainAddress, result.ContractAddress);
        Assert.Equal("test-lock-transaction", result.TransactionHash);
        Assert.Equal("escrow-1", result.EscrowId);
        Assert.NotNull(recorded);
        Assert.Equal("test-request", recorded.KoreId);
        Assert.Contains(recorded.Artifacts, artifact => artifact.Type == "amount" && artifact.Uri.EndsWith("/ZAR"));
        gateway.VerifyNoOtherCalls();
        escrowContract.VerifyAll();
    }
}