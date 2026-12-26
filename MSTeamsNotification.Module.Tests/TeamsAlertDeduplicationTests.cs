using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using MSTeamsNotification.Module.Services;
using StackExchange.Redis;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class TeamsAlertDeduplicationTests
{
    [Fact]
    public async Task TryBegin_AcquiresProcessingLeaseWithCompareAndSetSemantics()
    {
        var (sut, database) = CreateSut();
        database.Setup(x => x.StringSetAsync(
                It.IsAny<RedisKey>(),
                It.IsAny<RedisValue>(),
                It.IsAny<TimeSpan?>(),
                It.IsAny<When>(),
                It.IsAny<CommandFlags>()))
            .ReturnsAsync(true);

        var lease = await sut.TryBeginAsync("payment|incident|fingerprint");

        Assert.Equal(TeamsAlertLeaseStatus.Acquired, lease.Status);
        Assert.StartsWith("teams:alert-dedupe:", lease.Key, StringComparison.Ordinal);
        Assert.StartsWith("processing:", lease.Token, StringComparison.Ordinal);
        database.Verify(x => x.StringSetAsync(
            It.Is<RedisKey>(key => key.ToString() == lease.Key),
            It.Is<RedisValue>(value => value.ToString() == lease.Token),
            It.Is<TimeSpan?>(expiry => expiry >= TimeSpan.FromSeconds(60)),
            When.NotExists,
            CommandFlags.DemandMaster), Times.Once);
    }

    [Fact]
    public async Task TryBegin_DeliveredMarkerCompletesWithoutReposting()
    {
        var (sut, database) = CreateSut();
        database.Setup(x => x.StringSetAsync(
                It.IsAny<RedisKey>(),
                It.IsAny<RedisValue>(),
                It.IsAny<TimeSpan?>(),
                It.IsAny<When>(),
                It.IsAny<CommandFlags>()))
            .ReturnsAsync(false);
        database.Setup(x => x.StringGetAsync(It.IsAny<RedisKey>(), It.IsAny<CommandFlags>()))
            .ReturnsAsync((RedisValue)"delivered:graph-message-1:2026-12-23T00:00:00.0000000+00:00");

        var lease = await sut.TryBeginAsync("payment|incident|fingerprint");

        Assert.Equal(TeamsAlertLeaseStatus.AlreadyDelivered, lease.Status);
    }

    [Fact]
    public async Task MarkDelivered_UsesLeaseTokenAndStoresGraphReceiptForThirtyDays()
    {
        var (sut, database) = CreateSut();
        database.Setup(x => x.ScriptEvaluateAsync(
                It.IsAny<string>(),
                It.IsAny<RedisKey[]>(),
                It.IsAny<RedisValue[]>(),
                It.IsAny<CommandFlags>()))
            .ReturnsAsync(RedisResult.Create((RedisValue)1, ResultType.Integer));
        var lease = new TeamsAlertLease(
            TeamsAlertLeaseStatus.Acquired,
            "teams:alert-dedupe:test",
            "processing:abc123");

        await sut.MarkDeliveredAsync(lease, "graph-message-1");

        database.Verify(x => x.ScriptEvaluateAsync(
            It.Is<string>(script =>
                script.Contains("redis.call('get', KEYS[1]) == ARGV[1]", StringComparison.Ordinal)
                && script.Contains("redis.call('set', KEYS[1], ARGV[2], 'PX', ARGV[3])", StringComparison.Ordinal)
                && script.Contains("return 1", StringComparison.Ordinal)),
            It.Is<RedisKey[]>(keys => keys.Length == 1 && keys[0].ToString() == lease.Key),
            It.Is<RedisValue[]>(values =>
                values.Length == 3
                && values[0].ToString() == lease.Token
                && values[1].ToString().StartsWith("delivered:graph-message-1:", StringComparison.Ordinal)
                && (long)values[2] == (long)TimeSpan.FromDays(30).TotalMilliseconds),
            CommandFlags.DemandMaster), Times.Once);
    }

    [Fact]
    public async Task AbandonLease_DeletesOnlyTheMatchingProcessingToken()
    {
        var (sut, database) = CreateSut();
        database.Setup(x => x.ScriptEvaluateAsync(
                It.IsAny<string>(),
                It.IsAny<RedisKey[]>(),
                It.IsAny<RedisValue[]>(),
                It.IsAny<CommandFlags>()))
            .ReturnsAsync(RedisResult.Create((RedisValue)1, ResultType.Integer));
        var lease = new TeamsAlertLease(
            TeamsAlertLeaseStatus.Acquired,
            "teams:alert-dedupe:test",
            "processing:abc123");

        await sut.AbandonLeaseAsync(lease);

        database.Verify(x => x.ScriptEvaluateAsync(
            It.Is<string>(script =>
                script.Contains("redis.call('get', KEYS[1]) == ARGV[1]", StringComparison.Ordinal)
                && script.Contains("redis.call('del', KEYS[1])", StringComparison.Ordinal)),
            It.Is<RedisKey[]>(keys => keys.Length == 1 && keys[0].ToString() == lease.Key),
            It.Is<RedisValue[]>(values => values.Length == 1 && values[0].ToString() == lease.Token),
            CommandFlags.DemandMaster), Times.Once);
    }

    private static (RedisTeamsAlertDeduplication Sut, Mock<IDatabase> Database) CreateSut()
    {
        var database = new Mock<IDatabase>();
        var multiplexer = new Mock<IConnectionMultiplexer>();
        multiplexer.Setup(x => x.GetDatabase(It.IsAny<int>(), It.IsAny<object>()))
            .Returns(database.Object);
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["TeamsEventBus:DedupeProcessingLeaseSeconds"] = "120",
            })
            .Build();
        return (
            new RedisTeamsAlertDeduplication(
                multiplexer.Object,
                configuration,
                NullLogger<RedisTeamsAlertDeduplication>.Instance),
            database);
    }
}
