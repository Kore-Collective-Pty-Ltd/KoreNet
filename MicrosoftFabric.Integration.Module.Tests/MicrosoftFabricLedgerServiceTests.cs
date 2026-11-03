using Common.Fabric.Audit;
using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricLedgerServiceTests
{
    [Fact]
    public async Task VerifiesConsistentPostgresLedger()
    {
        var snapshot = new PostgresLedgerSnapshot(2, 5, 0, 0, DateTimeOffset.UtcNow);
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
        var service = CreateService(new PostgresLedgerSnapshot(2, 5, 0, 1, DateTimeOffset.UtcNow));

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(1, result.LatestBalanceMismatchCount);
        Assert.Contains("mismatches", result.ErrorMessage);
    }

    [Fact]
    public async Task FailsClosedWhenLedgerIsEmpty()
    {
        var service = CreateService(new PostgresLedgerSnapshot(0, 5, 0, 0, null));

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Contains("no entries", result.ErrorMessage);
    }

    [Fact]
    public async Task FailsClosedWhenConnectionCannotBeEstablished()
    {
        var reader = new Mock<IPostgresLedgerReader>();
        reader.Setup(item => item.ReadAsync(It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Azure PostgreSQL connection failed"));
        var service = new MicrosoftFabricLedgerService(reader.Object, Mock.Of<IAuditTrail>());

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(0, result.EntryCount);
        Assert.Contains("PostgreSQL connection", result.ErrorMessage);
    }

    [Theory]
    [InlineData("Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;Username=test;Password=test;SSL Mode=Require", true)]
    [InlineData("Host=korenetprog.postgres.database.azure.com;Database=postgres;Username=test;Password=test", false)]
    [InlineData("Host=koresql0001.database.windows.net;Database=korenet_fabric;Username=test;Password=test", false)]
    [InlineData("", false)]
    public void LedgerOptionsRequireKoreNetFabricAzurePostgres(string connectionString, bool expectedValid)
    {
        Assert.Equal(expectedValid, MicrosoftFabricLedgerOptions.IsValidConnectionString(connectionString));
    }

    [Fact]
    public void ReconciliationQueryTargetsCanonicalPostgresLedgerTables()
    {
        Assert.Contains("ledger.ledger_entries", PostgresLedgerReader.ReconciliationQuery);
        Assert.Contains("ledger.ledger_accounts", PostgresLedgerReader.ReconciliationQuery);
        Assert.DoesNotContain("sys.database_ledger", PostgresLedgerReader.ReconciliationQuery);
    }

    private static MicrosoftFabricLedgerService CreateService(PostgresLedgerSnapshot snapshot)
    {
        var reader = new Mock<IPostgresLedgerReader>();
        reader.Setup(item => item.ReadAsync(It.IsAny<CancellationToken>())).ReturnsAsync(snapshot);
        return new MicrosoftFabricLedgerService(reader.Object, Mock.Of<IAuditTrail>());
    }
}
