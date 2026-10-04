using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// SQL Server equivalent of the Postgres PartitionMaintenanceService.
///
/// SQL Server has no declarative PARTITION OF: true sliding-window partitioning
/// requires a partition function + scheme designed per table, which is an
/// owner-level schema decision tracked under WO-2026-1004 WS-08. This
/// implementation preserves the same operational contract — a monthly shard
/// table named {table}_y{yyyy}_m{MM} is detected via sys.tables and, when
/// missing, created as a structural clone of the base table via
/// SELECT TOP (0) * INTO. Column shape is cloned; constraints, indexes and
/// partition schemes are intentionally NOT cloned — they are migration-owned.
/// </summary>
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
                SELECT COUNT(*) FROM sys.tables t
                JOIN sys.schemas s ON s.schema_id = t.schema_id
                WHERE t.name = '{partitionName.Replace("'", "''")}'
                AND s.name = '{tableDef.Schema.Replace("'", "''")}'";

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
                // Structural clone only — SQL Server partitioning (function/scheme +
                // SWITCH) is per-table design tracked under WO WS-08.
                var createSql = $@"
                    SELECT TOP (0) * INTO [{tableDef.Schema}].[{partitionName}]
                    FROM [{tableDef.Schema}].[{tableDef.TableName}]";

                try
                {
                    await context.Database.ExecuteSqlRawAsync(createSql, ct);
                    _logger.LogInformation("[PARTITION-MAINT] Created monthly shard {Partition} for {Table}",
                        partitionName, tableDef.TableName);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PARTITION-MAINT] Failed to create shard {Partition} (may already exist or base table missing)",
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
        new() { TableName = "ledger_entries", Schema = "dbo", PartitionColumn = "created_at_utc" },
        new() { TableName = "ledger_accounts", Schema = "dbo", PartitionColumn = "created_at_utc" },
        new() { TableName = "account_balances", Schema = "dbo", PartitionColumn = "created_at_utc" },
        new() { TableName = "forensic_events", Schema = "dbo", PartitionColumn = "created_at_utc" },
        new() { TableName = "evidence_bundles", Schema = "dbo", PartitionColumn = "created_at_utc" },
    ];
}

public sealed class PartitionedTableDef
{
    public string TableName { get; set; } = "";
    public string Schema { get; set; } = "dbo";
    public string PartitionColumn { get; set; } = "created_at_utc";
}
