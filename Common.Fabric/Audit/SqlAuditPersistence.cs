using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Audit
{
    /// <summary>
    /// Persists encrypted audit entries to the SQL Server audit_trail table —
    /// the SqlServer implementation of <see cref="IAuditPersistence"/>.
    /// Schema: fabric.sql_audit_trail — id UNIQUEIDENTIFIER DEFAULT NEWID(),
    ///         action NVARCHAR(MAX), encrypted_payload NVARCHAR(MAX),
    ///         trace_id NVARCHAR(MAX), created_at DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET().
    ///         Owner repair 2026-12-25: the bare audit_trail name resolves through a dbo
    ///         synonym into the incompatible fabric.audit_trail table — every insert
    ///         would silently fail. The dedicated table is schema-qualified.
    /// </summary>
    public sealed class SqlAuditPersistence : IAuditPersistence
    {
        private readonly string _connectionString;
        private readonly ILogger<SqlAuditPersistence> _logger;

        public SqlAuditPersistence(IConfiguration configuration,
                                   ILogger<SqlAuditPersistence> logger)
        {
            _connectionString = configuration.GetConnectionString("FabricSqlDb")
                ?? configuration.GetConnectionString("FabricDb")
                ?? throw new InvalidOperationException(
                    "ConnectionStrings:FabricDb is required for audit persistence.");
            _logger = logger;
        }

        public async Task PersistAsync(string action, string encryptedPayload, string traceId)
        {
            const string sql = """
                INSERT INTO fabric.sql_audit_trail (action, encrypted_payload, trace_id)
                VALUES (@action, @payload, @traceId)
                """;

            try
            {
                await using var conn = new SqlConnection(_connectionString);
                await conn.OpenAsync();
                await using var cmd = new SqlCommand(sql, conn);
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
