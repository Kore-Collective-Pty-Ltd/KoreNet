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
        Version = "7.7.7",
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

// PRODUCTION ENFORCEMENT: Repositories must use PostgreSQL — no InMemory fallback
var sentinelDbCs = builder.Configuration.GetConnectionString("SentinelDb")
    ?? Environment.GetEnvironmentVariable("SENTINEL_DB_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] SentinelDb connection string is required. No InMemory fallback allowed.");

builder.Services.AddSingleton<IAnomalyRepository>(sp =>
    new PostgresAnomalyRepository(sentinelDbCs, sp.GetRequiredService<ILogger<PostgresAnomalyRepository>>()));
builder.Services.AddSingleton<IOpsPackRepository>(sp =>
    new PostgresOpsPackRepository(sentinelDbCs, sp.GetRequiredService<ILogger<PostgresOpsPackRepository>>()));
builder.Services.AddSingleton<IHumanGateRepository>(sp =>
    new PostgresHumanGateRepository(sentinelDbCs, sp.GetRequiredService<ILogger<PostgresHumanGateRepository>>()));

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

app.Logger.LogInformation("KoreNet Sentinel v7.7.7 starting...");
app.Logger.LogInformation("Phase 4-5: Autonomous anomaly detection and evidence capture");
app.Logger.LogInformation("Modes: Observer, Active, Forensic, Autonomous");

app.Run();

namespace KoreNet.Sentinel.Services
{
    /// <summary>
    /// PRODUCTION: PostgreSQL-backed anomaly repository.
    /// Version 7.7.7 — No InMemory fallback.
    /// </summary>
    public class PostgresAnomalyRepository : IAnomalyRepository
    {
        private readonly string _connectionString;
        private readonly ILogger<PostgresAnomalyRepository> _logger;

        public PostgresAnomalyRepository(string connectionString, ILogger<PostgresAnomalyRepository> logger)
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
            _logger = logger;
        }

