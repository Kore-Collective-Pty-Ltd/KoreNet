using BRYAN.Module.Services;
using Fabric.Data;

namespace BRYAN.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBryanServices(this IServiceCollection services, IConfiguration configuration)
    {
        // BRYAN persistence — all data access via the Fabric data layer (SQL Server).
        // Connection resolves via ConnectionStrings:FabricDb / FABRIC_DB_CONNECTION_STRING /
        // AZURE_SQL_CONNECTION_STRING inside AddFabricData (fail-closed if absent).
        services.AddFabricData(configuration);
        services.AddScoped<IRiskScoreStore, EfRiskScoreStore>();
        services.AddScoped<IRiskScoringEngine, RiskScoringEngine>();
        services.AddSingleton<IDecisionEngine, DecisionEngine>();
        services.AddSingleton<ISystemIntelligenceService, SystemIntelligenceService>();
        services.AddSingleton<IAiOrchestrationService, AiOrchestrationService>();
        return services;
    }
}
