using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace Common.Fabric.Audit
{
    /// <summary>
    /// Persists encrypted audit entries to the PostgreSQL audit_trail table.
    /// Schema (public.audit_trail): id TEXT, action TEXT, entity_id TEXT,
    ///          details TEXT, module TEXT, timestamp TEXT — shared with the
    ///          Python infrastructure writers (korenet_infrastructure).
    /// </summary>
    public sealed class NpgsqlAuditPersistence : IAuditPersistence
    {
        private readonly string _connectionString;
        private readonly ILogger<NpgsqlAuditPersistence> _logger;

        public NpgsqlAuditPersistence(IConfiguration configuration,
                                      ILogger<NpgsqlAuditPersistence> logger)
        {
            _connectionString = configuration.GetConnectionString("FabricDb")
                ?? throw new InvalidOperationException(
                    "ConnectionStrings:FabricDb is required for audit persistence.");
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
                await using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();
                await using var cmd = new NpgsqlCommand(sql, conn);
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
}
