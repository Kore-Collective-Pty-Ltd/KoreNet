using System.Reflection;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using CoreBankingAdapters.Core;
using CoreBankingAdapters.Core.Adapters;

namespace CoreBankingAdapters.Infrastructure;

/// <summary>
/// DI extension to register the AdapterRegistry and bulk-load all ICoreAdapter
/// implementations via reflection.
/// </summary>
public static class AdapterRegistryExtensions
{
    public static IServiceCollection AddAdapterRegistry(this IServiceCollection services)
    {
        // Register the registry itself as a singleton
        services.AddSingleton<AdapterRegistry>();

        // Discover all ICoreAdapter implementations via reflection on the Core assembly
        var adapterAssembly = typeof(FlexcubeAdapter).Assembly;
        var adapterTypes = adapterAssembly
            .GetTypes()
            .Where(t => t.IsClass && !t.IsAbstract && typeof(ICoreAdapter).IsAssignableFrom(t))
            .ToList();

        foreach (var type in adapterTypes)
            services.AddSingleton(typeof(ICoreAdapter), type);

        // Hosted startup worker populates the registry from DI-resolved adapters
        services.AddHostedService<AdapterRegistryStartup>();

        return services;
    }
}

internal sealed class AdapterRegistryStartup : IHostedService
{
    private readonly AdapterRegistry _registry;
    private readonly IEnumerable<ICoreAdapter> _adapters;
    private readonly ILogger<AdapterRegistryStartup> _logger;

    public AdapterRegistryStartup(
        AdapterRegistry registry,
        IEnumerable<ICoreAdapter> adapters,
        ILogger<AdapterRegistryStartup> logger)
    {
        _registry = registry;
        _adapters = adapters;
        _logger = logger;
    }

    public Task StartAsync(CancellationToken cancellationToken)
    {
        foreach (var adapter in _adapters)
            _registry.Register(adapter);

        _logger.LogInformation(
            "AdapterRegistry initialized — {Total} registered, {Configured} configured.",
            _registry.Count, _registry.ConfiguredCount);

        return Task.CompletedTask;
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
