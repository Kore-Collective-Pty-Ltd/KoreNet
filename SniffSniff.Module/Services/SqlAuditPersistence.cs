using Common.Fabric.Audit;
using Microsoft.Data.SqlClient;

namespace SniffSniff.Module.Services;

/// <summary>
/// Durable SQL audit persistence for SniffSniff operational evidence. Entries use the
/// canonical Fabric audit table and failures are logged without disrupting telemetry flow.
/// </summary>
public sealed class SniffSniffSqlAuditPersistence : IAuditPersistence
{
    private readonly string _connectionString;
    private readonly ILogger<SniffSniffSqlAuditPersistence> _logger;

    public SniffSniffSqlAuditPersistence(IConfiguration configuration, ILogger<SniffSniffSqlAuditPersistence> logger)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration.GetConnectionString("SniffSniffDb")
            ?? throw new InvalidOperationException("A SQL connection string is required for durable SniffSniff audit persistence.");
        _logger = logger;
    }

    public async Task PersistAsync(string action, string encryptedPayload, string traceId)
    {
        const string sql = """
            INSERT INTO fabric.audit_trail (id, action, entity_id, details, module, [timestamp])
            VALUES (@id, @action, @entityId, @details, @module, @timestamp)
            """;

        try
        {
            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@id", Guid.NewGuid().ToString());
            cmd.Parameters.AddWithValue("@action", action);
            cmd.Parameters.AddWithValue("@entityId", traceId);
            cmd.Parameters.AddWithValue("@details", encryptedPayload);
            cmd.Parameters.AddWithValue("@module", "sniffsniff");
            cmd.Parameters.AddWithValue("@timestamp", DateTime.UtcNow.ToString("O"));
            await cmd.ExecuteNonQueryAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SniffSniff audit persistence failed for traceId={TraceId} action={Action}", traceId, action);
        }
    }
}
