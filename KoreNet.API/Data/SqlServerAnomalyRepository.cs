using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Sentinel.Models;
using KoreNet.Sentinel.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Data;

/// <summary>
/// Azure SQL twin of <c>KoreNet.Sentinel.Services.SqlAnomalyRepository</c>.
/// Same sentinel_* schema; T-SQL dialect: OUTPUT INSERTED.id instead of
/// RETURNING, TOP (1) instead of LIMIT 1. No in-memory fallback — same
/// fail-fast posture as the retired Postgres implementation.
/// </summary>
public sealed class SqlServerAnomalyRepository : IAnomalyRepository
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerAnomalyRepository> _logger;

    public SqlServerAnomalyRepository(string connectionString, ILogger<SqlServerAnomalyRepository> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger;
    }

    public async Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"INSERT INTO sentinel_anomalies (anomaly_id, epoch_id, vault_id, anomaly_type, severity, status, description, detected_at, evidence_json)
            OUTPUT INSERTED.id
            VALUES (@anomalyId, @epochId, @vaultId, @type, @severity, @status, @description, @detectedAt, @evidence)";
        cmd.Parameters.AddWithValue("anomalyId", anomaly.AnomalyId);
        cmd.Parameters.AddWithValue("epochId", (object?)anomaly.EpochId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("vaultId", (object?)anomaly.VaultId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("type", anomaly.AnomalyType.ToString());
        cmd.Parameters.AddWithValue("severity", anomaly.Severity.ToString());
        cmd.Parameters.AddWithValue("status", anomaly.Status.ToString());
        cmd.Parameters.AddWithValue("description", (object?)anomaly.Description ?? DBNull.Value);
        cmd.Parameters.AddWithValue("detectedAt", anomaly.DetectedAtUtc);
        cmd.Parameters.AddWithValue("evidence", JsonSerializer.Serialize(anomaly));
        var id = await cmd.ExecuteScalarAsync(ct);
        anomaly.Id = Convert.ToInt32(id);
    }

    public async Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"UPDATE sentinel_anomalies SET status = @status, evidence_json = @evidence WHERE anomaly_id = @anomalyId";
        cmd.Parameters.AddWithValue("status", anomaly.Status.ToString());
        cmd.Parameters.AddWithValue("evidence", JsonSerializer.Serialize(anomaly));
        cmd.Parameters.AddWithValue("anomalyId", anomaly.AnomalyId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT evidence_json FROM sentinel_anomalies WHERE anomaly_id = @anomalyId";
        cmd.Parameters.AddWithValue("anomalyId", anomalyId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<DetectedAnomaly>(json) : null;
    }

    public async Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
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
            var anomaly = JsonSerializer.Deserialize<DetectedAnomaly>(json);
            if (anomaly != null) results.Add(anomaly);
        }
        return results;
    }

    public async Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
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
            var tx = JsonSerializer.Deserialize<PendingTransaction>(json);
            if (tx != null) results.Add(tx);
        }
        return results;
    }

    public async Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT state_json FROM sentinel_transaction_states WHERE transaction_id = @txId";
        cmd.Parameters.AddWithValue("txId", transactionId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<TransactionState>(json) : null;
    }

    public async Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT state_json FROM sentinel_lock_states WHERE transaction_id = @txId AND vault_id = @vaultId";
        cmd.Parameters.AddWithValue("txId", transactionId);
        cmd.Parameters.AddWithValue("vaultId", vaultId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<LockState>(json) : null;
    }

    public async Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default)
    {
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT TOP (1) state_json FROM sentinel_balance_states WHERE vault_id = @vaultId ORDER BY recorded_at DESC";
        cmd.Parameters.AddWithValue("vaultId", vaultId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<BalanceState>(json) : null;
    }
}
