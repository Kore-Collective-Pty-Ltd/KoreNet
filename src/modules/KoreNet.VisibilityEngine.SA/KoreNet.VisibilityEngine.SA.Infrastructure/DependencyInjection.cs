using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Infrastructure.PasaRail;
using KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;
using KoreNet.VisibilityEngine.SA.Infrastructure.Repositories;
using KoreNet.Persistence.SqlServer.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.VisibilityEngine.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddVisibilityEngineSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetSqlServer<VisibilityEngineDbContext>(configuration);

        services.AddScoped<IVisibilityTransitionErrorRepository, VisibilityTransitionErrorRepository>();
        services.AddScoped<IApoVisibilityRepository, ApoVisibilityRepository>();
        services.AddScoped<IPasaNodeDeskCrossingRepository, PasaNodeDeskCrossingRepository>();

        services.AddHttpClient("pasa-nodedesk").ConfigureHttpClient(c =>
            c.Timeout = TimeSpan.FromSeconds(15));
        services.AddScoped<IPasaNodeDeskClient, PasaNodeDeskClient>();

        return services;
    }
}
