using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 15 — PostgreSQL Readiness.
/// </summary>
/// <remarks>
/// Previously reported 14 hardcoded passes, including <c>server_reachable</c> without
/// connecting and <c>no_failed_migrations</c> without looking. Checks the probe cannot answer
/// are reported as <see cref="CheckStatus.Skipped"/>.
/// </remarks>
public sealed class PostgreSqlReadinessValidator : IReadinessValidator
{
    private readonly IReadinessFactProbe? _probe;
    private readonly IMigrationIntegrityProbe? _migrations;
    private readonly ILogger<PostgreSqlReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.PostgreSqlReadiness;
    public int Order => 17;

    /// <summary>Schemas the platform cannot operate without.</summary>
    private static readonly string[] RequiredSchemas = { "readiness_core", "readiness_audit", "ops", "settlement" };

    private static readonly (string Schema, string Table)[] OutboxTables =
    {
        ("ops", "notification_outbox"),
        ("payments_sa", "outbox_messages"),
    };

    public PostgreSqlReadinessValidator(
        ILogger<PostgreSqlReadinessValidator> logger,
        IReadinessFactProbe? probe = null,
        IMigrationIntegrityProbe? migrations = null)
    {
        _logger = logger;
        _probe = probe;
        _migrations = migrations;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing PostgreSQL readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            checks.Add(new CheckResult("server_reachable", "PostgreSQL/Server",
                CheckStatus.Error, "FAIL_CLOSED: no fact probe registered — cannot verify PostgreSQL", true,
                Evidence(new { probe = "unregistered" })));
        }
        else
        {
            checks.Add(await ServerReachableAsync(ct).ConfigureAwait(false));
            checks.AddRange(await SchemasDeployedAsync(ct).ConfigureAwait(false));
            checks.Add(await OutboxTablesAsync(ct).ConfigureAwait(false));
            checks.Add(await AuditTablesAsync(ct).ConfigureAwait(false));
        }

        checks.Add(await MigrationIntegrityAsync(ct).ConfigureAwait(false));

