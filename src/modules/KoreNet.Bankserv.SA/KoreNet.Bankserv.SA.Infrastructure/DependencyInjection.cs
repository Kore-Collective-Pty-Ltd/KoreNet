using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Infrastructure.Persistence;
using KoreNet.Bankserv.SA.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Bankserv.SA.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddBankservSaInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<BankservDbContext>(configuration);
        services.AddScoped<IBankservFileRepository, BankservFileRepository>();
        services.AddScoped<IBankservBatchRepository, BankservBatchRepository>();
        services.AddScoped<IBankservItemRepository, BankservItemRepository>();
        services.AddScoped<IBankservReturnRepository, BankservReturnRepository>();
        services.AddScoped<IBankservSettlementRepository, BankservSettlementRepository>();
        return services;
    }
}
