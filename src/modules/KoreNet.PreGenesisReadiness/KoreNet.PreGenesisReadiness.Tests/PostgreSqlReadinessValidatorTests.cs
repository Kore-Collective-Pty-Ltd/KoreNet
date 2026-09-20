using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class PostgreSqlReadinessValidatorTests
{
    /// <summary>Facts measured from korenet_fabric on 2026-09-20.</summary>
    private static readonly Dictionary<string, int> MeasuredSchemas = new(StringComparer.Ordinal)
    {
        ["readiness_core"] = 4,
        ["readiness_audit"] = 1,
        ["ops"] = 14,
        ["settlement"] = 12,
    };

    private static readonly Dictionary<string, long> MeasuredTables = new(StringComparer.Ordinal)
    {
        ["ops.notification_outbox"] = 0,
        ["payments_sa.outbox_messages"] = 0,
        ["readiness_audit.readiness_audit_entries"] = 33_100_000,
    };

    /// <summary>The original validator emitted these 14 names; none may silently disappear.</summary>
    private static readonly string[] OriginalCheckNames =
    {
        "server_reachable", "schemas_deployed", "migrations_current",
        "connection_strings_from_keyvault", "roles_permissions_correct", "connection_pool_healthy",
        "replication_ha_acceptable", "backups_configured", "performance_metrics_acceptable",
        "no_long_running_locks", "no_failed_migrations", "outbox_tables_healthy",
        "audit_tables_writable", "storage_thresholds_acceptable",
    };

    private sealed class FakeProbe(
        IReadOnlyDictionary<string, int> schemas,
        IReadOnlyDictionary<string, long> tables,
        Exception? pingThrows = null) : IReadinessFactProbe
    {
        private readonly FakeFactProbe _inner = Build(schemas, tables, pingThrows);

        private static FakeFactProbe Build(
            IReadOnlyDictionary<string, int> schemas,
            IReadOnlyDictionary<string, long> tables,
            Exception? throws)
        {
            var probe = new FakeFactProbe { Throws = throws };
            foreach (var (schema, count) in schemas)
            {
                probe.WithSchema(schema, count);
            }
            foreach (var (key, rows) in tables)
            {
                var parts = key.Split('.', 2);
                probe.WithTable(parts[0], parts[1], rows);
            }
            return probe;
        }

        public Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default) =>
            _inner.InspectTableAsync(schema, table, ct);

        public Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default) =>
            _inner.InspectSchemaAsync(schema, ct);

        public Task<long> CountWhereAsync(
            string schema, string table, string column, ColumnCondition condition, CancellationToken ct = default) =>
            _inner.CountWhereAsync(schema, table, column, condition, ct);

        public Task<long> CountMatchingAsync(
            string schema, string table, string column, string value, CancellationToken ct = default) =>
            _inner.CountMatchingAsync(schema, table, column, value, ct);

        public Task<long> CountMatchingWhereAsync(
            string schema, string table, string matchColumn, string matchValue,
            string conditionColumn, ColumnCondition condition, CancellationToken ct = default) =>
            _inner.CountMatchingWhereAsync(
                schema, table, matchColumn, matchValue, conditionColumn, condition, ct);

        public Task PingAsync(CancellationToken ct = default) => _inner.PingAsync(ct);
    }

    private sealed class FakeMigrations(IReadOnlyList<string> handStamped) : IMigrationIntegrityProbe
    {
        public Task<IReadOnlyList<string>> GetHandStampedMigrationIdsAsync(CancellationToken ct = default) =>
            Task.FromResult(handStamped);
    }

    private static PostgreSqlReadinessValidator Validator(
        IReadinessFactProbe? probe, IMigrationIntegrityProbe? migrations) =>
        new(NullLogger<PostgreSqlReadinessValidator>.Instance, probe, migrations);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(
        IReadinessFactProbe? probe, IMigrationIntegrityProbe? migrations) =>
        (await Validator(probe, migrations).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    private static FakeProbe HealthyProbe(Exception? pingThrows = null) =>
        new(MeasuredSchemas, MeasuredTables, pingThrows);

    [Fact]
    public async Task No_Original_Check_Name_Disappears()
    {
        var checks = await RunAsync(HealthyProbe(), new FakeMigrations([]));

        checks.Select(c => c.CheckName).Should().Contain(OriginalCheckNames);
    }

    [Fact]
    public async Task Server_Unreachable_Fails_Instead_Of_Passing()
    {
        var checks = await RunAsync(
            HealthyProbe(new TimeoutException("no route to host")), new FakeMigrations([]));

        var check = Check(checks, "server_reachable");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("unreachable");
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null, migrations: null);

        Check(checks, "server_reachable").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Missing_Schema_Fails()
    {
        var withoutOps = MeasuredSchemas
            .Where(kv => kv.Key != "ops")
            .ToDictionary(kv => kv.Key, kv => kv.Value, StringComparer.Ordinal);

        var checks = await RunAsync(
            new FakeProbe(withoutOps, MeasuredTables), new FakeMigrations([]));

        var check = Check(checks, "schemas_deployed");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("ops");
    }

    [Fact]
    public async Task Empty_Schema_Counts_As_Missing()
    {
        var emptyOps = new Dictionary<string, int>(MeasuredSchemas, StringComparer.Ordinal) { ["ops"] = 0 };

        var checks = await RunAsync(
            new FakeProbe(emptyOps, MeasuredTables), new FakeMigrations([]));

        Check(checks, "schemas_deployed").Status.Should().Be(CheckStatus.Failed);
    }

    /// <summary>
    /// Ten such rows exist in the live estate (§0.8). The check must report that, not pass.
    /// </summary>
    [Fact]
    public async Task Hand_Stamped_Migration_Rows_Fail_The_Check()
    {
        var handStamped = new[]
        {
            "CreateVaultForcedCreditsTable", "CreateBeneficiariesTable",
        };

        var checks = await RunAsync(HealthyProbe(), new FakeMigrations(handStamped));

        var check = Check(checks, "no_failed_migrations");
        check.Status.Should().Be(CheckStatus.Failed);
        check.EvidenceJson.Should().Contain("CreateVaultForcedCreditsTable");
    }

    [Fact]
    public async Task Clean_Migration_History_Passes_With_Evidence()
    {
        var checks = await RunAsync(HealthyProbe(), new FakeMigrations([]));

        var check = Check(checks, "no_failed_migrations");
        check.Status.Should().Be(CheckStatus.Passed);
        check.IsEvidenced.Should().BeTrue();
    }

    [Fact]
    public async Task Missing_Outbox_Table_Fails()
    {
        var withoutOutbox = MeasuredTables
            .Where(kv => kv.Key != "payments_sa.outbox_messages")
            .ToDictionary(kv => kv.Key, kv => kv.Value, StringComparer.Ordinal);

        var checks = await RunAsync(
            new FakeProbe(MeasuredSchemas, withoutOutbox), new FakeMigrations([]));

        Check(checks, "outbox_tables_healthy").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Unprobeable_Checks_Are_Skipped_Never_Passed()
    {
        var checks = await RunAsync(HealthyProbe(), new FakeMigrations([]));

        foreach (var name in new[] { "backups_configured", "roles_permissions_correct", "migrations_current" })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Every_Pass_Carries_Evidence()
    {
        var checks = await RunAsync(HealthyProbe(), new FakeMigrations([]));

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed && !c.IsEvidenced);
    }

    /// <summary>Against the live estate the domain cannot be ready: 10 hand-stamped rows exist.</summary>
    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var handStamped = Enumerable.Range(1, 10).Select(i => $"HandStamped{i}").ToArray();

        var result = await Validator(HealthyProbe(), new FakeMigrations(handStamped))
            .ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}
