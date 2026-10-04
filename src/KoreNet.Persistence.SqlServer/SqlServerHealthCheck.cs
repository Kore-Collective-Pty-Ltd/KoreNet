using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Connectivity health check for a <typeparamref name="TContext"/> bound to
/// SQL Server / Azure SQL. Mirror of PostgresHealthCheck&lt;TContext&gt;.
/// </summary>
public sealed class SqlServerHealthCheck<TContext> : IHealthCheck where TContext : DbContext
{
    private readonly IServiceScopeFactory _scopeFactory;

    public SqlServerHealthCheck(IServiceScopeFactory scopeFactory)
    {
        _scopeFactory = scopeFactory;
    }

    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            using var scope = _scopeFactory.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<TContext>();
            var canConnect = await dbContext.Database.CanConnectAsync(cancellationToken);
            return canConnect
                ? HealthCheckResult.Healthy($"SQL Server connection OK for {typeof(TContext).Name}")
                : HealthCheckResult.Unhealthy($"Cannot connect to SQL Server for {typeof(TContext).Name}");
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy($"SQL Server health check failed for {typeof(TContext).Name}", ex);
        }
    }
}
