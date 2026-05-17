using LIFE.Orchestrator.Models;
using LIFE.Orchestrator.Services;
using System.Collections.Concurrent;

namespace LIFE.Orchestrator;

public static class DependencyInjection
{
    public static IServiceCollection AddLifeOrchestratorServices(this IServiceCollection services)
    {
        // Shared in-memory stores — singletons shared by both services
        var resultStore = new ConcurrentDictionary<string, LaneRoutingResult>();
        var laneCounters = new ConcurrentDictionary<string, long[]>();

        services.AddSingleton(resultStore);
        services.AddSingleton(laneCounters);

        services.AddSingleton<ILaneRouter>(sp =>
            new LaneRouter(sp.GetRequiredService<ILogger<LaneRouter>>(), resultStore, laneCounters));

        services.AddSingleton<ILaneOrchestrator>(sp =>
            new LaneOrchestrator(resultStore, laneCounters));

        return services;
    }
}
