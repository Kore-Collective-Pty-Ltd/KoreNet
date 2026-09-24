using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Channel.SA.Infrastructure.Persistence;
using KoreNet.Channel.SA.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Channel.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddChannelSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<ChannelDbContext>(configuration);
        services.AddScoped<IChannelSyncLogRepository, ChannelSyncLogRepository>();
        services.AddScoped<IBalanceSnapshotRepository, BalanceSnapshotRepository>();
        return services;
    }
}
