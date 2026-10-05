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

        // Npgsql-style strings use keywords SqlClient rejects ('Host', 'Username',
        // 'Port'). A FabricDb value shaped that way must never reach UseSqlServer.
        private static bool IsPostgresShaped(string? cs) =>
            !string.IsNullOrWhiteSpace(cs) &&
            cs.Split(';').Any(p =>
            {
                var k = p.TrimStart();
                return k.StartsWith("Host=", StringComparison.OrdinalIgnoreCase)
                    || k.StartsWith("Username=", StringComparison.OrdinalIgnoreCase);
            });

        /// <summary>
        /// Resolves the FabricDb connection string for the active provider.
        /// Under SqlServer, SQL-format keys win; ConnectionStrings:FabricDb is used
        /// only when it is not Npgsql-shaped. Under Postgres the inverse applies.
        /// </summary>
        public static string? ResolveFabricDbConnectionString(IConfiguration cfg, string? provider)
        {
            var fabricDbCs = cfg.GetConnectionString("FabricDb");
            var fabricDbValid = !IsPlaceholder(fabricDbCs) ? fabricDbCs : null;

            if (IsSqlServer(provider))
            {
                return Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                       ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                       ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
                       ?? (IsPostgresShaped(fabricDbValid) ? null : fabricDbValid);
            }

            return !IsPlaceholder(fabricDbCs)
                ? fabricDbCs
                : Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                  ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                  ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
        }

        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {
            var provider = cfg["FabricDb:Provider"]
                           ?? Environment.GetEnvironmentVariable("FABRIC_DB_PROVIDER")
                           ?? "postgres";

            var fabricDbCs = ResolveFabricDbConnectionString(cfg, provider);

            services.AddDbContext<FabricDbContext>((sp, o) =>
            {
                if (IsSqlServer(provider))
                {
                    o.UseSqlServer(fabricDbCs ?? throw new InvalidOperationException(
                        "[DB-CONNECTION] FabricDb SQL Server connection string not found. " +
                        "Set ConnectionStrings:FabricDb / KORENET_SQL_CONNECTION_STRING, " +
                        "or unset FabricDb:Provider."));
                }
                else
                {
                    o.UseKoreDb(fabricDbCs ?? throw new InvalidOperationException(
                        "[DB-CONNECTION] FabricDb connection string not found. " +
                        "Set ConnectionStrings:FabricDb in appsettings, or FABRIC_DB_CONNECTION_STRING env var. " +
                        "Format: Host=<server>;Database=<db>;Username=<user>;Password=<pass>;SSL Mode=Require"), cfg);
                }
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