        // Answerable only from Azure control-plane or server metrics, not from a data probe.
        foreach (var (name, entity, blocker) in new (string, string, bool)[]
                 {
                     ("migrations_current", "PostgreSQL/Migrations", true),
                     ("connection_strings_from_keyvault", "PostgreSQL/Secrets", true),
                     ("roles_permissions_correct", "PostgreSQL/Permissions", true),
                     ("connection_pool_healthy", "PostgreSQL/Pool", true),
                     ("replication_ha_acceptable", "PostgreSQL/HA", false),
                     ("backups_configured", "PostgreSQL/Backups", false),
                     ("performance_metrics_acceptable", "PostgreSQL/Performance", false),
                     ("no_long_running_locks", "PostgreSQL/Locks", true),
                     ("storage_thresholds_acceptable", "PostgreSQL/Storage", false),
                 })
        {
            checks.Add(DataBackedCheck.NotYetImplemented(name, entity, name, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "PostgreSQL readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task<CheckResult> ServerReachableAsync(CancellationToken ct)
    {
        try
        {
            await _probe!.PingAsync(ct).ConfigureAwait(false);
            return new CheckResult("server_reachable", "PostgreSQL/Server",
                CheckStatus.Passed, "PostgreSQL responded to a round-trip query", true,
                Evidence(new { reachable = true, method = "SELECT 1" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new CheckResult("server_reachable", "PostgreSQL/Server",
                CheckStatus.Failed, $"PostgreSQL unreachable: {ex.GetType().Name}: {ex.Message}", true,
                Evidence(new { reachable = false, error = ex.GetType().Name }));
        }
    }

    private async Task<List<CheckResult>> SchemasDeployedAsync(CancellationToken ct)
    {
        var results = new List<CheckResult>();
        var missing = new List<string>();

        foreach (var schema in RequiredSchemas)
        {
            try
            {
                var fact = await _probe!.InspectSchemaAsync(schema, ct).ConfigureAwait(false);
                if (!fact.Exists || fact.TableCount == 0)
                {
                    missing.Add(schema);
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                results.Add(new CheckResult("schemas_deployed", "PostgreSQL/Schemas",
                    CheckStatus.Error, $"Schema inspection failed: {ex.GetType().Name}", true,
                    Evidence(new { error = ex.GetType().Name })));
                return results;
            }
        }

        results.Add(missing.Count == 0
            ? new CheckResult("schemas_deployed", "PostgreSQL/Schemas",
                CheckStatus.Passed, $"All {RequiredSchemas.Length} required schemas are deployed", true,
                Evidence(new { required = RequiredSchemas, missing = Array.Empty<string>() }))
            : new CheckResult("schemas_deployed", "PostgreSQL/Schemas",
                CheckStatus.Failed, $"Missing or empty schemas: {string.Join(", ", missing)}", true,
                Evidence(new { required = RequiredSchemas, missing })));

        return results;
    }

    private async Task<CheckResult> OutboxTablesAsync(CancellationToken ct)
    {
        try
        {
            var present = new List<string>();
            foreach (var (schema, table) in OutboxTables)
            {
                var fact = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);
                if (fact.Exists)
                {
                    present.Add($"{schema}.{table}");
                }
            }

            return present.Count == OutboxTables.Length
                ? new CheckResult("outbox_tables_healthy", "PostgreSQL/Outbox",
                    CheckStatus.Passed, $"Outbox tables present: {string.Join(", ", present)}", true,
                    Evidence(new { present }))
                : new CheckResult("outbox_tables_healthy", "PostgreSQL/Outbox",
                    CheckStatus.Failed,
                    $"Expected {OutboxTables.Length} outbox tables, found {present.Count}", true,
                    Evidence(new { expected = OutboxTables.Length, present }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new CheckResult("outbox_tables_healthy", "PostgreSQL/Outbox",
                CheckStatus.Error, $"Outbox inspection failed: {ex.GetType().Name}: {ex.Message}", true,
                Evidence(new { error = ex.GetType().Name }));
        }
    }

    private async Task<CheckResult> AuditTablesAsync(CancellationToken ct)
    {
        try
        {
            var fact = await _probe!.InspectTableAsync("readiness_audit", "readiness_audit_entries", ct)
                .ConfigureAwait(false);

            return fact.Exists
                ? new CheckResult("audit_tables_writable", "PostgreSQL/AuditTables",
                    CheckStatus.Passed, $"Audit table present with {fact.RowCount} entries", true,
                    Evidence(new { exists = true, rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult("audit_tables_writable", "PostgreSQL/AuditTables",
                    CheckStatus.Failed, "readiness_audit.readiness_audit_entries does not exist", true,
                    Evidence(new { exists = false }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new CheckResult("audit_tables_writable", "PostgreSQL/AuditTables",
                CheckStatus.Error, $"Audit table inspection failed: {ex.GetType().Name}: {ex.Message}", true,
                Evidence(new { error = ex.GetType().Name }));
        }
    }

    private async Task<CheckResult> MigrationIntegrityAsync(CancellationToken ct)
    {
        if (_migrations is null)
        {
            return DataBackedCheck.NotYetImplemented(
                "no_failed_migrations", "PostgreSQL/Migrations",
                "Migration history integrity", true);
        }

        try
        {
            var handStamped = await _migrations.GetHandStampedMigrationIdsAsync(ct).ConfigureAwait(false);

            return handStamped.Count == 0
                ? new CheckResult("no_failed_migrations", "PostgreSQL/Migrations",
                    CheckStatus.Passed, "No hand-stamped migration history rows", true,
                    Evidence(new { handStampedCount = 0 }))
                : new CheckResult("no_failed_migrations", "PostgreSQL/Migrations",
                    CheckStatus.Failed,
                    $"{handStamped.Count} hand-stamped migration rows — their DDL may never have run", true,
                    Evidence(new { handStampedCount = handStamped.Count, migrationIds = handStamped }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new CheckResult("no_failed_migrations", "PostgreSQL/Migrations",
                CheckStatus.Error, $"Migration history unreadable: {ex.GetType().Name}", true,
                Evidence(new { error = ex.GetType().Name }));
        }
    }

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
