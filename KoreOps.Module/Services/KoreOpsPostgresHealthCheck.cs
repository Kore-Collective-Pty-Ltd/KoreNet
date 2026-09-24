using Microsoft.Extensions.Diagnostics.HealthChecks;
using Npgsql;

namespace KoreOps.Module.Services;

public sealed class KoreOpsPostgresHealthCheck(NpgsqlDataSource dataSource, ILogger<KoreOpsPostgresHealthCheck> logger) : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            await using var connection = await dataSource.OpenConnectionAsync(cancellationToken);
            await using var command = connection.CreateCommand();
            command.CommandText = """
                  SELECT id, updated_at, kore_id, uetr, core_status, kore_status, amount, currency,
                      beneficiary_name, beneficiary_account, beneficiary_bic
                  FROM public.transactions LIMIT 0;
                  SELECT sync_status, updated_at, service_name FROM public.uetr_sync_ledger LIMIT 0;
                  SELECT current_state, service_name FROM public.uv_sync_ledger LIMIT 0;
                  SELECT rail_name, is_synced, service_name FROM public.rail_sync_ledger LIMIT 0;
                  SELECT drift_score, unreconciled_count, updated_at, service_name FROM public.ledger_sync_status LIMIT 0;
                """;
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