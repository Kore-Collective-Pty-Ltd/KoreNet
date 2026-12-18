using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

/// <summary>
/// OmniviewVisibilityService reported observability it never gathered: a flat
/// AvailableBalance of 1,000,000 USD for any vault id, a manufactured
/// "Compliance validation passed" state history, key domains and signers timestamped
/// from DateTime.UtcNow, and - for any transaction id - two signature records naming
/// real people with Valid = true.
/// </summary>
public class OmniviewVisibilityNoFabricationTests
{
    private static OmniviewVisibilityService BuildService() => new(
        NullLogger<OmniviewVisibilityService>.Instance,
        Mock.Of<IAuditTrail>(),
        Mock.Of<IUniversalVisibilityService>(),
        Mock.Of<IOmegaUltraVisibilityService>(),
        Mock.Of<IUniversalLickService>());

    [Theory]
    [InlineData("VAULT-1")]
    [InlineData("does-not-exist")]
    [InlineData("")]
    public async Task ApoVisibilityReportsNoBalanceItDidNotRead(string vaultId)
    {
        var result = await BuildService().GetApoVisibilityAsync(vaultId);

        // null, not 0: an absence of data is not a balance of zero.
        Assert.Null(result.AvailableBalance);
        Assert.Null(result.PendingBalance);
        Assert.Null(result.OutstandingBalance);
        Assert.Null(result.TotalBalance);

        Assert.Equal(OmniviewVisibilityService.ApoStateUndetermined, result.CurrentState);
        Assert.Empty(result.StateHistory);
        Assert.Equal(string.Empty, result.Currency);
        Assert.Equal(vaultId, result.VaultId);
    }

    [Fact]
    public async Task ApoVisibilityDoesNotReturnTheSameAnswerForEveryVault()
    {
        var service = BuildService();

        var first = await service.GetApoVisibilityAsync("VAULT-A");
        var second = await service.GetApoVisibilityAsync("VAULT-B");

        // The only thing that may differ is the echoed id; no balance is asserted
        // for either, so one cannot be mistaken for a funded vault.
        Assert.Null(first.AvailableBalance);
        Assert.Null(second.AvailableBalance);
        Assert.NotEqual(first.VaultId, second.VaultId);
    }

    [Fact]
    public async Task LickStatusReportsUnverifiedRatherThanOperational()
    {
        var result = await BuildService().GetLickStatusAsync();

        Assert.Equal(OmniviewVisibilityService.LickStatusUnverified, result.OverallStatus);
        Assert.Empty(result.KeyDomains);
        Assert.Empty(result.AuthorizedSigners);
        Assert.Equal(0, result.MultiSigThreshold);
        Assert.Equal(string.Empty, result.ComplianceLevel);
    }

    [Theory]
    [InlineData("TXN-1")]
    [InlineData("never-existed")]
    public async Task TransactionTraceClaimsNoSignaturesItCannotSee(string transactionId)
    {
        var trace = await BuildService().TraceTransactionOmniviewAsync(transactionId);

        // An unsigned transaction must not come back looking signed by named people.
        Assert.Empty(trace.LickSignatures);
        Assert.Empty(trace.ApoStates);
    }
}
