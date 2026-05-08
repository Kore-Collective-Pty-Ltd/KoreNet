using KoreNet.Connectivity.Core.Services;
using KoreNation.Genesis.Module.Services;
using Microsoft.Extensions.DependencyInjection;
using SATOSHI.Settlement.Core.Services;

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
        services.AddScoped<ISatoshiSettlementEngine, SatoshiSettlementEngine>();

        // KoreNet Node Registry — singleton
        services.AddSingleton<IKoreNetNodeRegistry, KoreNetNodeRegistry>();

        // KoreNet Session Manager — singleton
        services.AddSingleton<IKoreNetSessionManager, KoreNetSessionManager>();

        // KoreNet Corridor Map — singleton
        services.AddSingleton<IKoreNetCorridorMap, KoreNetCorridorMap>();

        return services;
    }
}
