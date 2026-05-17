using BRYAN.Module.Services;

namespace BRYAN.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBryanServices(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IRiskScoringEngine, RiskScoringEngine>();
        services.AddSingleton<IDecisionEngine, DecisionEngine>();
        services.AddSingleton<ISystemIntelligenceService, SystemIntelligenceService>();
        services.AddSingleton<IAiOrchestrationService, AiOrchestrationService>();
        return services;
    }
}
