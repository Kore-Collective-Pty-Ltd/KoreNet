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
                    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
            }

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
