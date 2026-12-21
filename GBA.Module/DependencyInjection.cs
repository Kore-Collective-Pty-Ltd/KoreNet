using GBA.Module.Abstractions;
using GBA.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace GBA.Module;

public static class DependencyInjection
{
    /// <summary>
    /// Registers the GBA read plane. Rail adapters come from
    /// AddMessagingRailAdapters, which registers only configured rails.
    /// </summary>
    public static IServiceCollection AddGba(this IServiceCollection services)
    {
        services.AddScoped<IGbaOrchestrator, GbaOrchestratorService>();
        return services;
    }
}
