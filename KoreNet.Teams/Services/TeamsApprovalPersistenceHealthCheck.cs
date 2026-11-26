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
            var database = scope.ServiceProvider.GetRequiredService<TeamsApprovalDbContext>();
            var tail = database.Database.IsSqlServer() ? "WHERE 1 = 0" : "LIMIT 0";
            await database.Database.ExecuteSqlRawAsync(
                "SELECT a.id, d.id, c.id, l.id, o.id " +
                "FROM teams.teams_approval a, teams.teams_approval_decision d, " +
                "teams.teams_case c, teams.teams_audit_log l, teams.teams_approval_outbox o, teams.teams_card_nonce n " + tail,
                cancellationToken);
            var deadline = DateTimeOffset.UtcNow.AddMinutes(-5);
            if (await database.Outbox.AnyAsync(entry => (!entry.BusDelivered || !entry.TeamsDelivered)
                && entry.CreatedAt < deadline, cancellationToken))
                return HealthCheckResult.Unhealthy("Approval notifications are overdue; durable records retained");
            return HealthCheckResult.Healthy("Approval persistence available");
        }
        catch (Exception) when (!cancellationToken.IsCancellationRequested)
        {
            return HealthCheckResult.Unhealthy("Approval persistence unavailable or schema not installed");
        }
    }
}
