using LIFE.Orchestrator.Models;
using LIFE.Orchestrator.Services;
using System.Collections.Concurrent;

namespace LIFE.Orchestrator;

public static class DependencyInjection
{
    public static IServiceCollection AddLifeOrchestratorServices(this IServiceCollection services)
    {
        services.AddHttpClient("LifeLane", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(120);
        });

        // Shared in-memory stores — singletons shared by both services
        var resultStore = new ConcurrentDictionary<string, LaneRoutingResult>();
        var laneCounters = new ConcurrentDictionary<string, long[]>();

        services.AddSingleton(resultStore);
        services.AddSingleton(laneCounters);

        services.AddSingleton<ILaneStepInvoker, LaneStepInvoker>();

        services.AddSingleton<ILaneRouter>(sp =>
            new LaneRouter(
                sp.GetRequiredService<ILogger<LaneRouter>>(),
                sp.GetRequiredService<ILaneStepInvoker>(),
                resultStore,
                laneCounters));

        services.AddSingleton<ILaneOrchestrator>(sp =>
            new LaneOrchestrator(resultStore, laneCounters));

        return services;
    }
}
