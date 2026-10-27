using KoreNet.Persistence.Postgres.Krpt;
using Npgsql;
using Xunit;

namespace KoreNet.Krpt.Tests;

[Collection(KrptPostgresCollection.Name)]
public sealed class KrptPostgresNonceTests(KrptPostgresFixture fixture)
{
    [Fact]
    public async Task IndependentInstancesHaveExactlyOneWinner()
    {
        var nonce = Guid.NewGuid().ToString();
        var attempts = Enumerable.Range(0, 24).Select(_ => Task.Run(() =>
        {
            using var source = fixture.CreateDataSource();
            return new PostgresKrptNonceStore(source).TryConsume(nonce);
        }));
        Assert.Single((await Task.WhenAll(attempts)).Where(consumed => consumed));
    }

    [Fact]
    public async Task ConsumedNonceSurvivesConnectionAndServerRestart()
    {
        var nonce = Guid.NewGuid().ToString();
        using (var source = fixture.CreateDataSource())
            Assert.True(new PostgresKrptNonceStore(source).TryConsume(nonce));
        await fixture.Container.StopAsync();
        await fixture.Container.StartAsync();
        await using var restarted = fixture.CreateDataSource();
        Assert.False(new PostgresKrptNonceStore(restarted).TryConsume(nonce));
        Assert.True(new PostgresKrptNonceStore(restarted).TryConsume(Guid.NewGuid().ToString()));
    }

    [Fact]
    public async Task StorageFailureThrowsAndDoesNotConsume()
    {
        var nonce = Guid.NewGuid().ToString();
        using (var unavailable = NpgsqlDataSource.Create("Host=127.0.0.1;Port=1;Database=krpt_isolated;Username=isolated;Timeout=1"))
            Assert.Throws<NpgsqlException>(() => new PostgresKrptNonceStore(unavailable).TryConsume(nonce));
        await using var source = fixture.CreateDataSource();
        Assert.True(new PostgresKrptNonceStore(source).TryConsume(nonce));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    public void InvalidNonceNeverReachesStorage(string? nonce)
    {
        using var source = fixture.CreateDataSource();
        Assert.ThrowsAny<ArgumentException>(() => new PostgresKrptNonceStore(source).TryConsume(nonce!));
    }

    [Fact]
    public async Task StoredNonceIsHashedAndHasNoRetentionExpiry()
    {
        var nonce = Guid.NewGuid().ToString();
        await using var source = fixture.CreateDataSource();
        Assert.True(new PostgresKrptNonceStore(source).TryConsume(nonce));
        await using var command = source.CreateCommand("""
            SELECT count(*) FROM idempotency_keys
            WHERE consumer_name = $1 AND (message_id = $2 OR expires_at <> 'infinity'::timestamptz)
            """);
        command.Parameters.AddWithValue(PostgresKrptNonceStore.ConsumerName);
        command.Parameters.AddWithValue(nonce);
        Assert.Equal(0L, await command.ExecuteScalarAsync());
    }
}