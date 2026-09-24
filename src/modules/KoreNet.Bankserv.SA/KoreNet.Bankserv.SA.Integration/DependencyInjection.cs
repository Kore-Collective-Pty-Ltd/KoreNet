using Azure.Messaging.ServiceBus;
using KoreNet.Bankserv.SA.Integration.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Bankserv.SA.Integration;

public static class DependencyInjection
{
    public static IServiceCollection AddBankservSaIntegration(
        this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("ServiceBus")
            ?? throw new InvalidOperationException("Missing ConnectionStrings:ServiceBus configuration.");

        services.AddSingleton(_ => new ServiceBusClient(connectionString));
        services.AddSingleton<IBankservEventPublisher, BankservServiceBusPublisher>();
        return services;
    }
}
