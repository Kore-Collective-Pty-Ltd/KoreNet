using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Infrastructure.Persistence;
using KoreNet.GLControl.SA.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.GLControl.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddGLControlSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<GLControlDbContext>(configuration);
        services.AddScoped<IGlSuspenseRepository, GlSuspenseRepository>();
        services.AddScoped<IGlBalanceRunRepository, GlBalanceRunRepository>();
        return services;
    }
}
