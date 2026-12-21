using Fabric.Data.Data.Models;
using KoreNet.API.Workers.Rails;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BitcoinOnchainRailProviderTests
{
    private readonly BitcoinOnchainRailProvider _provider =
        new(NullLogger<BitcoinOnchainRailProvider>.Instance);

    [Fact]
    public void CanHandleMatchesExactBitcoinOnchainContract()
    {
        var transfer = CreateTransfer("BTC", "Bitcoin", "ONCHAIN");

        Assert.True(_provider.CanHandle(transfer));
        Assert.False(_provider.CanHandle(CreateTransfer("BTC", "Bitcoin", "LIGHTNING")));
        Assert.False(_provider.CanHandle(CreateTransfer("USD", "Bitcoin", "ONCHAIN")));
        Assert.False(_provider.CanHandle(CreateTransfer("BTC", "Other", "ONCHAIN")));
    }

    [Fact]
    public async Task DispatchReturnsApprovalRequirementWithoutFabricatingUetr()
    {
        var transfer = CreateTransfer("BTC", "Bitcoin", "ONCHAIN");

        var result = await _provider.DispatchAsync(
            transfer,
            new TreasuryRecipient { RecipientCode = "VZ-BTC" },
            CancellationToken.None);

        Assert.False(result.Success);
        Assert.True(result.RequiresApproval);
        Assert.Equal("BTC_ONCHAIN", result.Rail);
        Assert.Equal("BITCOIN_ONCHAIN", result.Provider);
        Assert.Null(result.Uetr);
        Assert.StartsWith("BTC-APPROVAL-", result.ApprovalReference);
    }

    private static TreasuryTransfer CreateTransfer(
        string currency,
        string provider,
        string method) => new()
    {
        TransferId = "VZ-BTC-TRANSFER-001",
        Currency = currency,
        Provider = provider,
        Method = method,
        TransferType = "T+0"
    };
}