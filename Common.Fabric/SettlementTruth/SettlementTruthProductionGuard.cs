using System;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.SettlementTruth;

internal static class SettlementTruthProductionGuard
{
    public static void EnsurePersistentStoreConfigured(IConfiguration configuration, string serviceName)
    {
        if (!IsProduction(configuration))
        {
            return;
        }

        var hasPersistentStore =
            !string.IsNullOrWhiteSpace(configuration["SettlementTruth:Persistence:ConnectionString"]) ||
            !string.IsNullOrWhiteSpace(configuration["ConnectionStrings:SettlementTruth"]) ||
            !string.IsNullOrWhiteSpace(configuration["SettlementTruth:Persistence:Redis"]) ||
            !string.IsNullOrWhiteSpace(configuration["Redis:ConnectionString"]) ||
            !string.IsNullOrWhiteSpace(configuration["ConnectionStrings:Redis"]);

        if (!hasPersistentStore)
        {
            throw new InvalidOperationException(
                $"{serviceName} uses runtime settlement-truth state and cannot run against in-memory storage in production. " +
                "Configure SettlementTruth persistence via ConnectionStrings:SettlementTruth, SettlementTruth:Persistence:ConnectionString, " +
                "SettlementTruth:Persistence:Redis, Redis:ConnectionString, or ConnectionStrings:Redis.");
        }
    }

    private static bool IsProduction(IConfiguration configuration)
    {
        var environment =
            Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ??
            Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") ??
            configuration["ASPNETCORE_ENVIRONMENT"] ??
            configuration["DOTNET_ENVIRONMENT"] ??
            configuration["Environment"] ??
            string.Empty;

        return environment.Equals("Production", StringComparison.OrdinalIgnoreCase);
    }
}