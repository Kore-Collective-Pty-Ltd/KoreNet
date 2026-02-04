using Microsoft.Azure.Cosmos;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Serilog;
using Sentinel.ForceClear.Application.Services;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Sentinel.ForceClear.Infrastructure.Adapters;
using Sentinel.ForceClear.Infrastructure.BlobStorage;
using Sentinel.ForceClear.Infrastructure.CosmosDb;
using Sentinel.ForceClear.Infrastructure.ServiceBus;

namespace Sentinel.ForceClear.Engine;

public class Program
{
    public static async Task Main(string[] args)
    {
        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Information()
            .WriteTo.Console()
            .CreateBootstrapLogger();

        try
        {
            Log.Information("Starting Sentinel Force Clear Engine");

            var host = Host.CreateDefaultBuilder(args)
                .UseSerilog((context, services, configuration) => configuration
                    .ReadFrom.Configuration(context.Configuration)
                    .ReadFrom.Services(services)
                    .Enrich.FromLogContext()
                    .WriteTo.Console())
                .ConfigureServices((hostContext, services) =>
                {
                    var configuration = hostContext.Configuration;

                    // Register configuration
                    services.AddSingleton(configuration);

                    // Register rule engine
                    services.AddSingleton<RuleEngine>();

                    // Register tuning pack loader
                    services.AddSingleton<TuningPackLoader>(sp =>
                    {
                        var loader = new TuningPackLoader();
                        var tuningPackPath = configuration["Sentinel:TuningPackPath"] ?? "TuningPacks";
                        if (Directory.Exists(tuningPackPath))
                        {
                            loader.LoadFromDirectory(tuningPackPath);
                            loader.EnableHotReload();
                        }
                        return loader;
                    });

                    // Register Cosmos DB
                    var cosmosConnectionString = configuration["Cosmos:ConnectionString"];
                    var cosmosDatabaseName = configuration["Cosmos:DatabaseName"] ?? "korenetcosmos";

                    if (!string.IsNullOrEmpty(cosmosConnectionString))
                    {
                        services.AddSingleton(new CosmosClient(cosmosConnectionString));
                        services.AddSingleton<IDecisionRepository>(sp =>
                            new CosmosDecisionRepository(
                                sp.GetRequiredService<CosmosClient>(),
                                cosmosDatabaseName,
                                sp.GetRequiredService<ILogger<CosmosDecisionRepository>>()));
                        services.AddSingleton<IEvidenceRepository>(sp =>
                            new CosmosEvidenceRepository(
                                sp.GetRequiredService<CosmosClient>(),
                                cosmosDatabaseName,
                                sp.GetRequiredService<ILogger<CosmosEvidenceRepository>>()));
                        services.AddSingleton<IMerkleRootRepository>(sp =>
                            new CosmosMerkleRootRepository(
                                sp.GetRequiredService<CosmosClient>(),
                                cosmosDatabaseName,
                                sp.GetRequiredService<ILogger<CosmosMerkleRootRepository>>()));
                    }
                    else
                    {
                        // Use in-memory repositories for development
                        services.AddSingleton<IDecisionRepository, InMemoryDecisionRepository>();
                        services.AddSingleton<IEvidenceRepository, InMemoryEvidenceRepository>();
                        services.AddSingleton<IMerkleRootRepository, InMemoryMerkleRootRepository>();
                    }

                    // Register Blob Storage
                    var blobConnectionString = configuration["BlobStorage:ConnectionString"];
                    if (!string.IsNullOrEmpty(blobConnectionString))
                    {
                        services.AddSingleton<IBlobStorageService>(sp =>
                            new AzureBlobStorageService(
                                blobConnectionString,
                                sp.GetRequiredService<ILogger<AzureBlobStorageService>>()));
                    }
                    else
                    {
                        services.AddSingleton<IBlobStorageService, InMemoryBlobStorageService>();
                    }

                    // Register Service Bus
                    var serviceBusConnectionString = configuration["ServiceBus:ConnectionString"];
                    if (!string.IsNullOrEmpty(serviceBusConnectionString))
                    {
                        services.AddSingleton<IServiceBusPublisher>(sp =>
                            new AzureServiceBusPublisher(
                                serviceBusConnectionString,
                                sp.GetRequiredService<ILogger<AzureServiceBusPublisher>>()));
                    }
                    else
                    {
                        services.AddSingleton<IServiceBusPublisher, InMemoryServiceBusPublisher>();
                    }

                    // Register bank adapters
                    services.AddSingleton<IBankAdapterFactory, BankAdapterFactory>();

                    // Register main service
                    services.AddSingleton<ISentinelForceClearService, SentinelForceClearServiceImpl>();

                    // Register workers
                    services.AddHostedService<SentinelEngineWorker>();
                    services.AddHostedService<MerkleRootBuilderService>();
                })
                .Build();

            await host.RunAsync();
        }
        catch (Exception ex)
        {
            Log.Fatal(ex, "Sentinel Force Clear Engine terminated unexpectedly");
        }
        finally
        {
            await Log.CloseAndFlushAsync();
        }
    }
}

