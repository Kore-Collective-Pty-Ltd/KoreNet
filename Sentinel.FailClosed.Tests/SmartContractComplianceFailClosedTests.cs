using System;
using System.Net.Http;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging.Abstractions;
using Sentinel.Core.Services.SmartContract;
using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// Verifies the Sentinel on-chain compliance smart-contract service fails closed:
/// with no configured KoreChain contract backend, it must throw rather than return a
/// fabricated passing compliance / execution result.
/// </summary>
public class SmartContractComplianceFailClosedTests
{
    private static SmartContractComplianceService BuildService()
        => new(NullLogger<SmartContractComplianceService>.Instance, new HttpClient());

    [Fact]
    public async Task AutomateAmlScreening_FailsClosed()
    {
        var svc = BuildService();
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.AutomateAMLScreeningAsync("0xcontract", "entity-1"));
    }

    [Fact]
    public async Task EnforceTransactionLimits_FailsClosed()
    {
        var svc = BuildService();
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.EnforceTransactionLimitsAsync("0xcontract", 1_000_000m));
    }

    [Fact]
    public async Task GetComplianceEvents_FailsClosed()
    {
        var svc = BuildService();
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.GetComplianceEventsAsync("0xcontract"));
    }
}
