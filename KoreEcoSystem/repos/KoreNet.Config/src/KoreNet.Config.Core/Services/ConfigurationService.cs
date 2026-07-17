using KoreNet.Config.Core.Models;

namespace KoreNet.Config.Core.Services;

/// <summary>Centralized configuration resolution with environment-aware fallback.</summary>
public sealed class ConfigurationService
{
    private readonly Dictionary<string, ServiceConfiguration> _configs = new(StringComparer.OrdinalIgnoreCase);

    public void Register(ServiceConfiguration config)
    {
        ArgumentNullException.ThrowIfNull(config);
        _configs[$"{config.ServiceName}:{config.Environment}"] = config;
    }

    public ServiceConfiguration? Resolve(string serviceName, string environment)
    {
        // Try exact match first
        if (_configs.TryGetValue($"{serviceName}:{environment}", out var config))
            return config;
        // Fall back to default environment
        if (_configs.TryGetValue($"{serviceName}:Default", out var fallback))
            return fallback;
        return null;
    }

    public IReadOnlyList<ServiceConfiguration> GetAll() => _configs.Values.ToList();

    public EndpointConfiguration? GetEndpoint(string serviceName, string environment, string endpointName)
    {
        var config = Resolve(serviceName, environment);
        return config?.DependencyEndpoints.FirstOrDefault(e =>
            string.Equals(e.Name, endpointName, StringComparison.OrdinalIgnoreCase));
    }
}
