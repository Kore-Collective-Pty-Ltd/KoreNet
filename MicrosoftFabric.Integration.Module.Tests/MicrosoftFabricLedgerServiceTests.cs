using Common.Fabric.Audit;
using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricLedgerServiceTests
{
    [Fact]
    public async Task VerifiesConsistentFabricLedger()
    {
        var snapshot = new FabricLedgerSnapshot(2, 5, 0, 0, DateTimeOffset.UtcNow);
        var service = CreateService(snapshot);

        var result = await service.VerifyLedgerAsync();

        Assert.True(result.Verified);
        Assert.Equal(2, result.EntryCount);
        Assert.Equal(5, result.AccountCount);
        Assert.Null(result.ErrorMessage);
    }

    [Fact]
    public async Task FailsClosedWhenBalancesMismatch()
    {
        var service = CreateService(new FabricLedgerSnapshot(2, 5, 0, 1, DateTimeOffset.UtcNow));

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(1, result.LatestBalanceMismatchCount);
        Assert.Contains("mismatches", result.ErrorMessage);
    }

    [Fact]
    public async Task FailsClosedWhenLedgerIsEmpty()
    {
        var service = CreateService(new FabricLedgerSnapshot(0, 5, 0, 0, null));

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Contains("no entries", result.ErrorMessage);
    }

    [Fact]
    public async Task FailsClosedWhenConnectionCannotBeEstablished()
    {
        var reader = new Mock<IFabricLedgerReader>();
        reader.Setup(item => item.ReadAsync(It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Authoritative ledger connection failed"));
        var service = new MicrosoftFabricLedgerService(reader.Object, Mock.Of<IAuditTrail>());

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(0, result.EntryCount);
        Assert.Contains("connection failed", result.ErrorMessage);
    }

    [Theory]
    [InlineData("Server=koresql0001.database.windows.net;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=False", true)]
    [InlineData("Server=tcp:koresql0001.database.windows.net,1433;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=False;Authentication=Active Directory Default", true)]
    [InlineData("Server=koresql0001.database.windows.net;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=True", false)]
    [InlineData("Server=koresql0001.database.windows.net;Database=KoreNetProd;Encrypt=False", false)]
    [InlineData("Server=koresql0001.eastus.cloudapp.azure.com;Database=KoreNetProd;Encrypt=True", false)]
    [InlineData("Server=koresql0001.database.windows.net;Encrypt=True", false)]
    [InlineData("Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;Username=test;Password=test;SSL Mode=Require", false)]
    [InlineData("", false)]
    public void LedgerOptionsValidateAgainstAuthoritativeAzureSql(string connectionString, bool expectedValid)
    {
        Assert.Equal(expectedValid, MicrosoftFabricLedgerOptions.IsValidConnectionString(connectionString));
    }

    [Fact]
    public void ReconciliationQueryTargetsCanonicalLedgerTables()
    {
        Assert.Contains("ledger.ledger_entries", FabricLedgerReader.ReconciliationQuery);
        Assert.Contains("ledger.ledger_accounts", FabricLedgerReader.ReconciliationQuery);
        Assert.DoesNotContain("sys.database_ledger", FabricLedgerReader.ReconciliationQuery);
        Assert.DoesNotContain("COUNT(*)", FabricLedgerReader.ReconciliationQuery);
    }

    private static MicrosoftFabricLedgerService CreateService(FabricLedgerSnapshot snapshot)
    {
        var reader = new Mock<IFabricLedgerReader>();
        reader.Setup(item => item.ReadAsync(It.IsAny<CancellationToken>())).ReturnsAsync(snapshot);
        return new MicrosoftFabricLedgerService(reader.Object, Mock.Of<IAuditTrail>());
    }
}