        public async Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"INSERT INTO sentinel_anomalies (anomaly_id, epoch_id, vault_id, anomaly_type, severity, status, description, detected_at, evidence_json)
                VALUES (@anomalyId, @epochId, @vaultId, @type, @severity, @status, @description, @detectedAt, @evidence)
                RETURNING id";
            cmd.Parameters.AddWithValue("anomalyId", anomaly.AnomalyId);
            cmd.Parameters.AddWithValue("epochId", (object?)anomaly.EpochId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("vaultId", (object?)anomaly.VaultId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("type", anomaly.AnomalyType.ToString());
            cmd.Parameters.AddWithValue("severity", anomaly.Severity.ToString());
            cmd.Parameters.AddWithValue("status", anomaly.Status.ToString());
            cmd.Parameters.AddWithValue("description", (object?)anomaly.Description ?? DBNull.Value);
            cmd.Parameters.AddWithValue("detectedAt", anomaly.DetectedAt);
            cmd.Parameters.AddWithValue("evidence", System.Text.Json.JsonSerializer.Serialize(anomaly));
            var id = await cmd.ExecuteScalarAsync(ct);
            anomaly.Id = Convert.ToInt32(id);
        }

        public async Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"UPDATE sentinel_anomalies SET status = @status, evidence_json = @evidence WHERE anomaly_id = @anomalyId";
            cmd.Parameters.AddWithValue("status", anomaly.Status.ToString());
            cmd.Parameters.AddWithValue("evidence", System.Text.Json.JsonSerializer.Serialize(anomaly));
            cmd.Parameters.AddWithValue("anomalyId", anomaly.AnomalyId);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        public async Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT evidence_json FROM sentinel_anomalies WHERE anomaly_id = @anomalyId";
            cmd.Parameters.AddWithValue("anomalyId", anomalyId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<DetectedAnomaly>(json) : null;
        }

        public async Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = epochId != null
                ? "SELECT evidence_json FROM sentinel_anomalies WHERE status NOT IN ('Resolved','Dismissed','Closed') AND epoch_id = @epochId ORDER BY detected_at DESC"
                : "SELECT evidence_json FROM sentinel_anomalies WHERE status NOT IN ('Resolved','Dismissed','Closed') ORDER BY detected_at DESC";
            if (epochId != null) cmd.Parameters.AddWithValue("epochId", epochId);
            var results = new List<DetectedAnomaly>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(0);
                var anomaly = System.Text.Json.JsonSerializer.Deserialize<DetectedAnomaly>(json);
                if (anomaly != null) results.Add(anomaly);
            }
            return results;
        }

        public async Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT evidence_json FROM sentinel_pending_transactions WHERE vault_id = @vaultId AND epoch_id = @epochId";
            cmd.Parameters.AddWithValue("vaultId", vaultId);
            cmd.Parameters.AddWithValue("epochId", epochId);
            var results = new List<PendingTransaction>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(0);
                var tx = System.Text.Json.JsonSerializer.Deserialize<PendingTransaction>(json);
                if (tx != null) results.Add(tx);
            }
            return results;
        }

        public async Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT state_json FROM sentinel_transaction_states WHERE transaction_id = @txId";
            cmd.Parameters.AddWithValue("txId", transactionId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<TransactionState>(json) : null;
        }

        public async Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT state_json FROM sentinel_lock_states WHERE transaction_id = @txId AND vault_id = @vaultId";
            cmd.Parameters.AddWithValue("txId", transactionId);
            cmd.Parameters.AddWithValue("vaultId", vaultId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<LockState>(json) : null;
        }

        public async Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT state_json FROM sentinel_balance_states WHERE vault_id = @vaultId ORDER BY recorded_at DESC LIMIT 1";
            cmd.Parameters.AddWithValue("vaultId", vaultId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<BalanceState>(json) : null;
        }
    }

    /// <summary>
    /// PRODUCTION: PostgreSQL-backed ops pack repository.
    /// Version 7.7.7 — No InMemory fallback.
    /// </summary>
    public class PostgresOpsPackRepository : IOpsPackRepository
    {
        private readonly string _connectionString;
        private readonly ILogger<PostgresOpsPackRepository> _logger;

        public PostgresOpsPackRepository(string connectionString, ILogger<PostgresOpsPackRepository> logger)
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
            _logger = logger;
        }

        public async Task InsertOpsPackAsync(OpsPack pack, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"INSERT INTO sentinel_ops_packs (ops_pack_id, anomaly_id, created_at, pack_json)
                VALUES (@opsPackId, @anomalyId, @createdAt, @packJson)";
            cmd.Parameters.AddWithValue("opsPackId", pack.OpsPackId);
            cmd.Parameters.AddWithValue("anomalyId", pack.AnomalyId);
            cmd.Parameters.AddWithValue("createdAt", DateTime.UtcNow);
            cmd.Parameters.AddWithValue("packJson", System.Text.Json.JsonSerializer.Serialize(pack));
            await cmd.ExecuteNonQueryAsync(ct);
        }

        public async Task<OpsPack?> GetOpsPackByIdAsync(string opsPackId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT pack_json FROM sentinel_ops_packs WHERE ops_pack_id = @opsPackId";
            cmd.Parameters.AddWithValue("opsPackId", opsPackId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<OpsPack>(json) : null;
        }

        public async Task<List<OpsPack>> GetOpsPacksForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT pack_json FROM sentinel_ops_packs WHERE anomaly_id = @anomalyId ORDER BY created_at DESC";
            cmd.Parameters.AddWithValue("anomalyId", anomalyId);
            var results = new List<OpsPack>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(0);
                var pack = System.Text.Json.JsonSerializer.Deserialize<OpsPack>(json);
                if (pack != null) results.Add(pack);
            }
            return results;
        }
    }

    /// <summary>
    /// PRODUCTION: PostgreSQL-backed human gate repository.
    /// Version 7.7.7 — No InMemory fallback.
    /// </summary>
    public class PostgresHumanGateRepository : IHumanGateRepository
    {
        private readonly string _connectionString;
        private readonly ILogger<PostgresHumanGateRepository> _logger;

        public PostgresHumanGateRepository(string connectionString, ILogger<PostgresHumanGateRepository> logger)
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
            _logger = logger;
        }

        public async Task InsertHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"INSERT INTO sentinel_human_gate_requests (request_id, anomaly_id, is_approved, created_at, request_json)
                VALUES (@requestId, @anomalyId, @isApproved, @createdAt, @requestJson)";
            cmd.Parameters.AddWithValue("requestId", request.RequestId);
            cmd.Parameters.AddWithValue("anomalyId", (object?)request.AnomalyId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("isApproved", request.IsApproved);
            cmd.Parameters.AddWithValue("createdAt", DateTime.UtcNow);
            cmd.Parameters.AddWithValue("requestJson", System.Text.Json.JsonSerializer.Serialize(request));
            await cmd.ExecuteNonQueryAsync(ct);
        }

        public async Task UpdateHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"UPDATE sentinel_human_gate_requests SET is_approved = @isApproved, request_json = @requestJson WHERE request_id = @requestId";
            cmd.Parameters.AddWithValue("isApproved", request.IsApproved);
            cmd.Parameters.AddWithValue("requestJson", System.Text.Json.JsonSerializer.Serialize(request));
            cmd.Parameters.AddWithValue("requestId", request.RequestId);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        public async Task<HumanGateRequest?> GetHumanGateRequestByIdAsync(string requestId, CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT request_json FROM sentinel_human_gate_requests WHERE request_id = @requestId";
            cmd.Parameters.AddWithValue("requestId", requestId);
            var json = await cmd.ExecuteScalarAsync(ct) as string;
            return json != null ? System.Text.Json.JsonSerializer.Deserialize<HumanGateRequest>(json) : null;
        }

        public async Task<List<HumanGateRequest>> GetPendingHumanGateRequestsAsync(CancellationToken ct = default)
        {
            await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT request_json FROM sentinel_human_gate_requests WHERE is_approved = false ORDER BY created_at DESC";
            var results = new List<HumanGateRequest>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(0);
                var req = System.Text.Json.JsonSerializer.Deserialize<HumanGateRequest>(json);
                if (req != null) results.Add(req);
            }
            return results;
        }
    }
}
