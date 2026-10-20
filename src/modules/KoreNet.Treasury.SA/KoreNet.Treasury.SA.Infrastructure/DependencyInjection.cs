using KoreNet.Treasury.SA.Application.Services;
using KoreNet.Treasury.SA.Core.Interfaces;
using KoreNet.Treasury.SA.Infrastructure.Persistence;
using KoreNet.Treasury.SA.Infrastructure.Repositories;
using KoreNet.Persistence.SqlServer.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Treasury.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddTreasurySaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetSqlServer<TreasuryDbContext>(configuration);
        services.AddScoped<ILiquidityStateRepository, LiquidityStateRepository>();
        services.AddScoped<IPrefundingEventRepository, PrefundingEventRepository>();
        services.AddScoped<InfinityFundTreasuryService>();
        return services;
    }
}
