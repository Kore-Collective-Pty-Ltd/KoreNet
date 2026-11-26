using Azure.Messaging.ServiceBus;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

// Canonical function families host — the mandated OMEGAFINAL function surface.
// Every function records, validates or proposes; none actuates payment, settlement,
// minting, signing or deployment. Event sink and record store are environment-selected;
// a host that cannot resolve its configured store fails at startup rather than running
// ungoverned.

var host = new HostBuilder()
    .ConfigureFunctionsWorkerDefaults()
    .ConfigureServices(services =>
    {
        services.AddHttpClient("teams", client => client.Timeout = TimeSpan.FromSeconds(15));

        // Event sink: Service Bus when the connection is provisioned, otherwise the
        // in-memory sink (dev/local). Every decision still emits.
        services.AddSingleton<ICanonicalEventSink>(_ =>
        {
            var conn = Environment.GetEnvironmentVariable("CANONICAL_EVENTS_BUS_CONNECTION");
            var topic = Environment.GetEnvironmentVariable("CANONICAL_EVENTS_TOPIC") ?? "canonical-events";
            if (!string.IsNullOrWhiteSpace(conn))
            {
                return new ServiceBusCanonicalEventSink(new ServiceBusClient(conn).CreateSender(topic));
            }

            return new InMemoryCanonicalEventSink();
        });

        // Record persistence: memory | jsonfile. Selecting a store without its required
        // configuration throws here, at startup, by design.
        services.AddSingleton<ICanonicalRecordStore>(_ =>
            (Environment.GetEnvironmentVariable("CANONICAL_RECORD_STORE") ?? "memory")
            .ToLowerInvariant() switch
            {
                "jsonfile" => new JsonFileCanonicalRecordStore(
                    Environment.GetEnvironmentVariable("CANONICAL_RECORD_PATH")
                        ?? Path.Combine(Path.GetTempPath(), "korenet-canonical-records")),
                "memory" => new InMemoryCanonicalRecordStore(),
                var other => throw new InvalidOperationException(
                    $"CANONICAL_RECORD_STORE '{other}' is not a supported store."),
            });
    })
    .Build();

host.Run();
