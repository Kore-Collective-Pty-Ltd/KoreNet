using KoreOrchestrator.Module.Services.Implementations;
using Microsoft.Extensions.Logging.Abstractions;
using StackExchange.Redis;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class RedisConnectionSharingTests
{
    [Fact]
    public void IntegrationServicesShareOneMultiplexerThatSurvivesDisposeOfOne()
    {
        // Unreachable on purpose: AbortOnConnectFail=false still yields a multiplexer.
        const string connectionString = "127.0.0.1:1";
        var first = new Probe(connectionString);
        var second = new Probe(connectionString);

        Assert.Same(first.Redis, second.Redis);

        first.Dispose();
        var error = Record.Exception(() => second.Redis.GetDatabase().StringGet("probe"));
        Assert.IsNotType<ObjectDisposedException>(error);
    }

    private sealed class Probe : FabricIntegrationBase
    {
        public Probe(string redis)
            : base("probe", "http://127.0.0.1:1", string.Empty, redis, NullLogger.Instance)
        {
        }

        public IConnectionMultiplexer Redis => _redis;
    }
}