/// <summary>
/// In-memory decision repository for development
/// </summary>
public class InMemoryDecisionRepository : IDecisionRepository
{
    private readonly Dictionary<string, Decision> _decisions = new();
    private readonly object _lock = new();

    public Task<Decision> CreateAsync(Decision decision)
    {
        lock (_lock)
        {
            _decisions[decision.Id] = decision;
        }
        return Task.FromResult(decision); // Production: sync result wrapped
    }

    public Task<Decision> UpdateAsync(Decision decision)
    {
        lock (_lock)
        {
            _decisions[decision.Id] = decision;
        }
        return Task.FromResult(decision); // Production: sync result wrapped
    }

    public Task<Decision?> GetByIdAsync(string id)
    {
        lock (_lock)
        {
            _decisions.TryGetValue(id, out var decision);
            return Task.FromResult(decision); // Production: sync result wrapped
        }
    }

    public Task<IEnumerable<Decision>> GetByBankNameAsync(string bankName, int limit = 100)
    {
        lock (_lock)
        {
            var decisions = _decisions.Values
                .Where(d => d.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase))
                .OrderByDescending(d => d.CreatedAt)
                .Take(limit);
            return Task.FromResult(decisions); // Production: sync result wrapped
        }
    }

    public Task<IEnumerable<Decision>> GetByEventIdAsync(string eventId)
    {
        lock (_lock)
        {
            var decisions = _decisions.Values.Where(d => d.EventId == eventId);
            return Task.FromResult(decisions); // Production: sync result wrapped
        }
    }
}

/// <summary>
/// In-memory evidence repository for development
/// </summary>
public class InMemoryEvidenceRepository : IEvidenceRepository
{
    private readonly Dictionary<string, EvidenceRecord> _evidence = new();
    private readonly object _lock = new();

    public Task<EvidenceRecord> CreateAsync(EvidenceRecord evidence)
    {
        lock (_lock)
        {
            _evidence[evidence.Id] = evidence;
        }
        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    public Task<EvidenceRecord?> GetByIdAsync(string id)
    {
        lock (_lock)
        {
            _evidence.TryGetValue(id, out var evidence);
            return Task.FromResult(evidence); // Production: sync result wrapped
        }
    }

    public Task<EvidenceRecord?> GetLastByDecisionIdAsync(string decisionId)
    {
        lock (_lock)
        {
            var evidence = _evidence.Values
                .Where(e => e.DecisionId == decisionId)
                .OrderByDescending(e => e.SequenceNumber)
                .FirstOrDefault();
            return Task.FromResult(evidence); // Production: sync result wrapped
        }
    }

    public Task<IEnumerable<EvidenceRecord>> GetByDecisionIdAsync(string decisionId)
    {
        lock (_lock)
        {
            var evidence = _evidence.Values
                .Where(e => e.DecisionId == decisionId)
                .OrderBy(e => e.SequenceNumber)
                .ToList();
            return Task.FromResult<IEnumerable<EvidenceRecord>>(evidence);
        }
    }

    public Task<IEnumerable<EvidenceRecord>> GetByPeriodAsync(DateTime start, DateTime end)
    {
        lock (_lock)
        {
            var evidence = _evidence.Values
                .Where(e => e.CreatedAt >= start && e.CreatedAt <= end)
                .OrderBy(e => e.CreatedAt)
                .ToList();
            return Task.FromResult<IEnumerable<EvidenceRecord>>(evidence);
        }
    }
}

/// <summary>
/// In-memory merkle root repository for development
/// </summary>
public class InMemoryMerkleRootRepository : IMerkleRootRepository
{
    private readonly Dictionary<string, MerkleRootRecord> _roots = new();
    private readonly object _lock = new();

