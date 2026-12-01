using System.Text.Json;
using Common.Fabric.PaymentConfirmation.Interfaces;
using Common.Fabric.PaymentConfirmation.Models;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.PaymentConfirmation.Services;

/// <summary>
/// Durable SQL Server implementation of <see cref="IPaymentEvidenceStore"/> —
/// the Universal ACK Registry backing store. Records and observation dedupe
/// keys survive restarts and are shared across replicas.
///
/// Two tables:
///   pcf_payment_records      — one immutable-state JSON document per payment
///   pcf_payment_observations — append-only (record_key, observation_id) dedupe
///
/// SaveAsync is atomic: the observation row and the record upsert commit in
/// one transaction, so a crash cannot leave a dedupe marker without its record
/// (or vice versa). A duplicate observation_id returns false without touching
/// the record — the same idempotency contract as the in-memory store.
/// </summary>
public sealed class SqlPaymentEvidenceStore : IPaymentEvidenceStore
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    };

    private readonly string _connectionString;
    private readonly ILogger<SqlPaymentEvidenceStore> _logger;

    public SqlPaymentEvidenceStore(
        string connectionString,
        ILogger<SqlPaymentEvidenceStore> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>Create the registry tables if absent. Called once at startup.</summary>
    public async Task EnsureTablesExistAsync(CancellationToken ct = default)
    {
        const string sql = @"
            IF OBJECT_ID(N'dbo.pcf_payment_records', N'U') IS NULL
            CREATE TABLE dbo.pcf_payment_records (
                record_key   NVARCHAR(256) NOT NULL PRIMARY KEY,
                record_json  NVARCHAR(MAX) NOT NULL,
                updated_at   DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
            );
            IF OBJECT_ID(N'dbo.pcf_payment_observations', N'U') IS NULL
            CREATE TABLE dbo.pcf_payment_observations (
                record_key     NVARCHAR(256) NOT NULL,
                observation_id NVARCHAR(256) NOT NULL,
                recorded_at    DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
                CONSTRAINT pk_pcf_payment_observations PRIMARY KEY (record_key, observation_id)
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_pcf_obs_record_key')
                CREATE INDEX ix_pcf_obs_record_key ON dbo.pcf_payment_observations(record_key);";

        try
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(ct);
            await using var command = new SqlCommand(sql, connection);
            await command.ExecuteNonQueryAsync(ct);
        }
        catch (SqlException ex) when (ex.Number is 2714 or 1913)
        {
            // Replica race: another pod passed the existence check and created
            // the table/index first. 2714 = object exists, 1913 = index exists —
            // both mean the DDL already landed, so this is not a failure.
        }

        // Fail closed on actual absence: the verify read proves the table
        // exists rather than assuming the catch above meant success.
        await using var verify = new SqlConnection(_connectionString);
        await verify.OpenAsync(ct);
        await using var check = new SqlCommand(
            "SELECT COUNT(*) FROM dbo.pcf_payment_records", verify);
        await check.ExecuteScalarAsync(ct);
    }

    public async Task<PaymentConfirmationRecord?> GetAsync(
        PaymentReference reference, CancellationToken ct = default)
    {
        var key = InMemoryPaymentEvidenceStore.KeyOf(reference);
        const string sql =
            "SELECT record_json FROM dbo.pcf_payment_records WHERE record_key = @Key";

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("@Key", key);

        var json = await command.ExecuteScalarAsync(ct) as string;
        if (json is null)
            return null;

        return JsonSerializer.Deserialize<PaymentConfirmationRecord>(json, JsonOptions);
    }

    public async Task<bool> SaveAsync(
        PaymentConfirmationRecord record, string observationId, CancellationToken ct = default)
    {
        var key = InMemoryPaymentEvidenceStore.KeyOf(record.Reference);
        var json = JsonSerializer.Serialize(record, JsonOptions);

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = (SqlTransaction)await connection
            .BeginTransactionAsync(ct).ConfigureAwait(false);

        try
        {
            // Dedupe marker first: PK violation means this observation was
            // already recorded — idempotent no-op, record untouched.
            const string insertObs = @"
                INSERT INTO dbo.pcf_payment_observations (record_key, observation_id)
                VALUES (@Key, @ObsId)";
            await using (var obsCmd = new SqlCommand(insertObs, connection, transaction))
            {
                obsCmd.Parameters.AddWithValue("@Key", key);
                obsCmd.Parameters.AddWithValue("@ObsId", observationId);
                try
                {
                    await obsCmd.ExecuteNonQueryAsync(ct);
                }
                catch (SqlException ex) when (ex.Number is 2627 or 2601)
                {
                    await transaction.RollbackAsync(ct);
                    return false;
                }
            }

            const string upsert = @"
                MERGE dbo.pcf_payment_records AS t
                USING (SELECT @Key AS record_key) AS s ON t.record_key = s.record_key
                WHEN MATCHED THEN UPDATE SET record_json = @Json, updated_at = SYSUTCDATETIME()
                WHEN NOT MATCHED THEN INSERT (record_key, record_json)
                    VALUES (@Key, @Json);";
            await using (var recCmd = new SqlCommand(upsert, connection, transaction))
            {
                recCmd.Parameters.AddWithValue("@Key", key);
                recCmd.Parameters.AddWithValue("@Json", json);
                await recCmd.ExecuteNonQueryAsync(ct);
            }

            await transaction.CommitAsync(ct);
            return true;
        }
        catch
        {
            await transaction.RollbackAsync(ct);
            throw;
        }
    }
}
