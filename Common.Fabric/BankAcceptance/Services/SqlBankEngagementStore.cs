using System.Text.Json;
using System.Text.Json.Serialization;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.BankAcceptance.Services;

/// <summary>
/// Durable SQL implementation of <see cref="IBankEngagementStore"/>. The
/// engagement record is stored as serialized JSON in <c>gbaaf_engagements</c>,
/// with indexed <c>institution_id</c> and <c>state</c> columns for the list
/// queries. The JSON payload is the source of truth; the index columns are
/// projections kept in lock-step inside the same upsert.
/// </summary>
public sealed class SqlBankEngagementStore : IBankEngagementStore
{
    private static readonly JsonSerializerOptions SerializerOptions = new()
    {
        Converters = { new JsonStringEnumConverter() },
    };

    private readonly string _connectionString;
    private readonly ILogger<SqlBankEngagementStore> _logger;

    public SqlBankEngagementStore(
        string connectionString,
        ILogger<SqlBankEngagementStore> logger)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(connectionString);
        _connectionString = connectionString;
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>Creates the engagement table and indexes when absent.</summary>
    public async Task EnsureTablesExistAsync(CancellationToken ct = default)
    {
        const string sql = """
            IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'gbaaf_engagements')
            CREATE TABLE dbo.gbaaf_engagements (
                engagement_id   nvarchar(128)  NOT NULL PRIMARY KEY,
                institution_id  nvarchar(256)  NOT NULL,
                state           nvarchar(64)   NOT NULL,
                engagement_json nvarchar(max)  NOT NULL,
                updated_at      datetime2      NOT NULL DEFAULT SYSUTCDATETIME()
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_gbaaf_eng_institution')
            CREATE INDEX ix_gbaaf_eng_institution
                ON dbo.gbaaf_engagements (institution_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_gbaaf_eng_state')
            CREATE INDEX ix_gbaaf_eng_state
                ON dbo.gbaaf_engagements (state);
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
            _logger.LogDebug("GBAAF DDL raced a concurrent replica ({Error}) — verifying", ex.Number);
        }

        // Fail closed on actual absence: the verify read proves the table
        // exists rather than assuming the catch above meant success.
        await using var verify = new SqlConnection(_connectionString);
        await verify.OpenAsync(ct);
        await using var check = new SqlCommand(
            "SELECT COUNT(*) FROM dbo.gbaaf_engagements", verify);
        await check.ExecuteScalarAsync(ct);
        _logger.LogInformation("GBAAF engagement table verified");
    }

    public async Task<BankEngagement?> GetAsync(string engagementId, CancellationToken ct = default)
    {
        const string sql =
            "SELECT engagement_json FROM dbo.gbaaf_engagements WHERE engagement_id = @Id";

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("@Id", engagementId);

        var json = await command.ExecuteScalarAsync(ct) as string;
        return json is null
            ? null
            : JsonSerializer.Deserialize<BankEngagement>(json, SerializerOptions);
    }

    public async Task SaveAsync(BankEngagement engagement, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(engagement);

        const string sql = """
            MERGE dbo.gbaaf_engagements AS t
            USING (SELECT @Id AS engagement_id) AS s ON t.engagement_id = s.engagement_id
            WHEN MATCHED THEN UPDATE SET
                institution_id  = @InstitutionId,
                state           = @State,
                engagement_json = @Json,
                updated_at      = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT
                (engagement_id, institution_id, state, engagement_json)
                VALUES (@Id, @InstitutionId, @State, @Json);
            """;

        var json = JsonSerializer.Serialize(engagement, SerializerOptions);

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("@Id", engagement.EngagementId);
        command.Parameters.AddWithValue("@InstitutionId", engagement.InstitutionId);
        command.Parameters.AddWithValue("@State", engagement.CurrentState.ToString());
        command.Parameters.AddWithValue("@Json", json);
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<BankEngagement>> ListByStateAsync(
        AcceptanceLifecycleState state, CancellationToken ct = default)
    {
        const string sql =
            "SELECT engagement_json FROM dbo.gbaaf_engagements WHERE state = @State ORDER BY engagement_id";

        return await QueryAsync(sql, ("@State", state.ToString()), ct);
    }

    public async Task<IReadOnlyList<BankEngagement>> ListByInstitutionAsync(
        string institutionId, CancellationToken ct = default)
    {
        const string sql =
            "SELECT engagement_json FROM dbo.gbaaf_engagements WHERE institution_id = @InstitutionId ORDER BY engagement_id";

        return await QueryAsync(sql, ("@InstitutionId", institutionId), ct);
    }

    private async Task<IReadOnlyList<BankEngagement>> QueryAsync(
        string sql, (string Name, string Value) parameter, CancellationToken ct)
    {
        var results = new List<BankEngagement>();

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue(parameter.Name, parameter.Value);

        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var engagement = JsonSerializer.Deserialize<BankEngagement>(
                reader.GetString(0), SerializerOptions);
            if (engagement is not null)
                results.Add(engagement);
        }

        return results;
    }
}
