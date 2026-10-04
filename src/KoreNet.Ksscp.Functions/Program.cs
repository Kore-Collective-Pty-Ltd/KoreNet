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
    .ConfigureServices(services =>
    {
        // Event sink: Service Bus when the connection is provisioned, otherwise
        // the in-memory sink (dev/local). Every decision still emits.
        services.AddSingleton<IKsscpEventSink>(sp =>
        {
            var conn = Environment.GetEnvironmentVariable("KSSCP_EVENTS_BUS_CONNECTION");
            var topic = Environment.GetEnvironmentVariable("KSSCP_EVENTS_TOPIC") ?? "ksscp-events";
            if (!string.IsNullOrWhiteSpace(conn))
            {
                var sender = new ServiceBusClient(conn).CreateSender(topic);
                return new ServiceBusKsscpEventSink(new AzureServiceBusSender(sender));
            }
            return new InMemoryKsscpEventSink();
        });

        // Registry persistence: memory | jsonfile | postgres | cosmos.
        IKsscpRegistryFactory factory =
            (Environment.GetEnvironmentVariable("KSSCP_REGISTRY_STORE") ?? "memory")
            .ToLowerInvariant() switch
            {
                "postgres" => new PostgresKsscpRegistryFactory(
                    Environment.GetEnvironmentVariable("KSSCP_PG_CONNECTION")
                        ?? throw new InvalidOperationException(
                            "KSSCP_REGISTRY_STORE=postgres requires KSSCP_PG_CONNECTION")),
                "cosmos" => new CosmosKsscpRegistryFactory(
                    new Microsoft.Azure.Cosmos.CosmosClient(
                        Environment.GetEnvironmentVariable("KSSCP_COSMOS_CONNECTION")
                            ?? throw new InvalidOperationException(
                                "KSSCP_REGISTRY_STORE=cosmos requires KSSCP_COSMOS_CONNECTION")),
                    Environment.GetEnvironmentVariable("KSSCP_COSMOS_DATABASE") ?? "ksscp",
                    Environment.GetEnvironmentVariable("KSSCP_COSMOS_CONTAINER") ?? "ksscp_registry"),
                "jsonfile" => new JsonFileKsscpRegistryFactory(
                    Environment.GetEnvironmentVariable("KSSCP_REGISTRY_PATH")
                        ?? Path.Combine(Path.GetTempPath(), "ksscp-registry")),
                _ => new InMemoryKsscpRegistryFactory()
            };
        services.AddKoreNetKsscp(factory);
    })
    .Build();

host.Run();
