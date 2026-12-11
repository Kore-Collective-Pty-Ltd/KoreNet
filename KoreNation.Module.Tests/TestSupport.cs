using Common.Fabric.Audit;
using Common.Fabric.Services;
using Grpc.Core;
using KoreNation.Module.Services;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;

namespace KoreNation.Module.Tests;

internal sealed class ManualClock(DateTimeOffset start) : TimeProvider
{
    private DateTimeOffset _now = start;
    public override DateTimeOffset GetUtcNow() => _now;
    public void Advance(TimeSpan by) => _now = _now.Add(by);
}

/// <summary>Single-process lock used only by tests in place of the Redis lease.</summary>
internal sealed class InProcessRegistryLock : IRegistryLock
{
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, SemaphoreSlim> _locks = new();
    public int Acquisitions;

    public async Task<IAsyncDisposable> AcquireAsync(string resource, CancellationToken ct = default)
    {
        var gate = _locks.GetOrAdd(resource, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        Interlocked.Increment(ref Acquisitions);
        return new Release(gate);
    }

    private sealed class Release(SemaphoreSlim gate) : IAsyncDisposable
    {
        public ValueTask DisposeAsync() { gate.Release(); return ValueTask.CompletedTask; }
    }
}

internal sealed class TestServerCallContext : ServerCallContext
{
    protected override string MethodCore => "test";
    protected override string HostCore => "localhost";
    protected override string PeerCore => "ipv4:127.0.0.1:0";
    protected override DateTime DeadlineCore => DateTime.MaxValue;
    protected override Metadata RequestHeadersCore { get; } = new();
    protected override CancellationToken CancellationTokenCore => CancellationToken.None;
    protected override Metadata ResponseTrailersCore { get; } = new();
    protected override Status StatusCore { get; set; }
    protected override WriteOptions? WriteOptionsCore { get; set; }
    protected override AuthContext AuthContextCore { get; } = new(null, new Dictionary<string, List<AuthProperty>>());
    protected override ContextPropagationToken CreatePropagationTokenCore(ContextPropagationOptions? options) => throw new NotSupportedException();
    protected override Task WriteResponseHeadersAsyncCore(Metadata responseHeaders) => Task.CompletedTask;
}

internal sealed class GrpcHarness
{
    public const string SigningKey = "korenation-test-signing-key-0123456789abcdef";

    public ManualClock Clock { get; } = new(new DateTimeOffset(2026, 12, 7, 10, 0, 0, TimeSpan.Zero));
    public IDistributedCache Cache { get; } = new MemoryDistributedCache(Options.Create(new MemoryDistributedCacheOptions()));
    public InProcessRegistryLock Lock { get; } = new();
    public Mock<IAuditTrail> Audit { get; } = new();
    public RegistryStore Registry { get; }
    public ServerCallContext Context { get; } = new TestServerCallContext();

    public GrpcHarness()
    {
        Registry = new RegistryStore(Cache, Lock);
    }

    public KoreNationGrpcService CreateService(bool withSigningKey = true)
    {
        var settings = new Dictionary<string, string?>
        {
            ["JWT:Issuer"] = "korenet.cloud",
            ["JWT:Audience"] = "api.korenet.cloud",
            ["JWT:ExpirationMinutes"] = "60"
        };
        if (withSigningKey)
            settings["JWT:SecretKey"] = SigningKey;
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(settings).Build();

        return new KoreNationGrpcService(
            Mock.Of<IKoreNationService>(),
            NullLogger<KoreNationGrpcService>.Instance,
            Audit.Object,
            new KoreIdService(),
            configuration,
            new ServiceCollection().BuildServiceProvider(),
            Registry,
            Clock);
    }
}
