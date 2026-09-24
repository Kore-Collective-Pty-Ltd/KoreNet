using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace Common.Fabric.Audit
{
    /// <summary>
    /// Persists encrypted audit entries to the PostgreSQL audit_trail table.
    /// Schema: id UUID DEFAULT gen_random_uuid(), action TEXT, encrypted_payload TEXT,
    ///          trace_id TEXT, created_at TIMESTAMPTZ DEFAULT now()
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
                INSERT INTO audit_trail (action, encrypted_payload, trace_id)
                VALUES (@action, @payload, @traceId)
                """;

            try
            {
                await using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();
                await using var cmd = new NpgsqlCommand(sql, conn);
                cmd.Parameters.AddWithValue("@action", action);
                cmd.Parameters.AddWithValue("@payload", encryptedPayload);
                cmd.Parameters.AddWithValue("@traceId", traceId);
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
