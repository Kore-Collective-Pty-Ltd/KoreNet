using Common.Fabric.Audit;
using Common.Fabric.Logging;
using CryptoHostService.Module.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Sentinel.Core.Services.Integration;
using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// CAMPAIGN-NO-STUBS-COMPLETION-001 WI3: connectors that minted GUID references and
/// returned Success=true without any upstream bank / custody evidence now refuse.
/// </summary>
public sealed class ConnectorFabricatedSuccessFailClosedTests
{
    private static BankingIntegrationService Banking(HttpMessageHandler? handler = null)
        => new(
            Mock.Of<IQuantumBarclaysService>(),
            new HttpClient(handler ?? new ThrowingHandler()),
            NullLogger<BankingIntegrationService>.Instance,
            new ConfigurationBuilder().Build());

    public static TheoryData<string> Banks() => new() { "Barclays", "Investec", "Standard", "FNB", "Nedbank" };

    [Theory]
    [MemberData(nameof(Banks))]
    public async Task PerBankTransfer_RefusesWithoutConnector_AndIssuesNoReference(string bank)
    {
        var svc = Banking();
        var request = new QuantumBankingRequest { Amount = 100m, Currency = "USD" };
        var result = bank switch
        {
            "Barclays" => await svc.ExecuteQuantumBarclaysTransferAsync(request),
            "Investec" => await svc.ExecuteInvestecTransferAsync(request),
            "Standard" => await svc.ExecuteStandardBankTransferAsync(request),
            "FNB" => await svc.ExecuteFNBTransferAsync(request),
            _ => await svc.ExecuteNedbankTransferAsync(request),
        };
        Assert.False(result.Success);
        Assert.Null(result.TransferId);
        Assert.False(result.QuantumSecured);
        Assert.Contains("no live", result.Reason);
        Assert.Equal(default, result.EstimatedSettlement);
    }

    [Fact]
    public async Task Sepa_RefusesWithoutConnector()
    {
        var result = await Banking().ExecuteSEPATransferAsync(new SEPARequest { Amount = 10m, DestinationIBAN = "DE00" });
        Assert.False(result.Success);
        Assert.Equal(string.Empty, result.SEPAReference);
    }

    [Fact]
    public async Task Swift_WithoutGatewayConfig_Throws_AndNeverCallsNetwork()
    {
        Environment.SetEnvironmentVariable("SWIFT_GATEWAY_URL", null);
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => Banking().ExecuteSWIFTTransferAsync(new SWIFTRequest { Amount = 1m, Currency = "USD" }));
    }

    [Fact]
    public async Task Balance_IsMarkedSuccessOnlyFromBankResponse_AndRequiresCurrency()
    {
        Environment.SetEnvironmentVariable("TESTBANK_API_URL", "https://bank.invalid");
        Environment.SetEnvironmentVariable("TESTBANK_API_KEY", "k");
        try
        {
            var ok = await Banking(new JsonHandler("{\"availableBalance\":12.5,\"currency\":\"EUR\"}"))
                .CheckBankBalanceAsync("A1", "testbank");
            Assert.True(ok.Success);
            Assert.Equal(12.5m, ok.AvailableBalance);
            Assert.Equal("EUR", ok.Currency);

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => Banking(new JsonHandler("{\"availableBalance\":1,\"currency\":null}")).CheckBankBalanceAsync("A1", "testbank"));
        }
        finally
        {
            Environment.SetEnvironmentVariable("TESTBANK_API_URL", null);
            Environment.SetEnvironmentVariable("TESTBANK_API_KEY", null);
        }
    }

    private static CryptoHostServiceService CryptoHost()
        => new(
            NullLogger<CryptoHostServiceService>.Instance,
            Mock.Of<IAuditTrail>(),
            Mock.Of<IStructuredLogger>(),
            new FabricDbContext(new DbContextOptionsBuilder<FabricDbContext>().Options));

    public static TheoryData<string> CustodyOperations() => new()
    {
        "generate", "revoke", "rotate", "backup", "restore", "sign",
        "msig-init", "msig-add", "msig-final", "hd", "2fa-on", "2fa-off",
    };

    [Theory]
    [MemberData(nameof(CustodyOperations))]
    public async Task CryptoHost_CustodyOperations_RefuseWithoutKms(string operation)
    {
        var svc = CryptoHost();
        Func<Task> call = operation switch
        {
            "generate" => () => svc.GenerateKeyPairAsync(null!),
            "revoke" => () => svc.RevokeKeyAsync("k", "r"),
            "rotate" => () => svc.RotateKeyAsync("k"),
            "backup" => () => svc.BackupKeyAsync("k", "p"),
            "restore" => () => svc.RestoreKeyAsync(null!),
            "sign" => () => svc.SignTransactionAsync(null!),
            "msig-init" => () => svc.InitiateMultiSigTransactionAsync(null!),
            "msig-add" => () => svc.AddMultiSigSignatureAsync("t", null!),
            "msig-final" => () => svc.FinalizeMultiSigTransactionAsync("t"),
            "hd" => () => svc.CreateHDWalletAsync(null!),
            "2fa-on" => () => svc.EnableTwoFactorAsync("w", null!),
            _ => () => svc.DisableTwoFactorAsync("w", "123456"),
        };
        await Assert.ThrowsAsync<NotSupportedException>(call);
    }

    [Fact]
    public async Task CryptoHost_TwoFactorVerification_NeverAcceptsArbitraryCode()
        => Assert.False(await CryptoHost().VerifyTwoFactorAsync("w", "123456"));

    [Theory]
    [InlineData("0x0000000000000000000000000000000000000000", "ETH", true)]
    [InlineData("anything", "SOL", false)]
    public async Task CryptoHost_UnknownChainAddressesAreNotValid(string address, string chain, bool expected)
        => Assert.Equal(expected, (await CryptoHost().ValidateAddressAsync(address, chain)).IsValid);

    private sealed class ThrowingHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
            => throw new InvalidOperationException("network must not be called");
    }

    private sealed class JsonHandler(string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
            => Task.FromResult(new HttpResponseMessage(System.Net.HttpStatusCode.OK)
            {
                Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
            });
    }
}
