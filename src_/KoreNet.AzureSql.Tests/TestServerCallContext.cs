using Grpc.Core;

namespace KoreNet.AzureSql.Tests;

/// <summary>Minimal <see cref="ServerCallContext"/> so RPCs can be invoked directly.</summary>
internal sealed class TestServerCallContext : ServerCallContext
{
    private TestServerCallContext()
    {
    }

    public static ServerCallContext Create() => new TestServerCallContext();

    protected override string MethodCore => "test";
    protected override string HostCore => "localhost";
    protected override string PeerCore => "test";
    protected override DateTime DeadlineCore => DateTime.UtcNow.AddMinutes(1);
    protected override Metadata RequestHeadersCore { get; } = [];
    protected override CancellationToken CancellationTokenCore => CancellationToken.None;
    protected override Metadata ResponseTrailersCore { get; } = [];
    protected override Status StatusCore { get; set; }
    protected override WriteOptions? WriteOptionsCore { get; set; }
    // Unauthenticated: a null identity property name is what Grpc.Core uses when
    // no peer identity was established.
    protected override AuthContext AuthContextCore { get; } =
        new(null, new Dictionary<string, List<AuthProperty>>());

    protected override ContextPropagationToken CreatePropagationTokenCore(ContextPropagationOptions? options)
        => throw new NotSupportedException();

    protected override Task WriteResponseHeadersAsyncCore(Metadata responseHeaders)
        => Task.CompletedTask;
}
