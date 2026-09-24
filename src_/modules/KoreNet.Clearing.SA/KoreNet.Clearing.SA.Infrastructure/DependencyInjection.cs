using KoreNet.Clearing.SA.Core.Interfaces;
using KoreNet.Clearing.SA.Infrastructure.Persistence;
using KoreNet.Clearing.SA.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Clearing.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddClearingSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<ClearingDbContext>(configuration);
        services.AddScoped<IClearingReconciliationRepository, ClearingReconciliationRepository>();
        services.AddScoped<IMismatchCaseRepository, MismatchCaseRepository>();
        return services;
    }
}
