using KoreNet.Persistence.SqlServer.Krpt;
using Microsoft.Data.SqlClient;
using Xunit;

namespace KoreNet.Krpt.Tests;

[Collection(KrptSqlServerCollection.Name)]
public sealed class KrptSqlServerNonceTests(KrptSqlServerFixture fixture)
{
    [Fact]
    public async Task IndependentInstancesHaveExactlyOneWinner()
    {
        var nonce = Guid.NewGuid().ToString();
        var attempts = Enumerable.Range(0, 24).Select(_ => Task.Run(() =>
        {
            using var source = fixture.CreateDataSource();
            return new SqlServerKrptNonceStore(source).TryConsume(nonce);
        }));
        Assert.Single((await Task.WhenAll(attempts)).Where(consumed => consumed));
    }

    [Fact]
    public async Task ConsumedNonceSurvivesConnectionAndServerRestart()
    {
        var nonce = Guid.NewGuid().ToString();
        using (var source = fixture.CreateDataSource())
            Assert.True(new SqlServerKrptNonceStore(source).TryConsume(nonce));
        await fixture.Container.StopAsync();
        await fixture.Container.StartAsync();
        await using var restarted = fixture.CreateDataSource();
        Assert.False(new SqlServerKrptNonceStore(restarted).TryConsume(nonce));
        Assert.True(new SqlServerKrptNonceStore(restarted).TryConsume(Guid.NewGuid().ToString()));
    }

    [Fact]
    public async Task StorageFailureThrowsAndDoesNotConsume()
    {
        var nonce = Guid.NewGuid().ToString();
        using (var unavailable = KoreNet.Common.Persistence.KoreDb.CreateDataSource(
                   "Server=127.0.0.1,1;Database=krpt_isolated;User Id=isolated;Password=<redacted:rotate>;Connect Timeout=1;Encrypt=False"))
            Assert.Throws<SqlException>(() => new SqlServerKrptNonceStore(unavailable).TryConsume(nonce));
        await using var source = fixture.CreateDataSource();
        Assert.True(new SqlServerKrptNonceStore(source).TryConsume(nonce));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    public void InvalidNonceNeverReachesStorage(string? nonce)
    {
        using var source = fixture.CreateDataSource();
        Assert.ThrowsAny<ArgumentException>(() => new SqlServerKrptNonceStore(source).TryConsume(nonce!));
    }

    [Fact]
    public async Task StoredNonceIsHashedAndHasNoRetentionExpiry()
    {
        var nonce = Guid.NewGuid().ToString();
        await using var source = fixture.CreateDataSource();
        Assert.True(new SqlServerKrptNonceStore(source).TryConsume(nonce));
        await using var command = source.CreateCommand("""
            SELECT COUNT(*) FROM payments_sa.idempotency_keys
            WHERE consumer_name = @consumer AND (message_id = @nonce OR expires_at <> '9999-12-31')
            """);
        command.Parameters.Add(new SqlParameter("@consumer", SqlServerKrptNonceStore.ConsumerName));
        command.Parameters.Add(new SqlParameter("@nonce", nonce));
        Assert.Equal(0, (int)(await command.ExecuteScalarAsync())!);
    }
}
