using System;
using System.Linq;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;

namespace Fabric.Data
{
    public static class DependencyInjection
    {
        public static bool IsSqlServer(string? provider) =>
            string.Equals(provider, "sqlserver", StringComparison.OrdinalIgnoreCase)
            || string.Equals(provider, "mssql", StringComparison.OrdinalIgnoreCase)
            || string.Equals(provider, "azuresql", StringComparison.OrdinalIgnoreCase);

        private static bool IsPlaceholder(string? cs) =>
            string.IsNullOrWhiteSpace(cs) || cs.StartsWith("${") || cs.StartsWith("#{");

        // Legacy non-SQL strings use keywords SqlClient rejects ('Host', 'Username',
        // 'Port'). A FabricDb value shaped that way must never reach UseSqlServer.
        private static bool IsNonSqlShaped(string? cs) =>
            !string.IsNullOrWhiteSpace(cs) &&
            cs.Split(';').Any(p =>
            {
                var k = p.TrimStart();
                return k.StartsWith("Host=", StringComparison.OrdinalIgnoreCase)
                    || k.StartsWith("Username=", StringComparison.OrdinalIgnoreCase);
            });

        /// <summary>
        /// Resolves the FabricDb connection string for SQL Server.
        /// SQL-format keys win; ConnectionStrings:FabricDb is used
        /// only when it is SqlClient-shaped.
        /// </summary>
        public static string? ResolveFabricDbConnectionString(IConfiguration cfg, string? provider = "sqlserver")
        {
            // SQL Server consumers must prefer the dedicated FabricSqlDb key so that
            // ConnectionStrings:FabricDb can carry the managed-PostgreSQL string
            // required by the Sentinel anomaly-repository production check.
            if (IsSqlServer(provider))
            {
                var fabricSqlCs = cfg.GetConnectionString("FabricSqlDb");
                if (!IsPlaceholder(fabricSqlCs))
                {
                    return ApplySqlPoolCap(fabricSqlCs);
                }
            }
            var fabricDbCs = cfg.GetConnectionString("FabricDb");
            var fabricDbValid = !IsPlaceholder(fabricDbCs) ? fabricDbCs : null;
            if (fabricDbValid == null)
            {
                fabricDbValid = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
            }

            return ApplySqlPoolCap(
                Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
                ?? (IsNonSqlShaped(fabricDbValid) ? null : fabricDbValid));
        }

        // Mirrors KoreNet.Common.Persistence.KoreDb.ApplySqlPoolCap — Fabric.Data
        // does not reference KoreNet.Common. Fleet-wide SqlClient pool ceiling;
        // override via KORENET_SQL_MAX_POOL_SIZE (0 or >=100 disables).
        private static string? ApplySqlPoolCap(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString)) return connectionString;
            if (connectionString.IndexOf("Max Pool Size", StringComparison.OrdinalIgnoreCase) >= 0
                || connectionString.IndexOf("Pooling=", StringComparison.OrdinalIgnoreCase) >= 0
                || connectionString.IndexOf("Driver=", StringComparison.OrdinalIgnoreCase) >= 0
                || (connectionString.IndexOf("Host=", StringComparison.OrdinalIgnoreCase) >= 0
                    && connectionString.IndexOf("Server=", StringComparison.OrdinalIgnoreCase) < 0))
            {
                return connectionString;
            }

            var raw = Environment.GetEnvironmentVariable("KORENET_SQL_MAX_POOL_SIZE") ?? "50";
            if (!int.TryParse(raw, out var cap) || cap <= 0 || cap >= 100) return connectionString;
            return connectionString.TrimEnd(';') + $";Max Pool Size={cap}";
        }

        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {
            var fabricDbCs = ResolveFabricDbConnectionString(cfg, provider: null);

            services.AddDbContext<FabricDbContext>(o =>
                o.UseSqlServer(fabricDbCs ?? throw new InvalidOperationException(
                    "[DB-CONNECTION] FabricDb connection string not found. " +
                    "Set ConnectionStrings:FabricDb in appsettings, or FABRIC_DB_CONNECTION_STRING / AZURE_SQL_CONNECTION_STRING env var. " +
                    "Format: Server=<server>;Database=<db>;User Id=<user>;Password=<pass>;Encrypt=True"))
                .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning)));

            // NOTE: Repository, service, and settlement authority registrations are handled by
            // the consuming application (e.g. KoreNet.API DependencyInjection) to avoid
            // circular assembly dependencies. Fabric.Data only compiles the Data layer and
            // Entities; Repositories and Services are compiled separately.

            return services;
        }
    }
}
