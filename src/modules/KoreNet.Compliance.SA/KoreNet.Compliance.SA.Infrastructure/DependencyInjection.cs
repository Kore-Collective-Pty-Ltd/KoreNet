using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Infrastructure.Persistence;
using KoreNet.Compliance.SA.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Compliance.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddComplianceSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<ComplianceDbContext>(configuration);
        services.AddScoped<IComplianceFlagRepository, ComplianceFlagRepository>();
        services.AddScoped<IComplianceBasisRepository, ComplianceBasisRepository>();
        return services;
    }
}