    public Task<MerkleRootRecord> CreateAsync(MerkleRootRecord record)
    {
        lock (_lock)
        {
            _roots[record.Id] = record;
        }
        return Task.FromResult(record); // Production: sync result wrapped
    }

    public Task<MerkleRootRecord?> GetByPeriodAsync(DateTime periodStart, DateTime periodEnd)
    {
        lock (_lock)
        {
            var root = _roots.Values.FirstOrDefault(r =>
                r.PeriodStart == periodStart && r.PeriodEnd == periodEnd);
            return Task.FromResult(root); // Production: sync result wrapped
        }
    }

    public Task<IEnumerable<MerkleRootRecord>> GetByDateAsync(DateTime date)
    {
        lock (_lock)
        {
            var roots = _roots.Values
                .Where(r => r.PeriodStart.Date == date.Date)
                .OrderBy(r => r.PeriodStart)
                .ToList();
            return Task.FromResult<IEnumerable<MerkleRootRecord>>(roots);
        }
    }
}

/// <summary>
/// In-memory blob storage for development
/// </summary>
public class InMemoryBlobStorageService : IBlobStorageService
{
    private readonly Dictionary<string, byte[]> _blobs = new();
    private readonly object _lock = new();

    public Task<string> UploadEvidenceAsync(string decisionId, string eventId, string evidenceType, byte[] payload, string contentType)
    {
        var blobUri = $"memory://{decisionId}/{eventId}_{evidenceType}_{DateTime.UtcNow:HHmmss}.json";
        lock (_lock)
        {
            _blobs[blobUri] = payload;
        }
        return Task.FromResult(blobUri); // Production: sync result wrapped
    }

    public Task<byte[]> DownloadEvidenceAsync(string blobUri)
    {
        lock (_lock)
        {
            if (_blobs.TryGetValue(blobUri, out var payload))
            {
                return Task.FromResult(payload); // Production: sync result wrapped
            }
            throw new FileNotFoundException($"Blob not found: {blobUri}");
        }
    }

    public Task<bool> ExistsAsync(string blobUri)
    {
        lock (_lock)
        {
            return Task.FromResult(_blobs.ContainsKey(blobUri));
        }
    }
}

/// <summary>
/// In-memory service bus publisher for development
/// </summary>
public class InMemoryServiceBusPublisher : IServiceBusPublisher
{
    private readonly ILogger<InMemoryServiceBusPublisher> _logger;

    public InMemoryServiceBusPublisher(ILogger<InMemoryServiceBusPublisher> logger)
    {
        _logger = logger;
    }

    public Task PublishDecisionAsync(Decision decision)
    {
        _logger.LogInformation("In-memory: Publishing decision {DecisionId}", decision.Id);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task PublishClearanceCommandAsync(ClearanceCommand command)
    {
        _logger.LogInformation("In-memory: Publishing clearance command {CommandId}", command.CommandId);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task PublishEvidenceEventAsync(EvidenceRecord evidence)
    {
        _logger.LogInformation("In-memory: Publishing evidence event {EvidenceId}", evidence.Id);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task PublishFundEventAsync(FundEvent fundEvent)
    {
        _logger.LogInformation("In-memory: Publishing fund event {EventId}", fundEvent.EventId);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task PublishLedgerSignalAsync(LedgerSignal signal)
    {
        _logger.LogInformation("In-memory: Publishing ledger signal {SignalId}", signal.SignalId);
        return Task.CompletedTask; // Production: sync completion
    }
}
