using System.Data.Common;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using KoreNet.Common.Persistence;

namespace KoreOps.Module.Services;

public sealed class KoreOpsPostgresHealthCheck(DbDataSource dataSource, ILogger<KoreOpsPostgresHealthCheck> logger) : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            await using var connection = await dataSource.OpenConnectionAsync(cancellationToken);
            await using var command = connection.CreateCommand();
            command.CommandText = """
                  SELECT TOP 0 id, updated_at, kore_id, uetr, core_status, kore_status, amount, currency,
                      beneficiary_name, beneficiary_account, beneficiary_bic
                  FROM persistence.transactions;
                  SELECT TOP 0 sync_status, updated_at, service_name FROM persistence.uetr_sync_ledger;
                  SELECT TOP 0 current_state, service_name FROM persistence.uv_sync_ledger;
                  SELECT TOP 0 rail_name, is_synced, service_name FROM persistence.rail_sync_ledger;
                  SELECT TOP 0 drift_score, unreconciled_count, updated_at, service_name FROM persistence.ledger_sync_status;
                """;
            await command.ExecuteNonQueryAsync(cancellationToken);
            return HealthCheckResult.Healthy("Azure SQL lookup schema is accessible.");
        }
        catch (Exception exception)
        {
            logger.LogError("KoreOps SQL readiness failed: {ErrorType}", exception.GetType().Name);
            return HealthCheckResult.Unhealthy("Azure SQL lookup schema is unavailable.");
        }
    }
}
