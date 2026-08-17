using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricLedgerServiceTests
{
    private sealed class ThrowingConnectionFactory : IFabricSqlConnectionFactory
    {
        public Task<System.Data.Common.DbConnection> OpenAsync(CancellationToken cancellationToken) =>
            throw new InvalidOperationException("Microsoft Fabric SQL token acquisition returned an empty token");
    }

    [Fact]
    public async Task FailsClosedWhenConnectionCannotBeEstablished()
    {
        var service = new MicrosoftFabricLedgerService(new ThrowingConnectionFactory(), Mock.Of<Common.Fabric.Audit.IAuditTrail>());

        var result = await service.VerifyLedgerAsync();

        Assert.False(result.Verified);
        Assert.Equal(0, result.DigestCount);
        Assert.Null(result.LatestDigestCommitTimeUtc);
        Assert.Contains("token acquisition", result.ErrorMessage);
    }
}
