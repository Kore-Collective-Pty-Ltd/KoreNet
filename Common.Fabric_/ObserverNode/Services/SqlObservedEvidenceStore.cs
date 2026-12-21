using System.Text.Json;
using System.Text.Json.Serialization;
using Common.Fabric.ObserverNode.Interfaces;
using Common.Fabric.ObserverNode.Models;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ObserverNode.Services;

/// <summary>
/// Durable SQL implementation of <see cref="IObservedEvidenceStore"/>. Evidence
/// records are append-only JSON payloads in <c>obs_observed_evidence</c>; the
/// query fields (subject, observer, kind, provenance, captured instant) are
/// indexed projections written inside the same insert.
/// Append is idempotent on <c>observation_id</c>: an identical re-append returns
/// the stored record; a conflicting re-append fails closed.
/// </summary>
public sealed class SqlObservedEvidenceStore : IObservedEvidenceStore
{
    private static readonly JsonSerializerOptions SerializerOptions = new()
    {
        Converters = { new JsonStringEnumConverter() },
    };

    private readonly string _connectionString;
    private readonly ILogger<SqlObservedEvidenceStore> _logger;

    public SqlObservedEvidenceStore(
        string connectionString,
        ILogger<SqlObservedEvidenceStore> logger)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(connectionString);
        _connectionString = connectionString;
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>Creates the evidence table and indexes when absent.</summary>
    public async Task EnsureTablesExistAsync(CancellationToken ct = default)
    {
        const string sql = """
            IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'obs_observed_evidence')
            CREATE TABLE dbo.obs_observed_evidence (
                observation_id  nvarchar(128)  NOT NULL PRIMARY KEY,
                subject_ref     nvarchar(256)  NOT NULL,
                observer_id     nvarchar(128)  NOT NULL,
                kind            nvarchar(64)   NOT NULL,
                provenance      nvarchar(64)   NOT NULL,
                captured_at_utc datetime2      NOT NULL,
                evidence_json   nvarchar(max)  NOT NULL,
                received_at_utc datetime2      NOT NULL DEFAULT SYSUTCDATETIME()
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_obs_ev_subject')
            CREATE INDEX ix_obs_ev_subject
                ON dbo.obs_observed_evidence (subject_ref, captured_at_utc);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_obs_ev_observer')
            CREATE INDEX ix_obs_ev_observer
                ON dbo.obs_observed_evidence (observer_id, captured_at_utc);
            """;

        try
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(ct);
            await using var command = new SqlCommand(sql, connection);
            await command.ExecuteNonQueryAsync(ct);
        }
        catch (SqlException ex) when (ex.Number is 2714 or 1913)
        {
            // Replica race: another pod passed IF NOT EXISTS and created the
            // table/index first. 2714 = object exists, 1913 = index exists —
            // both mean the DDL already landed, so this is not a failure.
            _logger.LogDebug("Observer DDL raced a concurrent replica ({Error}) — verifying", ex.Number);
        }

