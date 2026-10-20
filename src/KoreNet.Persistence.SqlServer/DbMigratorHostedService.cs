using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Provider-aware hosted migrator: applies pending EF Core migrations for
/// <typeparamref name="TContext"/> on a decoupled background task so a slow or
/// failing migration cannot contribute to an AggregateException that kills all
/// hosted services. Mirror of the Postgres DbMigratorHostedService — the EF
/// migrator is provider-agnostic once the context is configured.
/// </summary>
public sealed class DbMigratorHostedService<TContext> : IHostedService where TContext : DbContext
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<DbMigratorHostedService<TContext>> _logger;

    public DbMigratorHostedService(IServiceProvider serviceProvider, ILogger<DbMigratorHostedService<TContext>> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    public Task StartAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("[DB-MIGRATOR] Scheduling background migrations for {ContextType}...", typeof(TContext).Name);

        _ = Task.Run(async () =>
        {
            // Decouple from startup CT — migrations can take minutes on first deploy.
            // Throwing here would contribute to the AggregateException that kills all hosted services.
            using var cts = new CancellationTokenSource(TimeSpan.FromMinutes(15));
            var dbToken = cts.Token;

            try
            {
                using var scope = _serviceProvider.CreateScope();
                var context = scope.ServiceProvider.GetRequiredService<TContext>();
                var pending = await context.Database.GetPendingMigrationsAsync(dbToken);
                var pendingList = pending.ToList();
                if (pendingList.Count > 0)
                {
                    _logger.LogInformation("[DB-MIGRATOR] Found {Count} pending migrations for {ContextType}: {Migrations}",
                        pendingList.Count, typeof(TContext).Name, string.Join(", ", pendingList));
                    await context.Database.MigrateAsync(dbToken);
                    _logger.LogInformation("[DB-MIGRATOR] Successfully applied all migrations for {ContextType}.", typeof(TContext).Name);
                }
                else
                {
                    _logger.LogInformation("[DB-MIGRATOR] No pending migrations for {ContextType}.", typeof(TContext).Name);
                }
            }
            catch (Exception ex)
            {
                // Log but do not throw — prevents AggregateException that kills all hosted services.
                // Schema errors will surface as runtime request failures.
                _logger.LogError(ex, "[DB-MIGRATOR] Migration failed for {ContextType}.", typeof(TContext).Name);
            }
        }, CancellationToken.None);

        return Task.CompletedTask;
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
