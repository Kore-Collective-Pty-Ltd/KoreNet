using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;
<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
using Microsoft.Data.SqlClient;
========
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs

namespace KoreNet.API.Data;

/// <summary>
<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
/// SQL Server-backed governance audit record persistence.
/// Direct SqlClient operations against the shared Azure SQL store.
/// </summary>
public sealed class SqlGovernanceAuditPersistence : IGovernanceAuditPersistence
{
    private readonly string _connectionString;
    private readonly ILogger<SqlGovernanceAuditPersistence> _logger;

    public SqlGovernanceAuditPersistence(string connectionString, ILogger<SqlGovernanceAuditPersistence> logger)
========
/// Azure SQL twin of <c>KoreNet.Governance.Audit.SqlGovernanceAuditPersistence</c>.
/// Same <c>governance_audit_records</c> schema; T-SQL dialect: JSON columns are
/// NVARCHAR(MAX) (no ::jsonb casts), idempotent insert via NOT EXISTS guard,
/// TOP instead of LIMIT.
/// </summary>
public sealed class SqlServerGovernanceAuditPersistence : IGovernanceAuditPersistence
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerGovernanceAuditPersistence> _logger;

    public SqlServerGovernanceAuditPersistence(string connectionString, ILogger<SqlServerGovernanceAuditPersistence> logger)
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task PersistAuditRecordAsync(GovernanceAuditRecord record, CancellationToken cancellationToken = default)
    {
        const string sql = """
            IF NOT EXISTS (SELECT 1 FROM governance_audit_records WHERE evaluation_id = @EvaluationId)
            INSERT INTO governance_audit_records (

                evaluation_id, transaction_id, correlation_id, operation_type,
                decision, allowed, reason_code, severity,
                banking_layer_results_json, omega_layer_results_json, conditions_json,
                transaction_context_json, payload_hash, merkle_root,
                evaluation_duration_ms, currency, amount, is_revalidation,
                actor_user_id, actor_service_id, evaluated_by,
                evaluated_at_utc, created_at_utc
            )
            SELECT @EvaluationId, @TransactionId, @CorrelationId, @OperationType,
                @Decision, @Allowed, @ReasonCode, @Severity,
                @BankingLayerResultsJson, @OmegaLayerResultsJson, @ConditionsJson,
                @TransactionContextJson, @PayloadHash, @MerkleRoot,
                @EvaluationDurationMs, @Currency, @Amount, @IsRevalidation,
                @ActorUserId, @ActorServiceId, @EvaluatedBy,
                @EvaluatedAtUtc, @CreatedAtUtc
<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
            WHERE NOT EXISTS (SELECT 1 FROM governance_audit_records WHERE evaluation_id = @EvaluationId)
            """;

        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new SqlCommand(sql, conn);
========
            )
            """;

        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
        cmd.Parameters.AddWithValue("@EvaluationId", record.EvaluationId);
        cmd.Parameters.AddWithValue("@TransactionId", record.TransactionId);
        cmd.Parameters.AddWithValue("@CorrelationId", record.CorrelationId);
        cmd.Parameters.AddWithValue("@OperationType", record.OperationType);
        cmd.Parameters.AddWithValue("@Decision", (int)record.Decision);
        cmd.Parameters.AddWithValue("@Allowed", record.Allowed);
        cmd.Parameters.AddWithValue("@ReasonCode", record.ReasonCode);
        cmd.Parameters.AddWithValue("@Severity", (int)record.Severity);
        cmd.Parameters.AddWithValue("@BankingLayerResultsJson", record.BankingLayerResultsJson);
        cmd.Parameters.AddWithValue("@OmegaLayerResultsJson", record.OmegaLayerResultsJson);
        cmd.Parameters.AddWithValue("@ConditionsJson", record.ConditionsJson);
        cmd.Parameters.AddWithValue("@TransactionContextJson", record.TransactionContextJson);
        cmd.Parameters.AddWithValue("@PayloadHash", record.PayloadHash);
        cmd.Parameters.AddWithValue("@MerkleRoot", (object?)record.MerkleRoot ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@EvaluationDurationMs", record.EvaluationDurationMs);
        cmd.Parameters.AddWithValue("@Currency", record.Currency);
        cmd.Parameters.AddWithValue("@Amount", record.Amount);
        cmd.Parameters.AddWithValue("@IsRevalidation", record.IsRevalidation);
        cmd.Parameters.AddWithValue("@ActorUserId", (object?)record.ActorUserId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ActorServiceId", (object?)record.ActorServiceId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@EvaluatedBy", record.EvaluatedBy);
        cmd.Parameters.AddWithValue("@EvaluatedAtUtc", record.EvaluatedAtUtc);
        cmd.Parameters.AddWithValue("@CreatedAtUtc", record.CreatedAtUtc);

        await cmd.ExecuteNonQueryAsync(cancellationToken);

        _logger.LogDebug("Persisted governance audit record {EvaluationId} for transaction {TransactionId}",
            record.EvaluationId, record.TransactionId);
    }

    public async Task<IReadOnlyList<GovernanceAuditRecord>> GetByTransactionIdAsync(string transactionId, CancellationToken cancellationToken = default)
    {
        const string sql = """
            SELECT * FROM governance_audit_records
            WHERE transaction_id = @TransactionId
            ORDER BY evaluated_at_utc DESC
            """;

<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new SqlCommand(sql, conn);
========
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
        cmd.Parameters.AddWithValue("@TransactionId", transactionId);

        return await ReadRecordsAsync(cmd, cancellationToken);
    }

    public async Task<GovernanceAuditRecord?> GetByEvaluationIdAsync(string evaluationId, CancellationToken cancellationToken = default)
    {
        const string sql = "SELECT * FROM governance_audit_records WHERE evaluation_id = @EvaluationId";

<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new SqlCommand(sql, conn);
========
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
        cmd.Parameters.AddWithValue("@EvaluationId", evaluationId);

        var records = await ReadRecordsAsync(cmd, cancellationToken);
        return records.FirstOrDefault();
    }

    public async Task<IReadOnlyList<GovernanceAuditRecord>> GetRecentAsync(int count = 100, CancellationToken cancellationToken = default)
    {
        const string sql = """
            SELECT TOP (@Count) * FROM governance_audit_records
            ORDER BY evaluated_at_utc DESC
            """;

<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new SqlCommand(sql, conn);
========
        await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
        cmd.Parameters.AddWithValue("@Count", count);

        return await ReadRecordsAsync(cmd, cancellationToken);
    }

<<<<<<<< HEAD:KoreNet.Governance/Audit/SqlGovernanceAuditPersistence.cs
    private static async Task<List<GovernanceAuditRecord>> ReadRecordsAsync(SqlCommand cmd, CancellationToken ct)
========
    private static async Task<List<GovernanceAuditRecord>> ReadRecordsAsync(Microsoft.Data.SqlClient.SqlCommand cmd, CancellationToken ct)
>>>>>>>> origin/main:KoreNet.API/Data/SqlServerGovernanceAuditPersistence.cs
    {
        var records = new List<GovernanceAuditRecord>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        while (await reader.ReadAsync(ct))
        {
            records.Add(new GovernanceAuditRecord
            {
                Id = reader.GetInt64(reader.GetOrdinal("id")),
                EvaluationId = reader.GetString(reader.GetOrdinal("evaluation_id")),
                TransactionId = reader.GetString(reader.GetOrdinal("transaction_id")),
                CorrelationId = reader.GetString(reader.GetOrdinal("correlation_id")),
                OperationType = reader.GetString(reader.GetOrdinal("operation_type")),
                Decision = (KoreNet.Governance.Enums.GovernanceDecision)reader.GetInt32(reader.GetOrdinal("decision")),
                Allowed = reader.GetBoolean(reader.GetOrdinal("allowed")),
                ReasonCode = reader.GetString(reader.GetOrdinal("reason_code")),
                Severity = (KoreNet.Governance.Enums.GovernanceSeverity)reader.GetInt32(reader.GetOrdinal("severity")),
                BankingLayerResultsJson = reader.GetString(reader.GetOrdinal("banking_layer_results_json")),
                OmegaLayerResultsJson = reader.GetString(reader.GetOrdinal("omega_layer_results_json")),
                ConditionsJson = reader.GetString(reader.GetOrdinal("conditions_json")),
                TransactionContextJson = reader.GetString(reader.GetOrdinal("transaction_context_json")),
                PayloadHash = reader.GetString(reader.GetOrdinal("payload_hash")),
                MerkleRoot = reader.IsDBNull(reader.GetOrdinal("merkle_root")) ? null : reader.GetString(reader.GetOrdinal("merkle_root")),
                EvaluationDurationMs = reader.GetDouble(reader.GetOrdinal("evaluation_duration_ms")),
                Currency = reader.GetString(reader.GetOrdinal("currency")),
                Amount = reader.GetDecimal(reader.GetOrdinal("amount")),
                IsRevalidation = reader.GetBoolean(reader.GetOrdinal("is_revalidation")),
                ActorUserId = reader.IsDBNull(reader.GetOrdinal("actor_user_id")) ? null : reader.GetString(reader.GetOrdinal("actor_user_id")),
                ActorServiceId = reader.IsDBNull(reader.GetOrdinal("actor_service_id")) ? null : reader.GetString(reader.GetOrdinal("actor_service_id")),
                EvaluatedBy = reader.GetString(reader.GetOrdinal("evaluated_by")),
                EvaluatedAtUtc = reader.GetFieldValue<DateTimeOffset>(reader.GetOrdinal("evaluated_at_utc")),
                CreatedAtUtc = reader.GetFieldValue<DateTimeOffset>(reader.GetOrdinal("created_at_utc"))
            });
        }

        return records;
    }
}
