namespace KoreNet.Config.Core.Models;

/// <summary>Service-level configuration for any KORS microservice.</summary>
public sealed record ServiceConfiguration
{
    public required string ServiceName { get; init; }
    public required string Environment { get; init; }
    public required string Version { get; init; }
    public IReadOnlyDictionary<string, string> Settings { get; init; } = new Dictionary<string, string>();
    public IReadOnlyList<EndpointConfiguration> DependencyEndpoints { get; init; } = Array.Empty<EndpointConfiguration>();
    public DateTimeOffset LoadedAt { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record EndpointConfiguration
{
    public required string Name { get; init; }
    public required string Url { get; init; }
    public int TimeoutMs { get; init; } = 30000;
    public int RetryCount { get; init; } = 3;
    public bool Required { get; init; } = true;
}
