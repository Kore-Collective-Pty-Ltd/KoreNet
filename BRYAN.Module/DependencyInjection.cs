using BRYAN.Module.Data;
using BRYAN.Module.Services;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

namespace BRYAN.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBryanServices(this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString =
            configuration.GetConnectionString("BryanDb")
            ?? Environment.GetEnvironmentVariable("BRYAN_DB_CONNECTION_STRING")
            ?? configuration.GetConnectionString("FabricDb")
            ?? KoreDb.ResolveConnectionString(configuration, "FabricSqlDb")
            ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "BRYAN DB connection string required. Set ConnectionStrings:BryanDb or FABRIC_DB_CONNECTION_STRING.");

        services.AddDbContext<BryanDbContext>(options => options.UseKoreDb(connectionString, configuration));
        services.AddScoped<IRiskScoreStore, EfRiskScoreStore>();
        services.AddScoped<IRiskScoringEngine, RiskScoringEngine>();
        services.AddSingleton<IDecisionEngine, DecisionEngine>();
        services.AddSingleton<ISystemIntelligenceService, SystemIntelligenceService>();
        services.AddSingleton<IAiOrchestrationService, AiOrchestrationService>();
        return services;
    }
}
