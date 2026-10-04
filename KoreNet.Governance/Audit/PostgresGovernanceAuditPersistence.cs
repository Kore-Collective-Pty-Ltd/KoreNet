using System.Text.Json;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.Governance.Audit;

/// <summary>
/// PostgreSQL-backed governance audit record persistence.
/// Uses Dapper for direct SQL operations against Azure Database for PostgreSQL.
/// </summary>
public sealed class PostgresGovernanceAuditPersistence : IGovernanceAuditPersistence
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresGovernanceAuditPersistence> _logger;

    public PostgresGovernanceAuditPersistence(string connectionString, ILogger<PostgresGovernanceAuditPersistence> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task PersistAuditRecordAsync(GovernanceAuditRecord record, CancellationToken cancellationToken = default)
    {
        const string sql = """
            INSERT INTO governance_audit_records (
                evaluation_id, transaction_id, correlation_id, operation_type,
                decision, allowed, reason_code, severity,
                banking_layer_results_json, omega_layer_results_json, conditions_json,
                transaction_context_json, payload_hash, merkle_root,
                evaluation_duration_ms, currency, amount, is_revalidation,
                actor_user_id, actor_service_id, evaluated_by,
                evaluated_at_utc, created_at_utc
            ) VALUES (
                @EvaluationId, @TransactionId, @CorrelationId, @OperationType,
                @Decision, @Allowed, @ReasonCode, @Severity,
                @BankingLayerResultsJson::jsonb, @OmegaLayerResultsJson::jsonb, @ConditionsJson::jsonb,
                @TransactionContextJson::jsonb, @PayloadHash, @MerkleRoot,
                @EvaluationDurationMs, @Currency, @Amount, @IsRevalidation,
                @ActorUserId, @ActorServiceId, @EvaluatedBy,
                @EvaluatedAtUtc, @CreatedAtUtc
            )
            ON CONFLICT (evaluation_id) DO NOTHING
            """;

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(cancellationToken);

        await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
        cmd.AddParam("@EvaluationId", record.EvaluationId);
        cmd.AddParam("@TransactionId", record.TransactionId);
        cmd.AddParam("@CorrelationId", record.CorrelationId);
        cmd.AddParam("@OperationType", record.OperationType);
        cmd.AddParam("@Decision", (int)record.Decision);
        cmd.AddParam("@Allowed", record.Allowed);
        cmd.AddParam("@ReasonCode", record.ReasonCode);
        cmd.AddParam("@Severity", (int)record.Severity);
        cmd.AddParam("@BankingLayerResultsJson", record.BankingLayerResultsJson);
        cmd.AddParam("@OmegaLayerResultsJson", record.OmegaLayerResultsJson);
        cmd.AddParam("@ConditionsJson", record.ConditionsJson);
        cmd.AddParam("@TransactionContextJson", record.TransactionContextJson);
        cmd.AddParam("@PayloadHash", record.PayloadHash);
        cmd.AddParam("@MerkleRoot", (object?)record.MerkleRoot ?? DBNull.Value);
        cmd.AddParam("@EvaluationDurationMs", record.EvaluationDurationMs);
        cmd.AddParam("@Currency", record.Currency);
        cmd.AddParam("@Amount", record.Amount);
        cmd.AddParam("@IsRevalidation", record.IsRevalidation);
        cmd.AddParam("@ActorUserId", (object?)record.ActorUserId ?? DBNull.Value);
        cmd.AddParam("@ActorServiceId", (object?)record.ActorServiceId ?? DBNull.Value);
        cmd.AddParam("@EvaluatedBy", record.EvaluatedBy);
        cmd.AddParam("@EvaluatedAtUtc", record.EvaluatedAtUtc);
        cmd.AddParam("@CreatedAtUtc", record.CreatedAtUtc);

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

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(cancellationToken);
        if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", cancellationToken))
        {
            return Array.Empty<GovernanceAuditRecord>();
        }

        await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
        cmd.AddParam("@TransactionId", transactionId);

        return await ReadRecordsAsync(cmd, cancellationToken);
    }

    public async Task<GovernanceAuditRecord?> GetByEvaluationIdAsync(string evaluationId, CancellationToken cancellationToken = default)
    {
        const string sql = "SELECT * FROM governance_audit_records WHERE evaluation_id = @EvaluationId";

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(cancellationToken);
        if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", cancellationToken))
        {
            return null;
        }

        await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
        cmd.AddParam("@EvaluationId", evaluationId);

        var records = await ReadRecordsAsync(cmd, cancellationToken);
        return records.FirstOrDefault();
    }

    public async Task<IReadOnlyList<GovernanceAuditRecord>> GetRecentAsync(int count = 100, CancellationToken cancellationToken = default)
    {
        const string sql = """
            SELECT * FROM governance_audit_records
            ORDER BY evaluated_at_utc DESC
            LIMIT @Count
            """;

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(cancellationToken);
        if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", cancellationToken))
        {
            return Array.Empty<GovernanceAuditRecord>();
        }

        await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
        cmd.AddParam("@Count", count);

        return await ReadRecordsAsync(cmd, cancellationToken);
    }

    private static async Task<List<GovernanceAuditRecord>> ReadRecordsAsync(DbCommand cmd, CancellationToken ct)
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
                Decision = (Enums.GovernanceDecision)reader.GetInt32(reader.GetOrdinal("decision")),
                Allowed = reader.GetBoolean(reader.GetOrdinal("allowed")),
                ReasonCode = reader.GetString(reader.GetOrdinal("reason_code")),
                Severity = (Enums.GovernanceSeverity)reader.GetInt32(reader.GetOrdinal("severity")),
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
