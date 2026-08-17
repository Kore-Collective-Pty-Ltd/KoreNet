using System.ComponentModel.DataAnnotations;
using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricLedgerServiceTests
{
    private sealed class ThrowingConnectionFactory : IFabricSqlConnectionFactory
    {
        public Task<System.Data.Common.DbConnection> OpenAsync(CancellationToken cancellationToken) =>
            throw new InvalidOperationException("Azure SQL ledger token acquisition returned an empty token");
    }

    [Fact]
    public async Task FailsClosedWhenConnectionCannotBeEstablished()
    {
        var service = new MicrosoftFabricLedgerService(new ThrowingConnectionFactory(), Mock.Of<Common.Fabric.Audit.IAuditTrail>());

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(0, result.DigestCount);
        Assert.Null(result.LastVerifiedBlockId);
        Assert.Contains("token acquisition", result.ErrorMessage);
    }

    [Theory]
    [InlineData("koresql0001.database.windows.net", true)]
    [InlineData("fabricwarehouse.datawarehouse.fabric.microsoft.com", false)]
    [InlineData("", false)]
    public void LedgerOptionsRequireAzureSqlDatabaseEndpoint(string server, bool expectedValid)
    {
        var options = new MicrosoftFabricLedgerOptions
        {
            Server = server,
            Database = "KoreNetFabricLedger",
        };
        var results = new List<ValidationResult>();

        var valid = Validator.TryValidateObject(options, new ValidationContext(options), results, true);

        Assert.Equal(expectedValid, valid);
    }
}
