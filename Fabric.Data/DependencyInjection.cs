using System;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;

namespace Fabric.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {
            var fabricDbCs = cfg.GetConnectionString("FabricDb");
            if (string.IsNullOrWhiteSpace(fabricDbCs) || fabricDbCs.StartsWith("${") || fabricDbCs.StartsWith("#{"))
            {
                fabricDbCs = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
            }

            services.AddDbContext<FabricDbContext>((sp, o) =>
            {
                o.UseNpgsql(fabricDbCs ?? throw new InvalidOperationException(
                    "[DB-CONNECTION] FabricDb connection string not found. " +
                    "Set ConnectionStrings:FabricDb in appsettings, or FABRIC_DB_CONNECTION_STRING env var. " +
                    "Format: Host=<server>;Database=<db>;Username=<user>;Password=<pass>;SSL Mode=Require"))
                .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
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
