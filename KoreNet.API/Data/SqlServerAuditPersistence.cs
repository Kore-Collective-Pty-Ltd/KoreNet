using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Data;

/// <summary>
/// Azure SQL twin of <c>Common.Fabric.Audit.NpgsqlAuditPersistence</c> — same
/// <c>audit_trail</c> schema (id, action, entity_id, details, module,
/// timestamp), same "log but never break the caller" posture. Registered ahead
/// of <c>AddCommonFabric</c>'s TryAdd so it wins under the SqlServer provider.
/// </summary>
public sealed class SqlServerAuditPersistence : global::Common.Fabric.Audit.IAuditPersistence
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerAuditPersistence> _logger;

    public SqlServerAuditPersistence(IConfiguration configuration,
                                     ILogger<SqlServerAuditPersistence> logger)
    {
        _connectionString = global::Fabric.Data.DependencyInjection
                .ResolveFabricDbConnectionString(configuration, "sqlserver")
            ?? throw new InvalidOperationException(
                "A SQL Server FabricDb connection string is required for audit persistence.");
        _logger = logger;
    }

    public async Task PersistAsync(string action, string encryptedPayload, string traceId)
    {
        const string sql = """
            INSERT INTO audit_trail (id, action, entity_id, details, module, [timestamp])
            VALUES (@id, @action, @entityId, @details, @module, @timestamp)
            """;

        try
        {
            await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@id", Guid.NewGuid().ToString());
            cmd.Parameters.AddWithValue("@action", action);
            cmd.Parameters.AddWithValue("@entityId", traceId);
            cmd.Parameters.AddWithValue("@details", encryptedPayload);
            cmd.Parameters.AddWithValue("@module", "common-fabric");
            cmd.Parameters.AddWithValue("@timestamp", DateTime.UtcNow.ToString("O"));
            await cmd.ExecuteNonQueryAsync();
        }
        catch (Exception ex)
        {
            // Log but do not rethrow — audit persistence must never break the caller
            _logger.LogError(ex,
                "Audit persistence failed for traceId={TraceId} action={Action}",
                traceId, action);
        }
    }
}
