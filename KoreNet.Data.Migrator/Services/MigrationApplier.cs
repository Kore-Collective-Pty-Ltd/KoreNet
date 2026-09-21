using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class MigrationApplier
{
    private readonly ILogger<MigrationApplier> _logger;

    public MigrationApplier(string pgCs, ILogger<MigrationApplier> logger)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(pgCs);
        _logger = logger;
    }

    public Task<MigrationApplyResult> ApplyMigrationsAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        const string error = "SCHEMA_MIGRATION_NOT_EXECUTED: This tool has no application DbContext or migration scripts configured. "
            + "Use Infrastructure/migration-runner/migration_runner.py through the approved migration workflow, "
            + "then verify schema and data parity independently. Existing history rows are not evidence of execution.";
        _logger.LogError("{MigrationError}", error);
        return Task.FromResult(new MigrationApplyResult { Success = false, Error = error });
    }
}
