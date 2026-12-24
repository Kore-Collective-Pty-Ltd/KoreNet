using KoreNet.Cases.Core.Interfaces;
using KoreNet.Cases.Infrastructure.Persistence;
using KoreNet.Cases.Infrastructure.Repositories;
using KoreNet.Persistence.SqlServer.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Cases.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddCasesInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetSqlServer<CasesDbContext>(configuration);
        services.AddScoped<ICaseRepository, CaseRepository>();
        services.AddScoped<ICaseEventRepository, CaseEventRepository>();
        services.AddScoped<IEvidenceExportRepository, EvidenceExportRepository>();
        return services;
    }
}
