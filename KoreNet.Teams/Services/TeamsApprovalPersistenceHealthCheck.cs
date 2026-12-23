using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.Teams.Services;

public sealed class TeamsApprovalPersistenceHealthCheck(IServiceScopeFactory scopes) : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            using var scope = scopes.CreateScope();
            var database = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            await database.Database.ExecuteSqlRawAsync("""
                SELECT TOP 0 a.id, d.id, c.id, l.id, o.id
                FROM teams.teams_approval a, teams.teams_approval_decision d,
                     teams.teams_case c, teams.teams_audit_log l, teams.teams_approval_outbox o, teams.teams_card_nonce n
                """, cancellationToken);
            var deadline = DateTime.UtcNow.AddMinutes(-30);
            if (await database.TeamsApprovalOutbox.AnyAsync(entry => (!entry.BusDelivered || !entry.TeamsDelivered)
                && entry.CreatedAt < deadline, cancellationToken))
                // Overdue notification rows are a data backlog (durable records retained), not a
                // service-health failure. Unhealthy here gates /health probe endpoints and
                // crash-loops the very consumers that drain the outbox. Degraded keeps the
                // signal in health output and monitoring without failing probe gates.
                return HealthCheckResult.Degraded("Approval notifications are overdue; durable records retained");
            return HealthCheckResult.Healthy("Approval persistence available");
        }
        catch (Exception) when (!cancellationToken.IsCancellationRequested)
        {
            return HealthCheckResult.Unhealthy("Approval persistence unavailable or schema not installed");
        }
    }
}