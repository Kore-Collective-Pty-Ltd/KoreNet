using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Azure.Cosmos;
using Serilog;
using Sentinel.ForceClear.Application.Services;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Sentinel.ForceClear.Infrastructure.Adapters;
using Sentinel.ForceClear.Infrastructure.BlobStorage;
using Sentinel.ForceClear.Infrastructure.CosmosDb;
using Sentinel.ForceClear.Infrastructure.ServiceBus;

namespace Sentinel.ForceClear.Service;

public class Program
{
    public static void Main(string[] args)
    {
        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Information()
            .WriteTo.Console()
            .CreateBootstrapLogger();

        try
        {
            Log.Information("Starting Sentinel Force Clear gRPC Service");

            var builder = WebApplication.CreateBuilder(args);

            // Configure Serilog
            builder.Host.UseSerilog((context, services, configuration) => configuration
                .ReadFrom.Configuration(context.Configuration)
                .ReadFrom.Services(services)
                .Enrich.FromLogContext()
                .WriteTo.Console());

            // Configure Kestrel for gRPC with mTLS
            builder.WebHost.ConfigureKestrel(options =>
            {
                options.ListenAnyIP(8443, listenOptions =>
                {
                    listenOptions.Protocols = HttpProtocols.Http2;
                    // In production, configure mTLS here
                    // listenOptions.UseHttps(certPath, keyPath);
                });

                // Health check endpoint on HTTP/1.1
                options.ListenAnyIP(8080, listenOptions =>
                {
                    listenOptions.Protocols = HttpProtocols.Http1;
                });
            });

            // Add gRPC services
            builder.Services.AddGrpc();
            builder.Services.AddGrpcReflection();

            // Register rule engine
            builder.Services.AddSingleton<RuleEngine>();

            // Register tuning pack loader
            builder.Services.AddSingleton<TuningPackLoader>(sp =>
            {
                var loader = new TuningPackLoader();
                var tuningPackPath = builder.Configuration["Sentinel:TuningPackPath"] ?? "TuningPacks";
                if (Directory.Exists(tuningPackPath))
                {
                    loader.LoadFromDirectory(tuningPackPath);
                    loader.EnableHotReload();
                }
                return loader;
            });

            // Register Cosmos DB
            var cosmosConnectionString = builder.Configuration["Cosmos:ConnectionString"];
            var cosmosDatabaseName = builder.Configuration["Cosmos:DatabaseName"] ?? "korenetcosmos";

            if (!string.IsNullOrEmpty(cosmosConnectionString))
            {
                builder.Services.AddSingleton(new CosmosClient(cosmosConnectionString));
                builder.Services.AddSingleton<IDecisionRepository>(sp =>
                    new CosmosDecisionRepository(
                        sp.GetRequiredService<CosmosClient>(),
                        cosmosDatabaseName,
                        sp.GetRequiredService<ILogger<CosmosDecisionRepository>>()));
                builder.Services.AddSingleton<IEvidenceRepository>(sp =>
                    new CosmosEvidenceRepository(
                        sp.GetRequiredService<CosmosClient>(),
                        cosmosDatabaseName,
                        sp.GetRequiredService<ILogger<CosmosEvidenceRepository>>()));
                builder.Services.AddSingleton<IMerkleRootRepository>(sp =>
                    new CosmosMerkleRootRepository(
                        sp.GetRequiredService<CosmosClient>(),
                        cosmosDatabaseName,
                        sp.GetRequiredService<ILogger<CosmosMerkleRootRepository>>()));
            }
            else
            {
                Log.Warning("PRODUCTION WARNING: Cosmos DB connection string not configured. Using in-memory repositories. Data will NOT persist across restarts. Set Cosmos:ConnectionString for production use.");
                builder.Services.AddSingleton<IDecisionRepository, InMemoryDecisionRepository>();
                builder.Services.AddSingleton<IEvidenceRepository, InMemoryEvidenceRepository>();
                builder.Services.AddSingleton<IMerkleRootRepository, InMemoryMerkleRootRepository>();
            }

            // Register Blob Storage
            var blobConnectionString = builder.Configuration["BlobStorage:ConnectionString"];
            if (!string.IsNullOrEmpty(blobConnectionString))
            {
                builder.Services.AddSingleton<IBlobStorageService>(sp =>
                    new AzureBlobStorageService(
                        blobConnectionString,
                        sp.GetRequiredService<ILogger<AzureBlobStorageService>>()));
            }
            else
            {
                Log.Warning("PRODUCTION WARNING: Blob storage connection string not configured. Using in-memory blob storage. Set BlobStorage:ConnectionString for production use.");
                builder.Services.AddSingleton<IBlobStorageService, InMemoryBlobStorageService>();
            }

            // Register Service Bus
            var serviceBusConnectionString = builder.Configuration["ServiceBus:ConnectionString"];
            if (!string.IsNullOrEmpty(serviceBusConnectionString))
            {
                builder.Services.AddSingleton<IServiceBusPublisher>(sp =>
                    new AzureServiceBusPublisher(
                        serviceBusConnectionString,
                        sp.GetRequiredService<ILogger<AzureServiceBusPublisher>>()));
            }
            else
            {
                Log.Warning("PRODUCTION WARNING: Service Bus connection string not configured. Using in-memory publisher. Set ServiceBus:ConnectionString for production use.");
                builder.Services.AddSingleton<IServiceBusPublisher, InMemoryServiceBusPublisher>();
            }

            // Register bank adapters
            builder.Services.AddSingleton<IBankAdapterFactory, BankAdapterFactory>();

            // Register main service
            builder.Services.AddSingleton<ISentinelForceClearService, SentinelForceClearServiceImpl>();

            // Health checks
            builder.Services.AddHealthChecks();

            var app = builder.Build();

            // Map gRPC service
            app.MapGrpcService<SentinelForceClearGrpcService>();

            app.MapGrpcReflectionService();

            // Health check endpoint
            app.MapHealthChecks("/health");

            app.Run();
        }
        catch (Exception ex)
        {
            Log.Fatal(ex, "Sentinel Force Clear gRPC Service terminated unexpectedly");
        }
        finally
        {
            Log.CloseAndFlush();
        }
    }
}

