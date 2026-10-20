using System;
using System.Linq;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using KoreNet.Common.Persistence;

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
        public static string? ResolveFabricDbConnectionString(IConfiguration cfg, string? provider)
        {
            var fabricDbCs = cfg.GetConnectionString("FabricDb");
            var fabricDbValid = !IsPlaceholder(fabricDbCs) ? fabricDbCs : null;

            return Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                   ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                   ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
                   ?? (IsNonSqlShaped(fabricDbValid) ? null : fabricDbValid);
        }

        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {
            var fabricDbCs = ResolveFabricDbConnectionString(cfg, KoreDb.Provider(cfg));

            services.AddDbContext<FabricDbContext>((sp, o) =>
            {
                o.UseSqlServer(fabricDbCs ?? throw new InvalidOperationException(
                    "[DB-CONNECTION] FabricDb SQL Server connection string not found. " +
                    "Set ConnectionStrings:FabricDb / KORENET_SQL_CONNECTION_STRING."));
                o.ReplaceService<Microsoft.EntityFrameworkCore.Infrastructure.IModelCacheKeyFactory, FabricModelCacheKeyFactory>();
                o.ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
                // ISaveChangesInterceptor registrations (e.g. OmegaFinalVaultMirrorInterceptor
                // Stage C dual-write) attach here without Fabric.Data needing the dependency.
                var interceptors = sp.GetServices<Microsoft.EntityFrameworkCore.Diagnostics.ISaveChangesInterceptor>();
                foreach (var icpt in interceptors)
                    o.AddInterceptors(icpt);
            });

            // NOTE: Repository, service, and settlement authority registrations are handled by
            // the consuming application (e.g. KoreNet.API DependencyInjection) to avoid
            // circular assembly dependencies. Fabric.Data only compiles the Data layer and
            // Entities; Repositories and Services are compiled separately.

            return services;
        }
    }
}
