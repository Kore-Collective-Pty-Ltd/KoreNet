using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Common.Fabric.Audit
{
    /// <summary>
    /// Persists encrypted audit entries to the Azure SQL audit_trail table.
    /// Schema (fabric.audit_trail): id, action, entity_id,
    ///          details, module, timestamp — shared with the
    ///          Python infrastructure writers (korenet_infrastructure).
    /// </summary>
    public sealed class SqlAuditPersistence : IAuditPersistence
    {
        private readonly string _connectionString;
        private readonly ILogger<SqlAuditPersistence> _logger;

        public SqlAuditPersistence(IConfiguration configuration,
                                      ILogger<SqlAuditPersistence> logger)
        {
            _connectionString = KoreDb.ResolveConnectionString(configuration, "FabricDb")
                ?? throw new InvalidOperationException(
                    "A FabricDb connection string for the active provider is required for audit " +
                    "persistence (ConnectionStrings:FabricDb / ConnectionStrings:FabricSqlDb / " +
                    "KORENET_SQL_CONNECTION_STRING).");
            _logger = logger;
        }

        public async Task PersistAsync(string action, string encryptedPayload, string traceId)
        {
            const string sql = """
                INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
                VALUES (@id, @action, @entityId, @details, @module, @timestamp)
                """;

            try
            {
                await using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
                cmd.AddParam("@id", Guid.NewGuid().ToString());
                cmd.AddParam("@action", action);
                cmd.AddParam("@entityId", traceId);
                cmd.AddParam("@details", encryptedPayload);
                cmd.AddParam("@module", "common-fabric");
                cmd.AddParam("@timestamp", DateTime.UtcNow.ToString("O"));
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
}
