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

        RejectLocalBackends(configuration, serviceName);

        var redisConnectionString = FirstUsable(
            configuration["SettlementTruth:Persistence:Redis"],
            configuration["Redis:ConnectionString"],
            configuration["ConnectionStrings:Redis"],
            Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("REDIS_CONNECTIONSTRING"));

        if (string.IsNullOrWhiteSpace(redisConnectionString))
        {
            throw new InvalidOperationException(
                $"{serviceName} uses runtime settlement-truth state and cannot run against in-memory storage in production. " +
                "Configure Azure-managed Redis via SettlementTruth:Persistence:Redis, Redis:ConnectionString, ConnectionStrings:Redis, or REDIS_CONNECTION_STRING.");
        }

        if (!IsAzureManagedRedis(redisConnectionString))
        {
            throw new InvalidOperationException(
                $"{serviceName} requires Azure-managed Redis in production. The configured Redis endpoint is not an Azure managed Redis host.");
        }
    }

    private static void RejectLocalBackends(IConfiguration configuration, string serviceName)
    {
        var candidates = new[]
        {
            configuration["SettlementTruth:Persistence:ConnectionString"],
            configuration["ConnectionStrings:SettlementTruth"],
            configuration["Redis:ConnectionString"],
            configuration["ConnectionStrings:Redis"],
            configuration["RabbitMQ:ConnectionString"],
            configuration["ConnectionStrings:RabbitMQ"],
            Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("REDIS_CONNECTIONSTRING"),
            Environment.GetEnvironmentVariable("RABBITMQ_CONNECTIONSTRING"),
            Environment.GetEnvironmentVariable("RABBITMQ_URL"),
            Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("KORENET_SQL_URL")
        };

        foreach (var candidate in candidates)
        {
            if (IsUnresolvedPlaceholder(candidate))
            {
                continue;
            }

            if (IsLocalBackend(candidate))
            {
                throw new InvalidOperationException(
                    $"{serviceName} cannot run with local Redis, Postgres, or RabbitMQ endpoints in production. Found local backend configuration: {candidate}");
            }
        }
    }

    // appsettings/envsubst-style placeholders ("${VAR}", "#{VAR}#") mean the value was
    // never substituted. They must not satisfy the production Redis requirement nor be
    // mistaken for a real backend endpoint — skip them like an absent value.
    private static bool IsUnresolvedPlaceholder(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return false;
        }

        var trimmed = value.Trim();
        return trimmed.StartsWith("${", StringComparison.Ordinal)
            || trimmed.StartsWith("#{", StringComparison.Ordinal);
    }

    private static string? FirstUsable(params string?[] candidates)
    {
        foreach (var candidate in candidates)
        {
            if (!string.IsNullOrWhiteSpace(candidate) && !IsUnresolvedPlaceholder(candidate))
            {
                return candidate;
            }
        }

        return null;
    }

    private static bool IsAzureManagedRedis(string connectionString)
    {
        return connectionString.Contains("redis.cache.windows.net", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("redisenterprise.cache.azure.net", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("redis.azure.net", StringComparison.OrdinalIgnoreCase);
    }

    private static bool IsLocalBackend(string? connectionString)
    {
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            return false;
        }

        return connectionString.Contains("localhost", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("127.0.0.1", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("::1", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("host.docker.internal", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("korenet-fabric-data", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("host=fabric-data", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("server=fabric-data", StringComparison.OrdinalIgnoreCase) ||
               connectionString.Contains("rabbitmq", StringComparison.OrdinalIgnoreCase);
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
