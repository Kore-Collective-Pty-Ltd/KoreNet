using KoreNet.Connectivity.Core.Services;
using KoreNation.Genesis.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using SATOSHI.Settlement.Core.Services;
using StackExchange.Redis;

namespace KoreNation.Genesis.Module;

/// <summary>
/// DI registration for the KoreNation Genesis Module, S.A.T.O.S.H.I. Settlement Engine,
/// and KoreNet Connectivity Core.
///
/// Usage in Program.cs or Startup:
///   builder.Services.AddKoreNationGenesis();
/// </summary>
public static class KoreNationGenesisServiceExtensions
{
    public static IServiceCollection AddKoreNationGenesis(this IServiceCollection services)
    {
        // Genesis Orchestrator — scoped (uses EF Core via IKoreNationGenesisStore)
        services.AddScoped<IKoreNationGenesisStore, EfKoreNationGenesisStore>();
        services.AddScoped<IKoreNationGenesisOrchestrator, KoreNationGenesisOrchestrator>();

        // S.A.T.O.S.H.I. Settlement Engine — scoped (uses EF Core via ISatoshiSettlementStore)
        services.AddScoped<ISatoshiSettlementStore, EfSatoshiSettlementStore>();
        services.AddSingleton<ISatoshiSettlementLock>(sp => ResolveSettlementLock(sp));
        services.AddScoped<ISatoshiSettlementEngine, SatoshiSettlementEngine>();

        // KoreNet Node Registry — singleton
        services.AddSingleton<IKoreNetNodeRegistry, KoreNetNodeRegistry>();

        // KoreNet Session Manager — singleton
        services.AddSingleton<IKoreNetSessionManager, KoreNetSessionManager>();

        // KoreNet Corridor Map — singleton
        services.AddSingleton<IKoreNetCorridorMap, KoreNetCorridorMap>();

        return services;
    }

    private static ISatoshiSettlementLock ResolveSettlementLock(IServiceProvider sp)
    {
        var multiplexer = sp.GetService<IConnectionMultiplexer>();
        if (multiplexer is not null)
        {
            return new RedisSatoshiSettlementLock(
                multiplexer,
                sp.GetRequiredService<ILogger<RedisSatoshiSettlementLock>>());
        }

        var config = sp.GetService<IConfiguration>();
        var redisCs = config?.GetConnectionString("Redis")
            ?? config?["REDIS_CONNECTION_STRING"]
            ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("REDIS_CONNECTIONSTRING");

        if (!string.IsNullOrWhiteSpace(redisCs))
        {
            try
            {
                var connected = ConnectionMultiplexer.Connect(redisCs);
                return new RedisSatoshiSettlementLock(
                    connected,
                    sp.GetRequiredService<ILogger<RedisSatoshiSettlementLock>>());
            }
            catch (Exception ex)
            {
                sp.GetRequiredService<ILogger<RedisSatoshiSettlementLock>>()
                    .LogWarning(ex, "Redis unavailable for SATOSHI writer lock; using in-process lock.");
            }
        }

        return new InProcessSatoshiSettlementLock();
    }
}
