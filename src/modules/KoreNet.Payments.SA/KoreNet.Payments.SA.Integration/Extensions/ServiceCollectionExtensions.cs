using KoreNet.Payments.SA.Core.Interfaces;
using KoreNet.Payments.SA.Infrastructure.Outbox;
using KoreNet.Payments.SA.Integration.Bankserv;
using KoreNet.Payments.SA.Integration.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Http.Resilience;

namespace KoreNet.Payments.SA.Integration.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddPaymentsSAIntegration(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        services.AddHttpClient<IBankservAdapter, BankservHttpAdapter>(client =>
        {
            var baseUrl = configuration["Bankserv:BaseUrl"] ?? "https://api.bankserv.co.za";
            client.BaseAddress = new Uri(baseUrl);
            client.Timeout = Timeout.InfiniteTimeSpan;
        })
        .AddStandardResilienceHandler();

        services.AddSingleton<IOutboxMessagePublisher, PaymentsServiceBusPublisher>();

        var serviceBusConnection = configuration.GetConnectionString("ServiceBus")
            ?? configuration["Messaging:ServiceBus:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

        if (!string.IsNullOrEmpty(serviceBusConnection))
        {
            services.AddHostedService<PaymentsServiceBusConsumer>();
        }

        return services;
    }
}
