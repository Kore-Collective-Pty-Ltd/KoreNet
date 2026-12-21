using KoreNet.Bankserv.SA.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Bankserv.SA.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddBankservSaApplication(this IServiceCollection services)
    {
        services.AddScoped<IBankservIngestService, BankservIngestService>();
        return services;
    }
}
