using Azure.Messaging.ServiceBus;
using KoreNet.Ksscp;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Persistence;
using KoreNet.Ksscp.Transports;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

// KSSCP Functions host — the platform binding for the sovereign control plane.
// Registry store and event sink are environment-selected; a host that cannot
// resolve its configured store fails at startup rather than running ungoverned.

var host = new HostBuilder()
    .ConfigureFunctionsWorkerDefaults()
    .ConfigureServices((context, services) =>
    {
        var development = context.HostingEnvironment.IsDevelopment();
        var connection = Environment.GetEnvironmentVariable("KSSCP_EVENTS_BUS_CONNECTION");
        var topic = Environment.GetEnvironmentVariable("KSSCP_EVENTS_TOPIC") ?? "ksscp-events";
        if (string.IsNullOrWhiteSpace(topic))
            throw new InvalidOperationException("KSSCP event delivery requires an explicit nonempty topic.");
        if (string.IsNullOrWhiteSpace(connection))
        {
            if (!development)
                throw new InvalidOperationException("KSSCP production requires Service Bus event delivery; no in-memory event fallback is permitted.");
            services.AddSingleton<IKsscpEventSink, InMemoryKsscpEventSink>();
        }
        else
        {
            services.AddSingleton(_ => new ServiceBusClient(connection));
            services.AddSingleton<IKsscpEventSink>(provider => new ServiceBusKsscpEventSink(
                new AzureServiceBusSender(provider.GetRequiredService<ServiceBusClient>().CreateSender(topic))));
        }

        var factory = KsscpRegistryStoreConfiguration.Create(Environment.GetEnvironmentVariable, development);
        services.AddKoreNetKsscp(factory);
    })
    .Build();

host.Run();
