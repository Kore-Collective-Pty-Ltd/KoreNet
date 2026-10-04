using System.Data.Common;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreOps.Module.Services;

public sealed class KoreOpsPostgresHealthCheck(DbDataSource dataSource, ILogger<KoreOpsPostgresHealthCheck> logger) : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            await using var connection = await dataSource.OpenConnectionAsync(cancellationToken);
            await using var command = connection.CreateCommand();
            var s = KoreDb.IsSqlServer(KoreDb.Provider()) ? "persistence" : "public";
            var top = KoreDb.IsSqlServer(KoreDb.Provider()) ? "TOP 0" : "";
            var lim = KoreDb.IsSqlServer(KoreDb.Provider()) ? "" : " LIMIT 0";
            command.CommandText = $@"
                  SELECT {top} id, updated_at, kore_id, uetr, core_status, kore_status, amount, currency,
                      beneficiary_name, beneficiary_account, beneficiary_bic
                  FROM {s}.transactions{lim};
                  SELECT {top} sync_status, updated_at, service_name FROM {s}.uetr_sync_ledger{lim};
                  SELECT {top} current_state, service_name FROM {s}.uv_sync_ledger{lim};
                  SELECT {top} rail_name, is_synced, service_name FROM {s}.rail_sync_ledger{lim};
                  SELECT {top} drift_score, unreconciled_count, updated_at, service_name FROM {s}.ledger_sync_status{lim};
                ";
            await command.ExecuteNonQueryAsync(cancellationToken);
            return HealthCheckResult.Healthy("Azure PostgreSQL lookup schema is accessible.");
        }
        catch (Exception exception)
        {
            logger.LogError("KoreOps PostgreSQL readiness failed: {ErrorType}", exception.GetType().Name);
            return HealthCheckResult.Unhealthy("Azure PostgreSQL lookup schema is unavailable.");
        }
    }
}