        // Fail closed on actual absence: the verify read proves the table
        // exists rather than assuming the catch above meant success.
        await using var verify = new SqlConnection(_connectionString);
        await verify.OpenAsync(ct);
        await using var check = new SqlCommand(
            "SELECT COUNT(*) FROM dbo.obs_observed_evidence", verify);
        await check.ExecuteScalarAsync(ct);
        _logger.LogInformation("Observer evidence table verified");
    }

    public async Task<ObservedEvidence> AppendAsync(
        ObservedEvidence evidence, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(evidence);

        var json = JsonSerializer.Serialize(evidence, SerializerOptions);

        const string sql = """
            MERGE dbo.obs_observed_evidence AS t
            USING (SELECT @Id AS observation_id) AS s ON t.observation_id = s.observation_id
            WHEN NOT MATCHED THEN INSERT
                (observation_id, subject_ref, observer_id, kind, provenance,
                 captured_at_utc, evidence_json, received_at_utc)
                VALUES (@Id, @SubjectRef, @ObserverId, @Kind, @Provenance,
                        @CapturedAt, @Json, @ReceivedAt);
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using (var command = new SqlCommand(sql, connection))
        {
            command.Parameters.AddWithValue("@Id", evidence.ObservationId);
            command.Parameters.AddWithValue("@SubjectRef", evidence.SubjectRef);
            command.Parameters.AddWithValue("@ObserverId", evidence.ObserverId);
            command.Parameters.AddWithValue("@Kind", evidence.Kind.ToString());
            command.Parameters.AddWithValue("@Provenance", evidence.ProvenanceClass.ToString());
            command.Parameters.AddWithValue("@CapturedAt", evidence.CapturedAtUtc);
            command.Parameters.AddWithValue("@Json", json);
            command.Parameters.AddWithValue("@ReceivedAt", evidence.ReceivedAtUtc);
            await command.ExecuteNonQueryAsync(ct);
        }

        // Idempotent-replay contract: identical re-append returns the stored
        // record; conflicting content under the same id fails closed.
        var stored = await GetByIdAsync(connection, evidence.ObservationId, ct);
        if (stored.Evidence is null)
            throw new InvalidOperationException(
                $"Observation '{evidence.ObservationId}' vanished after insert — " +
                "the store will not claim acceptance of evidence it cannot read back.");

        if (!string.Equals(stored.Json, json, StringComparison.Ordinal))
            throw new InvalidOperationException(
                $"Conflicting re-append for observation '{evidence.ObservationId}' — " +
                "the id is bound to different content; refusing rather than overwriting.");

        return stored.Evidence;
    }

    public async Task<IReadOnlyList<ObservedEvidence>> QueryAsync(
        ObservationQuery query, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(query);

        var sql = "SELECT evidence_json FROM dbo.obs_observed_evidence WHERE 1 = 1";
        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand { Connection = connection };

        if (query.SubjectRef is { Length: > 0 } subjectRef)
        {
            sql += " AND subject_ref = @SubjectRef";
            command.Parameters.AddWithValue("@SubjectRef", subjectRef);
        }
        if (query.ObserverId is { Length: > 0 } observerId)
        {
            sql += " AND observer_id = @ObserverId";
            command.Parameters.AddWithValue("@ObserverId", observerId);
        }
        if (query.Kind.HasValue)
        {
            sql += " AND kind = @Kind";
            command.Parameters.AddWithValue("@Kind", query.Kind.Value.ToString());
        }
        if (query.ProvenanceClass.HasValue)
        {
            sql += " AND provenance = @Provenance";
            command.Parameters.AddWithValue("@Provenance", query.ProvenanceClass.Value.ToString());
        }
        if (query.FromCapturedUtc.HasValue)
        {
            sql += " AND captured_at_utc >= @FromCaptured";
            command.Parameters.AddWithValue("@FromCaptured", query.FromCapturedUtc.Value);
        }
        if (query.ToCapturedUtc.HasValue)
        {
            sql += " AND captured_at_utc <= @ToCaptured";
            command.Parameters.AddWithValue("@ToCaptured", query.ToCapturedUtc.Value);
        }

        sql += " ORDER BY captured_at_utc, observation_id";
        command.CommandText = sql;

        var results = new List<ObservedEvidence>();
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var evidence = JsonSerializer.Deserialize<ObservedEvidence>(
                reader.GetString(0), SerializerOptions);
            if (evidence is not null)
                results.Add(evidence);
        }

        return results;
    }

    private static async Task<(ObservedEvidence? Evidence, string? Json)> GetByIdAsync(
        SqlConnection connection, string observationId, CancellationToken ct)
    {
        const string sql =
            "SELECT evidence_json FROM dbo.obs_observed_evidence WHERE observation_id = @Id";

        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("@Id", observationId);
        var json = await command.ExecuteScalarAsync(ct) as string;
        if (json is null)
            return (null, null);
        return (JsonSerializer.Deserialize<ObservedEvidence>(json, SerializerOptions), json);
    }
}