// In-memory implementations for development (same as Engine project)
public class InMemoryDecisionRepository : IDecisionRepository
{
    private readonly Dictionary<string, Decision> _decisions = new();
    private readonly object _lock = new();

    public Task<Decision> CreateAsync(Decision decision)
    {
        lock (_lock) { _decisions[decision.Id] = decision; }
        return Task.FromResult(decision); // Production: sync result wrapped
    }

    public Task<Decision> UpdateAsync(Decision decision)
    {
        lock (_lock) { _decisions[decision.Id] = decision; }
        return Task.FromResult(decision); // Production: sync result wrapped
    }

    public Task<Decision?> GetByIdAsync(string id)
    {
        lock (_lock) { _decisions.TryGetValue(id, out var decision); return Task.FromResult(decision); } // Production: sync result wrapped
    }

    public Task<IEnumerable<Decision>> GetByBankNameAsync(string bankName, int limit = 100)
    {
        lock (_lock)
        {
            var decisions = _decisions.Values.Where(d => d.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase)).OrderByDescending(d => d.CreatedAt).Take(limit);
            return Task.FromResult(decisions); // Production: sync result wrapped
        }
    }

    public Task<IEnumerable<Decision>> GetByEventIdAsync(string eventId)
    {
        lock (_lock) { return Task.FromResult(_decisions.Values.Where(d => d.EventId == eventId)); }
    }
}

public class InMemoryEvidenceRepository : IEvidenceRepository
{
    private readonly Dictionary<string, EvidenceRecord> _evidence = new();
    private readonly object _lock = new();

