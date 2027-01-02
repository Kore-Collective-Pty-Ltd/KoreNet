using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.Persistence;

public sealed class SqlJsonStateStore
{
    private const string TableName = "fabric_json_state_store";
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;

    private SqlJsonStateStore(string connectionString)
    {
        _connectionString = connectionString;
    }

    public static SqlJsonStateStore? TryCreate(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        var connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb");
        if (string.IsNullOrWhiteSpace(connectionString) || connectionString.StartsWith("${", StringComparison.Ordinal) || connectionString.StartsWith("#{", StringComparison.Ordinal))
        {
            connectionString = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb")
                ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");
        }

        return string.IsNullOrWhiteSpace(connectionString) ? null : new SqlJsonStateStore(connectionString);
    }

    public async Task<T?> LoadAsync<T>(string stateKey, JsonSerializerOptions serializerOptions, CancellationToken cancellationToken)
    {
        await EnsureTableExistsAsync(cancellationToken);

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        const string sql = """
            SELECT TOP 1 payload
            FROM fabric_json_state_store
            WHERE state_key = @state_key
            """;

        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("state_key", stateKey);

        var payload = await command.ExecuteScalarAsync(cancellationToken) as string;
        return string.IsNullOrWhiteSpace(payload)
            ? default
            : JsonSerializer.Deserialize<T>(payload, serializerOptions);
    }

    public async Task SaveAsync<T>(string stateKey, T state, JsonSerializerOptions serializerOptions, CancellationToken cancellationToken)
    {
        await EnsureTableExistsAsync(cancellationToken);

        var payload = JsonSerializer.Serialize(state, serializerOptions);

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        const string sql = """
            MERGE fabric_json_state_store AS t
            USING (SELECT @state_key AS state_key) AS s ON t.state_key = s.state_key
            WHEN MATCHED THEN UPDATE SET payload = @payload, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (state_key, payload, updated_at)
                VALUES (@state_key, @payload, SYSUTCDATETIME());
            """;

        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("state_key", stateKey);
        command.Parameters.AddWithValue("payload", payload);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private async Task EnsureTableExistsAsync(CancellationToken cancellationToken)
    {
        if (_initialized)
        {
            return;
        }

        await _initializationGate.WaitAsync(cancellationToken);
        try
        {
            if (_initialized)
            {
                return;
            }

            const string sql = """
                IF OBJECT_ID(N'dbo.fabric_json_state_store', N'U') IS NULL
                CREATE TABLE dbo.fabric_json_state_store (
                    state_key NVARCHAR(450) NOT NULL PRIMARY KEY,
                    payload NVARCHAR(MAX) NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """;

            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(sql, connection);
            await command.ExecuteNonQueryAsync(cancellationToken);

            _initialized = true;
        }
        finally
        {
            _initializationGate.Release();
        }
    }
}
