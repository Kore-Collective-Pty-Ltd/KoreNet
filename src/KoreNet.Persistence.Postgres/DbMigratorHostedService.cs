using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.Postgres;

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
        _ = Task.Run(async () =>
        {
            _logger.LogInformation("[DB-MIGRATOR] Applying pending migrations for {ContextType}...", typeof(TContext).Name);
            using var cts = new CancellationTokenSource(TimeSpan.FromMinutes(10));
            try
            {
                using var scope = _serviceProvider.CreateScope();
                var context = scope.ServiceProvider.GetRequiredService<TContext>();
                var pending = await context.Database.GetPendingMigrationsAsync(cts.Token);
                var pendingList = pending.ToList();
                if (pendingList.Count > 0)
                {
                    _logger.LogInformation("[DB-MIGRATOR] Found {Count} pending migrations for {ContextType}: {Migrations}",
                        pendingList.Count, typeof(TContext).Name, string.Join(", ", pendingList));
                    await context.Database.MigrateAsync(cts.Token);
                    _logger.LogInformation("[DB-MIGRATOR] Successfully applied all migrations for {ContextType}.", typeof(TContext).Name);
                }
                else
                {
                    _logger.LogInformation("[DB-MIGRATOR] No pending migrations for {ContextType}.", typeof(TContext).Name);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DB-MIGRATOR] Migration failed for {ContextType}.", typeof(TContext).Name);
            }
        }, CancellationToken.None);

        return Task.CompletedTask;
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
