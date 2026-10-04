using System.Text.Json;
using KoreNet.Sentinel.Models;
using Microsoft.Extensions.Logging;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// PRODUCTION: PostgreSQL-backed anomaly repository.
/// Stores all detected anomalies and related sentinel state in the korenet_fabric database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresAnomalyRepository : IAnomalyRepository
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
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"INSERT INTO sentinel_anomalies (anomaly_id, epoch_id, vault_id, anomaly_type, severity, status, description, detected_at, evidence_json)
            VALUES (@anomalyId, @epochId, @vaultId, @type, @severity, @status, @description, @detectedAt, @evidence)
            RETURNING id", null, "korenet_fabric");
        cmd.AddParam("anomalyId", anomaly.AnomalyId);
        cmd.AddParam("epochId", (object?)anomaly.EpochId ?? DBNull.Value);
        cmd.AddParam("vaultId", (object?)anomaly.VaultId ?? DBNull.Value);
        cmd.AddParam("type", anomaly.AnomalyType.ToString());
        cmd.AddParam("severity", anomaly.Severity.ToString());
        cmd.AddParam("status", anomaly.Status.ToString());
        cmd.AddParam("description", (object?)anomaly.Description ?? DBNull.Value);
        cmd.AddParam("detectedAt", anomaly.DetectedAtUtc);
        cmd.AddParam("evidence", JsonSerializer.Serialize(anomaly));
        var id = await cmd.ExecuteScalarAsync(ct);
        anomaly.Id = Convert.ToInt32(id);
    }

    public async Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"UPDATE sentinel_anomalies SET status = @status, evidence_json = @evidence WHERE anomaly_id = @anomalyId", null, "korenet_fabric");
        cmd.AddParam("status", anomaly.Status.ToString());
        cmd.AddParam("evidence", JsonSerializer.Serialize(anomaly));
        cmd.AddParam("anomalyId", anomaly.AnomalyId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_anomalies", ct)) return null;

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT evidence_json FROM sentinel_anomalies WHERE anomaly_id = @anomalyId", null, "korenet_fabric");
        cmd.AddParam("anomalyId", anomalyId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<DetectedAnomaly>(json) : null;
    }

    public async Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_anomalies", ct)) return new();

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(epochId != null
            ? "SELECT evidence_json FROM sentinel_anomalies WHERE status NOT IN ('Resolved','Dismissed','Closed') AND epoch_id = @epochId ORDER BY detected_at DESC"
            : "SELECT evidence_json FROM sentinel_anomalies WHERE status NOT IN ('Resolved','Dismissed','Closed') ORDER BY detected_at DESC", null, "korenet_fabric");
        if (epochId != null) cmd.AddParam("epochId", epochId);
        var results = new List<DetectedAnomaly>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var json = reader.GetString(0);
            var anomaly = JsonSerializer.Deserialize<DetectedAnomaly>(json);
            if (anomaly != null) results.Add(anomaly);
        }
        return results;
    }

    public async Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_pending_transactions", ct)) return new();

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT evidence_json FROM sentinel_pending_transactions WHERE vault_id = @vaultId AND epoch_id = @epochId", null, "korenet_fabric");
        cmd.AddParam("vaultId", vaultId);
        cmd.AddParam("epochId", epochId);
        var results = new List<PendingTransaction>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var json = reader.GetString(0);
            var tx = JsonSerializer.Deserialize<PendingTransaction>(json);
            if (tx != null) results.Add(tx);
        }
        return results;
    }

    public async Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_transaction_states", ct)) return null;

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT state_json FROM sentinel_transaction_states WHERE transaction_id = @txId", null, "korenet_fabric");
        cmd.AddParam("txId", transactionId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<TransactionState>(json) : null;
    }

    public async Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_lock_states", ct)) return null;

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT state_json FROM sentinel_lock_states WHERE transaction_id = @txId AND vault_id = @vaultId", null, "korenet_fabric");
        cmd.AddParam("txId", transactionId);
        cmd.AddParam("vaultId", vaultId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<LockState>(json) : null;
    }

    public async Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!await KoreDb.RelationExistsAsync(conn, null, "sentinel_balance_states", ct)) return null;

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT state_json FROM sentinel_balance_states WHERE vault_id = @vaultId ORDER BY recorded_at DESC LIMIT 1", null, "korenet_fabric");
        cmd.AddParam("vaultId", vaultId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<BalanceState>(json) : null;
    }
}
