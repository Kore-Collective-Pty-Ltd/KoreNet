using KoreNet.PostGenesisVerification.Host;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;
using KoreNet.Sentinel.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet Sentinel API",
        Version = "77.7.7",
        Description = "Phase 4-5: Autonomous anomaly detection and evidence capture. Supports Observer, Active, Forensic, and Autonomous modes."
    
    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddHealthChecks();

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddSingleton<AnomalyDetectionConfig>(sp => new AnomalyDetectionConfig
{
    NonPostingThreshold = TimeSpan.FromHours(24),
    PostingDelayThreshold = TimeSpan.FromHours(4),
    EnableNonPostingDetection = true,
    EnableSoftLockDetection = true,
    EnableAvailabilitySuppressionDetection = true
});

builder.Services.AddSingleton<AutonomousExecutionConfig>(sp => new AutonomousExecutionConfig
{
    MaxAutoEscalationTier = 5,
    RequireHumanGateAtTier5 = false,
    HumanGateActor = "Bryan Maiden +27 73 8555959 bryan@korecollective.co.za",
    HumanGateExpirationHours = 168,
    ExecutionInterval = TimeSpan.FromMinutes(5)
});

builder.Services.AddSingleton<SentinelModeConfig>(sp => new SentinelModeConfig
{
    Mode = SentinelMode.Autonomous,
    PolicyBoundary = PolicyBoundary.FullAutonomous,
    AutoCaptureEvidence = true,
    AutoGenerateOpsPacks = true,
    AutoEscalate = true,
    MaxAutoEscalationTier = 5,
    RequireHumanGateAtTier5 = false,
    HumanGateActor = "Bryan Maiden +27 73 8555959 bryan@korecollective.co.za"
});

builder.Services.AddSingleton<IAnomalyRepository, InMemoryAnomalyRepository>();
builder.Services.AddSingleton<IOpsPackRepository, InMemoryOpsPackRepository>();
builder.Services.AddSingleton<IHumanGateRepository, InMemoryHumanGateRepository>();

builder.Services.AddSingleton<ISentinelModeService, SentinelModeService>();
builder.Services.AddSingleton<IAnomalyDetectionService, AnomalyDetectionService>();
builder.Services.AddSingleton<IOpsPackGeneratorService, OpsPackGeneratorService>();
builder.Services.AddSingleton<IAutonomousExecutionService, AutonomousExecutionService>();

builder.Services.AddLogging(logging =>
{
    logging.AddConsole();
    logging.SetMinimumLevel(LogLevel.Information);
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");
app.MapGrpcReflectionService();

app.Logger.LogInformation("KoreNet Sentinel v77.7.7 starting...");
app.Logger.LogInformation("Phase 4-5: Autonomous anomaly detection and evidence capture");
app.Logger.LogInformation("Modes: Observer, Active, Forensic, Autonomous");

app.Run();

namespace KoreNet.Sentinel.Services
{
    public class InMemoryAnomalyRepository : IAnomalyRepository
    {
        private readonly List<DetectedAnomaly> _anomalies = new();
        private readonly object _lock = new();

        public Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
        {
            lock (_lock)
            {
                anomaly.Id = _anomalies.Count + 1;
                _anomalies.Add(anomaly);
            }
            return Task.CompletedTask;
        }

        public Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
        {
            lock (_lock)
            {
                var index = _anomalies.FindIndex(a => a.AnomalyId == anomaly.AnomalyId);
                if (index >= 0)
                {
                    _anomalies[index] = anomaly;
                }
            }
            return Task.CompletedTask;
        }

        public Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_anomalies.FirstOrDefault(a => a.AnomalyId == anomalyId));
            }
        }

        public Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
        {
            lock (_lock)
            {
                var query = _anomalies.Where(a => 
                    a.Status != AnomalyStatus.Resolved && 
                    a.Status != AnomalyStatus.Dismissed && 
                    a.Status != AnomalyStatus.Closed);
                
                if (!string.IsNullOrEmpty(epochId))
                {
                    query = query.Where(a => a.EpochId == epochId);
                }
                
                return Task.FromResult(query.ToList());
            }
        }

        public Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default)
        {
            return Task.FromResult(new List<PendingTransaction>());
        }

        public Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default)
        {
            return Task.FromResult<TransactionState?>(null);
        }

        public Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default)
        {
            return Task.FromResult<LockState?>(null);
        }

        public Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default)
        {
            return Task.FromResult<BalanceState?>(null);
        }
    }

    public class InMemoryOpsPackRepository : IOpsPackRepository
    {
        private readonly List<OpsPack> _opsPacks = new();
        private readonly object _lock = new();

        public Task InsertOpsPackAsync(OpsPack pack, CancellationToken ct = default)
        {
            lock (_lock)
            {
                _opsPacks.Add(pack);
            }
            return Task.CompletedTask;
        }

        public Task<OpsPack?> GetOpsPackByIdAsync(string opsPackId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_opsPacks.FirstOrDefault(p => p.OpsPackId == opsPackId));
            }
        }

        public Task<List<OpsPack>> GetOpsPacksForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_opsPacks.Where(p => p.AnomalyId == anomalyId).ToList());
            }
        }
    }

    public class InMemoryHumanGateRepository : IHumanGateRepository
    {
        private readonly List<HumanGateRequest> _requests = new();
        private readonly object _lock = new();

        public Task InsertHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default)
        {
            lock (_lock)
            {
                _requests.Add(request);
            }
            return Task.CompletedTask;
        }

        public Task UpdateHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default)
        {
            lock (_lock)
            {
                var index = _requests.FindIndex(r => r.RequestId == request.RequestId);
                if (index >= 0)
                {
                    _requests[index] = request;
                }
            }
            return Task.CompletedTask;
        }

        public Task<HumanGateRequest?> GetHumanGateRequestByIdAsync(string requestId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_requests.FirstOrDefault(r => r.RequestId == requestId));
            }
        }

        public Task<List<HumanGateRequest>> GetPendingHumanGateRequestsAsync(CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_requests.Where(r => !r.IsApproved).ToList());
            }
        }
    }
}
