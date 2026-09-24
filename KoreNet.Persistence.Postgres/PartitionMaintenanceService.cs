using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.Postgres;

public sealed class PartitionMaintenanceService<TContext> : BackgroundService where TContext : DbContext
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<PartitionMaintenanceService<TContext>> _logger;
    private readonly PartitionMaintenanceOptions _options;

    public PartitionMaintenanceService(
        IServiceScopeFactory scopeFactory,
        ILogger<PartitionMaintenanceService<TContext>> logger,
        PartitionMaintenanceOptions? options = null)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _options = options ?? new PartitionMaintenanceOptions();
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("[PARTITION-MAINT] Starting partition maintenance for {Context}. Interval: {Interval}h",
            typeof(TContext).Name, _options.MaintenanceIntervalHours);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunMaintenanceCycleAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PARTITION-MAINT] Maintenance cycle failed for {Context}", typeof(TContext).Name);
            }

            await Task.Delay(TimeSpan.FromHours(_options.MaintenanceIntervalHours), stoppingToken);
        }
    }

    private async Task RunMaintenanceCycleAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var context = scope.ServiceProvider.GetRequiredService<TContext>();

        foreach (var tableDef in _options.PartitionedTables)
        {
            await EnsurePartitionsExistAsync(context, tableDef, ct);
        }
    }

    private async Task EnsurePartitionsExistAsync(TContext context, PartitionedTableDef tableDef, CancellationToken ct)
    {
        var now = DateTime.UtcNow;
        var startDate = now.AddMonths(-_options.PastMonths);
        var endDate = now.AddMonths(_options.FutureMonths + 1);

        var current = new DateTime(startDate.Year, startDate.Month, 1);
        while (current < endDate)
        {
            var partitionName = $"{tableDef.TableName}_y{current:yyyy}_m{current:MM}";
            var nextMonth = current.AddMonths(1);

            var checkSql = $@"
                SELECT COUNT(*) FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = '{partitionName}'
                AND n.nspname = '{tableDef.Schema}'";

            var exists = false;
            try
            {
                var conn = context.Database.GetDbConnection();
                if (conn.State != System.Data.ConnectionState.Open)
                    await conn.OpenAsync(ct);

                using var cmd = conn.CreateCommand();
                cmd.CommandText = checkSql;
                var result = await cmd.ExecuteScalarAsync(ct);
                exists = Convert.ToInt64(result) > 0;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[PARTITION-MAINT] Failed to check partition {Partition}", partitionName);
            }

            if (!exists)
            {
                var createSql = $@"
                    CREATE TABLE IF NOT EXISTS {tableDef.Schema}.{partitionName}
                    PARTITION OF {tableDef.Schema}.{tableDef.TableName}
                    FOR VALUES FROM ('{current:yyyy-MM-dd}') TO ('{nextMonth:yyyy-MM-dd}')";

                try
                {
                    await context.Database.ExecuteSqlRawAsync(createSql, ct);
                    _logger.LogInformation("[PARTITION-MAINT] Created partition {Partition} for {Table}",
                        partitionName, tableDef.TableName);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PARTITION-MAINT] Failed to create partition {Partition} (may already exist or table not partitioned)",
                        partitionName);
                }
            }

            current = nextMonth;
        }
    }
}

public sealed class PartitionMaintenanceOptions
{
    public int MaintenanceIntervalHours { get; set; } = 24;
    public int PastMonths { get; set; } = 12;
    public int FutureMonths { get; set; } = 12;
    public List<PartitionedTableDef> PartitionedTables { get; set; } =
    [
        new() { TableName = "ledger_entries", Schema = "public", PartitionColumn = "created_at_utc" },
        new() { TableName = "ledger_accounts", Schema = "public", PartitionColumn = "created_at_utc" },
        new() { TableName = "account_balances", Schema = "public", PartitionColumn = "created_at_utc" },
        new() { TableName = "forensic_events", Schema = "public", PartitionColumn = "created_at_utc" },
        new() { TableName = "evidence_bundles", Schema = "public", PartitionColumn = "created_at_utc" },
    ];
}

public sealed class PartitionedTableDef
{
    public string TableName { get; set; } = "";
    public string Schema { get; set; } = "public";
    public string PartitionColumn { get; set; } = "created_at_utc";
}
