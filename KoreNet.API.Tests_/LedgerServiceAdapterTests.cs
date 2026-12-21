using System;
using System.Threading.Tasks;
using KoreNet.API.Services.UnifiedAccount;
using Xunit;
using CF = Common.Fabric.Services;

namespace KoreNet.API.Tests;

public sealed class LedgerServiceAdapterTests
{
    [Fact]
    public void ImplementsCommonFabricLedgerContract()
    {
        Assert.True(typeof(CF.ILedgerService).IsAssignableFrom(typeof(LedgerServiceAdapter)));
    }

    [Fact]
    public async Task CreateLedgerEntryAsync_FailsClosed()
    {
        var adapter = new LedgerServiceAdapter(null!);

        var error = await Assert.ThrowsAsync<NotSupportedException>(
            () => adapter.CreateLedgerEntryAsync(new CF.LedgerEntryRequest()));

        Assert.Contains("governed ledger runbook path", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task FreezeAndUnfreezeAsync_FailClosed()
    {
        var adapter = new LedgerServiceAdapter(null!);

        await Assert.ThrowsAsync<NotSupportedException>(
            () => adapter.FreezeUpstreamMutationAsync(Guid.NewGuid(), "test"));
        await Assert.ThrowsAsync<NotSupportedException>(
            () => adapter.UnfreezeUpstreamMutationAsync(Guid.NewGuid(), "test"));
    }
}
