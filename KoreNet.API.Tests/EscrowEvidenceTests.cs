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
    [InlineData("\"12345678901234567890.12345678\"")]
    [InlineData("12345678901234567890.12345678")]
    public async Task GpiConsumerPreservesExactAmountAndInternalEvidence(string amount)
    {
        var result = await ReadGpiEvidenceAsync("{\"uetr\":\"test-uetr\",\"credited\":true,"
            + "\"creditBasis\":\"escrow_lock\",\"evidenceState\":\"partial\",\"amount\":" + amount
            + ",\"currency\":\"ZAR\",\"confirmedAt\":\"2026-10-14T10:00:00+02:00\"}");

        Assert.True(result.CreditConfirmed);
        Assert.True(result.AmountRecorded);
        Assert.Equal(12345678901234567890.12345678m, result.Amount);
        Assert.Equal("escrow_lock", result.CreditBasis);
        Assert.Equal("partial", result.EvidenceState);
        Assert.Equal(new DateTime(2026, 10, 14, 8, 0, 0, DateTimeKind.Utc), result.ConfirmedAt);
        Assert.Equal("2026-10-14T10:00:00+02:00", result.ConfirmedAtSource);
    }

    [Fact]
    public async Task GpiConsumerDoesNotInventMissingEvidenceValues()
    {
        var result = await ReadGpiEvidenceAsync("{\"credited\":false,\"amount\":null,\"confirmedAt\":\"\"}");
        Assert.False(result.CreditConfirmed);
        Assert.False(result.AmountRecorded);
        Assert.Equal(default, result.ConfirmedAt);
        Assert.Equal("unknown", result.CreditBasis);
    }

    [Theory]
    [InlineData("{\"credited\":true,\"amount\":\"NaN\"}")]
    [InlineData("{\"credited\":true,\"amount\":\"0.12345678901234567890123456789\"}")]
    [InlineData("{\"credited\":true,\"uetr\":\"another-uetr\"}")]
    public async Task GpiConsumerRejectsMalformedEvidence(string body)
    {
        await Assert.ThrowsAsync<System.Text.Json.JsonException>(() => ReadGpiEvidenceAsync(body));
    }

    [Fact]
    public async Task GpiConsumerPropagatesCallerCancellation()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            ReadGpiEvidenceAsync("{\"credited\":false}", cancellation.Token));
    }

    private static async Task<BankCreditConfirmation> ReadGpiEvidenceAsync(string body,
        CancellationToken cancellationToken = default)
    {
        using var client = new HttpClient(new OracleResponseHandler(body));
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(client);
        var service = new EscrowSettlementService(
            logger: NullLogger<EscrowSettlementService>.Instance,
            auditTrail: Mock.Of<global::Common.Fabric.Audit.IAuditTrail>(),
            escrowService: null!, settlementService: null!, koreIdService: null!, lickKeyService: null!,
            complianceEngine: null!, pdfService: null!, swiftService: null!, notificationService: null!,
            atomicSettlementService: null!, koreChainEscrow: null!, httpClientFactory: factory.Object,
            configuration: new ConfigurationBuilder().Build(), dbContext: null!, fabricContext: null!,
            httpContextAccessor: null!);
        var method = typeof(EscrowSettlementService).GetMethod("CheckBankCreditStatusAsync",
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!;
        var task = (Task<BankCreditConfirmation>)method.Invoke(service,
            new object[] { "test-uetr", cancellationToken })!;
        return await task;
    }

    private sealed class OracleResponseHandler(string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            return Task.FromResult(new HttpResponseMessage(System.Net.HttpStatusCode.OK)
            {
                Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
            });
        }
    }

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