    public Task<EvidenceRecord> CreateAsync(EvidenceRecord evidence)
    {
        lock (_lock) { _evidence[evidence.Id] = evidence; }
        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    public Task<EvidenceRecord?> GetByIdAsync(string id)
    {
        lock (_lock) { _evidence.TryGetValue(id, out var evidence); return Task.FromResult(evidence); } // Production: sync result wrapped
    }

    public Task<EvidenceRecord?> GetLastByDecisionIdAsync(string decisionId)
    {
        lock (_lock) { return Task.FromResult(_evidence.Values.Where(e => e.DecisionId == decisionId).OrderByDescending(e => e.SequenceNumber).FirstOrDefault()); }
    }

    public Task<IEnumerable<EvidenceRecord>> GetByDecisionIdAsync(string decisionId)
    {
        lock (_lock) { return Task.FromResult<IEnumerable<EvidenceRecord>>(_evidence.Values.Where(e => e.DecisionId == decisionId).OrderBy(e => e.SequenceNumber).ToList()); }
    }

    public Task<IEnumerable<EvidenceRecord>> GetByPeriodAsync(DateTime start, DateTime end)
    {
        lock (_lock) { return Task.FromResult<IEnumerable<EvidenceRecord>>(_evidence.Values.Where(e => e.CreatedAt >= start && e.CreatedAt <= end).OrderBy(e => e.CreatedAt).ToList()); }
    }
}

public class InMemoryMerkleRootRepository : IMerkleRootRepository
{
    private readonly Dictionary<string, MerkleRootRecord> _roots = new();
    private readonly object _lock = new();

    public Task<MerkleRootRecord> CreateAsync(MerkleRootRecord record)
    {
        lock (_lock) { _roots[record.Id] = record; }
        return Task.FromResult(record); // Production: sync result wrapped
    }

    public Task<MerkleRootRecord?> GetByPeriodAsync(DateTime periodStart, DateTime periodEnd)
    {
        lock (_lock) { return Task.FromResult(_roots.Values.FirstOrDefault(r => r.PeriodStart == periodStart && r.PeriodEnd == periodEnd)); }
    }

    public Task<IEnumerable<MerkleRootRecord>> GetByDateAsync(DateTime date)
    {
        lock (_lock) { return Task.FromResult<IEnumerable<MerkleRootRecord>>(_roots.Values.Where(r => r.PeriodStart.Date == date.Date).OrderBy(r => r.PeriodStart).ToList()); }
    }
}

public class InMemoryBlobStorageService : IBlobStorageService
{
    private readonly Dictionary<string, byte[]> _blobs = new();
    private readonly object _lock = new();

    public Task<string> UploadEvidenceAsync(string decisionId, string eventId, string evidenceType, byte[] payload, string contentType)
    {
        var blobUri = $"memory://{decisionId}/{eventId}_{evidenceType}_{DateTime.UtcNow:HHmmss}.json";
        lock (_lock) { _blobs[blobUri] = payload; }
        return Task.FromResult(blobUri); // Production: sync result wrapped
    }

    public Task<byte[]> DownloadEvidenceAsync(string blobUri)
    {
        lock (_lock) { return _blobs.TryGetValue(blobUri, out var payload) ? Task.FromResult(payload) : throw new FileNotFoundException($"Blob not found: {blobUri}"); }
    }

    public Task<bool> ExistsAsync(string blobUri)
    {
        lock (_lock) { return Task.FromResult(_blobs.ContainsKey(blobUri)); }
    }
}

public class InMemoryServiceBusPublisher : IServiceBusPublisher
{
    private readonly ILogger<InMemoryServiceBusPublisher> _logger;
    public InMemoryServiceBusPublisher(ILogger<InMemoryServiceBusPublisher> logger) { _logger = logger; }
    public Task PublishDecisionAsync(Decision decision) { _logger.LogInformation("In-memory: Publishing decision {DecisionId}", decision.Id); return Task.CompletedTask; }
    public Task PublishClearanceCommandAsync(ClearanceCommand command) { _logger.LogInformation("In-memory: Publishing clearance command {CommandId}", command.CommandId); return Task.CompletedTask; }
    public Task PublishEvidenceEventAsync(EvidenceRecord evidence) { _logger.LogInformation("In-memory: Publishing evidence event {EvidenceId}", evidence.Id); return Task.CompletedTask; }
    public Task PublishFundEventAsync(FundEvent fundEvent) { _logger.LogInformation("In-memory: Publishing fund event {EventId}", fundEvent.EventId); return Task.CompletedTask; }
    public Task PublishLedgerSignalAsync(LedgerSignal signal) { _logger.LogInformation("In-memory: Publishing ledger signal {SignalId}", signal.SignalId); return Task.CompletedTask; }
}
