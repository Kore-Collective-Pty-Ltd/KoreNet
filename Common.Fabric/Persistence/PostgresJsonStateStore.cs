using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Common.Fabric.Persistence;

internal sealed class PostgresJsonStateStore
{
    private const string TableName = "fabric_json_state_store";
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;

    private PostgresJsonStateStore(string connectionString)
    {
        _connectionString = connectionString;
    }

    public static PostgresJsonStateStore? TryCreate(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        var connectionString = configuration.GetConnectionString("FabricDb");
        if (string.IsNullOrWhiteSpace(connectionString) || connectionString.StartsWith("${", StringComparison.Ordinal) || connectionString.StartsWith("#{", StringComparison.Ordinal))
        {
            connectionString = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
        }

        return string.IsNullOrWhiteSpace(connectionString) ? null : new PostgresJsonStateStore(connectionString);
    }

    public async Task<T?> LoadAsync<T>(string stateKey, JsonSerializerOptions serializerOptions, CancellationToken cancellationToken)
    {
        await EnsureTableExistsAsync(cancellationToken);

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);

        const string sql = """
            SELECT payload
            FROM fabric_json_state_store
            WHERE state_key = @state_key
            LIMIT 1
            """;

        await using var command = connection.Command(KoreDb.Sql(sql, null, null));
        command.AddParam("state_key", stateKey);

        var payload = await command.ExecuteScalarAsync(cancellationToken) as string;
        return string.IsNullOrWhiteSpace(payload)
            ? default
            : JsonSerializer.Deserialize<T>(payload, serializerOptions);
    }

    public async Task SaveAsync<T>(string stateKey, T state, JsonSerializerOptions serializerOptions, CancellationToken cancellationToken)
    {
        await EnsureTableExistsAsync(cancellationToken);

        var payload = JsonSerializer.Serialize(state, serializerOptions);

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);

        var sql = KoreDb.IsSqlServer(KoreDb.Provider())
            ? """
            MERGE dbo.fabric_json_state_store AS t
            USING (SELECT @state_key AS state_key, @payload AS payload) AS s
            ON t.state_key = s.state_key
            WHEN MATCHED THEN UPDATE SET payload = s.payload, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (state_key, payload, updated_at)
                VALUES (s.state_key, s.payload, SYSUTCDATETIME());
            """
            : """
            INSERT INTO fabric_json_state_store (state_key, payload, updated_at)
            VALUES (@state_key, CAST(@payload AS jsonb), NOW())
            ON CONFLICT (state_key) DO UPDATE
            SET payload = EXCLUDED.payload,
                updated_at = NOW()
            """;

        await using var command = connection.Command(sql);
        command.AddParam("state_key", stateKey);
        command.AddParam("payload", payload);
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

            var sql = KoreDb.IsSqlServer(KoreDb.Provider())
                ? """
                IF OBJECT_ID(N'dbo.fabric_json_state_store', 'U') IS NULL
                CREATE TABLE dbo.fabric_json_state_store (
                    state_key nvarchar(450) NOT NULL PRIMARY KEY,
                    payload nvarchar(max) NOT NULL,
                    updated_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """
                : """
                CREATE TABLE IF NOT EXISTS fabric_json_state_store (
                    state_key TEXT PRIMARY KEY,
                    payload JSONB NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """;

            await using var connection = KoreDb.CreateResolved(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = connection.Command(sql);
            await command.ExecuteNonQueryAsync(cancellationToken);

            _initialized = true;
        }
        finally
        {
            _initializationGate.Release();
        }
    }
}