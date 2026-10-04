using KoreNet.Data.Migrator.Services;
using KoreNet.Data;
using KoreNet.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.Logging.Abstractions;
using Npgsql;
using System.Text.Json;
using System.Diagnostics;
using Testcontainers.PostgreSql;
using Xunit;
using YamlDotNet.RepresentationModel;
using KoreNet.Common.Persistence;
using System.Data.Common;

namespace KoreNet.Data.Migrator.Tests;

public sealed class MigrationDatabase : IAsyncLifetime
{
    private readonly PostgreSqlContainer container = new PostgreSqlBuilder()
        .WithImage("postgres:18-alpine")
        .WithDatabase("migration_tests")
        .WithUsername("migration_test")
        .WithPassword(Guid.NewGuid().ToString("N"))
        .WithCreateParameterModifier(parameters =>
        {
            foreach (var bindings in parameters.HostConfig.PortBindings.Values)
                foreach (var binding in bindings)
                    binding.HostIP = "127.0.0.1";
        })
        .Build();

    public string ConnectionString => container.GetConnectionString();
    public Task InitializeAsync() => container.StartAsync();
    public Task DisposeAsync() => container.DisposeAsync().AsTask();

    public async Task<(int ExitCode, string Output)> RunSqlBatchAsync(string directory, string expectedDatabase = "migration_tests")
    {
        var connection = new NpgsqlConnectionStringBuilder(ConnectionString);
        var start = new ProcessStartInfo(Environment.GetEnvironmentVariable("KORENET_MIGRATION_PYTHON")
            ?? (OperatingSystem.IsWindows() ? "python" : "python3"))
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        foreach (var argument in new[] { Path.Combine(AppContext.BaseDirectory, "SqlRunner", "migrate.py"),
                     "--migration-path", directory, "--expected-database", expectedDatabase })
            start.ArgumentList.Add(argument);
        start.Environment.Remove("PGSERVICE");
        start.Environment.Remove("PGSERVICEFILE");
        start.Environment.Remove("KORENET_PG_MIGRATION_DSN");
        start.Environment["PGHOST"] = connection.Host;
        start.Environment["PGPORT"] = connection.Port.ToString(System.Globalization.CultureInfo.InvariantCulture);
        start.Environment["PGDATABASE"] = connection.Database;
        start.Environment["PGUSER"] = connection.Username;
        start.Environment["PGPASSWORD"] = connection.Password;
        start.Environment["PGSSLMODE"] = "disable";
        using var process = Process.Start(start)!;
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        try { await process.WaitForExitAsync(timeout.Token); }
        catch (OperationCanceledException) { process.Kill(entireProcessTree: true); throw; }
        return (process.ExitCode, await stdout + await stderr);
    }

    public async Task<object?> ScalarAsync(string sql)
    {
        await using var connection = KoreDb.CreateResolved(ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.Command(KoreDb.Sql(sql, null, null));
        return await command.ExecuteScalarAsync();
    }

    public async Task<(long ExitCode, string Output)> RunAppendOnlyJobAsync()
    {
        foreach (var file in new[] { "001_CreateAppendOnlyTriggers.sql", "002_ValidateAppendOnlyEnforcement.sql" })
        {
            await container.CopyAsync(await File.ReadAllBytesAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", file)),
                $"/app/Migrations/Scripts/{file}");
        }
        var yaml = new YamlStream();
        using var source = File.OpenText(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "migration-job.yaml"));
        yaml.Load(source);
        var root = (YamlMappingNode)yaml.Documents[0].RootNode;
        var spec = (YamlMappingNode)root.Children[new YamlScalarNode("spec")];
        Assert.Equal("true", ((YamlScalarNode)spec.Children[new YamlScalarNode("suspend")]).Value);
        var template = (YamlMappingNode)spec.Children[new YamlScalarNode("template")];
        var pod = (YamlMappingNode)template.Children[new YamlScalarNode("spec")];
        var containers = (YamlSequenceNode)pod.Children[new YamlScalarNode("containers")];
        var jobContainer = (YamlMappingNode)containers.Children[0];
        Assert.Equal("postgres:18-alpine", ((YamlScalarNode)jobContainer.Children[new YamlScalarNode("image")]).Value);
        var command = ((YamlSequenceNode)jobContainer.Children[new YamlScalarNode("command")]).Children
            .Cast<YamlScalarNode>().Select(node => node.Value!).ToArray();
        Assert.Equal(new[] { "/bin/sh", "-ec" }, command.Take(2).ToArray());
        Assert.DoesNotContain("sqlcmd", command[2], StringComparison.OrdinalIgnoreCase);
        var config = "[korenet-migrations]\nhost=/var/run/postgresql\ndbname=migration_tests\nuser=migration_test\nsslmode=disable\n";
        await container.CopyAsync(System.Text.Encoding.UTF8.GetBytes(config), "/tmp/migration-test-service.conf");
        var process = await container.ExecAsync(new[]
        {
            "env",
            "PGSERVICEFILE=/tmp/migration-test-service.conf",
            "PGSERVICE=korenet-migrations",
            "CORRELATION_ID=00000000-0000-4000-8000-000000000001"
        }.Concat(command).ToArray());
        return (process.ExitCode, process.Stdout);
    }

    public async Task ExecuteAsync(string sql)
    {
        await using var connection = KoreDb.CreateResolved(ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.Command(KoreDb.Sql(sql, null, null));
        await command.ExecuteNonQueryAsync();
    }

    public Task ResetAsync() => ExecuteAsync("""
        DROP SCHEMA IF EXISTS migrations CASCADE;
        DROP SCHEMA IF EXISTS ledger CASCADE;
        DROP SCHEMA public CASCADE;
        CREATE SCHEMA public;
        CREATE SCHEMA ledger;
        CREATE TABLE public.transactions (id integer PRIMARY KEY, amount numeric(30,12), memo text);
        CREATE TABLE public.transaction_lines (LIKE public.transactions INCLUDING ALL);
        CREATE TABLE public.ledger_entries (LIKE public.transactions INCLUDING ALL);
        CREATE TABLE public.ledgers (LIKE public.transactions INCLUDING ALL);
        CREATE TABLE ledger.transactions (LIKE public.transactions INCLUDING ALL);
        CREATE TABLE ledger.transaction_lines (LIKE public.transaction_lines INCLUDING ALL);
        CREATE TABLE ledger.ledger_entries (LIKE public.ledger_entries INCLUDING ALL);
        CREATE TABLE ledger.ledgers (LIKE public.ledgers INCLUDING ALL);
        """);
}

public class PostgresMigrationIntegrationTests(MigrationDatabase database) : IClassFixture<MigrationDatabase>
{
    [Fact]
    public async Task KorsHealthUsesNativePostgresAndDoesNotCreateTables()
    {
        await database.ResetAsync();
        var before = await database.ScalarAsync("SELECT count(*) FROM information_schema.tables WHERE table_schema IN ('public', 'ledger')");
        var result = await KORS.GoLive.Module.Services.PostgreSqlHealthProbe.CheckAsync(
            database.ConnectionString, NullLogger.Instance);
        Assert.True(result.IsHealthy);
        Assert.Equal("HEALTHY", result.Status);
        Assert.Null(result.ErrorMessage);
        Assert.Equal(before, await database.ScalarAsync("SELECT count(*) FROM information_schema.tables WHERE table_schema IN ('public', 'ledger')"));
    }

    [Theory]
    [InlineData(null, "NOT_CONFIGURED")]
    [InlineData(" ", "NOT_CONFIGURED")]
    [InlineData("Host=localhost", "INVALID_CONFIGURATION")]
    [InlineData("unsupported=test-secret", "UNREACHABLE")]
    public async Task KorsHealthRejectsMissingOrInvalidPostgresConfiguration(string? configuration, string status)
    {
        var result = await KORS.GoLive.Module.Services.PostgreSqlHealthProbe.CheckAsync(configuration, NullLogger.Instance);
        Assert.False(result.IsHealthy);
        Assert.Equal(status, result.Status);
        Assert.DoesNotContain("test-secret", result.ErrorMessage);
    }

    [Fact]
    public async Task KorsHealthPropagatesCallerCancellation()
    {
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            KORS.GoLive.Module.Services.PostgreSqlHealthProbe.CheckAsync(
                database.ConnectionString, NullLogger.Instance, new CancellationToken(true)));
    }

    private LedgerHashValidator HashValidator() => new(database.ConnectionString, NullLogger<LedgerHashValidator>.Instance,
        new[] { "transactions", "transaction_lines", "ledger_entries", "ledgers" }
            .Select(table => new LedgerTableDef($"public.{table}", $"ledger.{table}", "id")));
    private PostMigrationVerifier PostVerifier() => new(database.ConnectionString, NullLogger<PostMigrationVerifier>.Instance);

    [Fact]
    public void LegacyVersionColumnsRemainMappedAlongsidePostgresConcurrency()
    {
        var options = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseKoreDb(database.ConnectionString).Options;
        using var context = new KoreNetLedgerDbContext(options);
        Assert.NotNull(context.GetService<IMigrationsAssembly>().ModelSnapshot);
        Assert.False(context.Database.HasPendingModelChanges());
        foreach (var entityType in new[] { typeof(LedgerAccountEntity), typeof(LedgerEntryEntity),
                     typeof(AccountBalanceEntity), typeof(LiquidityStateEntity), typeof(EvidenceBundleEntity) })
        {
            var entity = context.Model.FindEntityType(entityType)!;
            var legacy = entity.FindProperty("RowVersion")!;
            Assert.Equal("bytea", legacy.GetColumnType());
            Assert.False(legacy.IsConcurrencyToken);
            Assert.Equal(Microsoft.EntityFrameworkCore.Metadata.ValueGenerated.Never, legacy.ValueGenerated);
            var version = entity.FindProperty("PostgresVersion")!;
            Assert.Equal(typeof(uint), version.ClrType);
            Assert.True(version.IsConcurrencyToken);
            Assert.Equal("xmin", version.GetColumnName());
            Assert.Equal(Microsoft.EntityFrameworkCore.Metadata.ValueGenerated.OnAddOrUpdate, version.ValueGenerated);
        }
        var script = context.Database.GenerateCreateScript();
        Assert.DoesNotContain("uniqueidentifier", script, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("nvarchar", script, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("rowversion", script.ToLowerInvariant().Replace("\"rowversion\"", ""));
        Assert.DoesNotContain("\"xmin\" xid", script);
    }

    [Fact]
    public async Task LedgerModelRejectsStaleWritersOnPostgres()
    {
        await database.ResetAsync();
        var options = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseKoreDb(database.ConnectionString, null, npgsql: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"), sqlserver: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger")).Options;
        await using var setup = new KoreNetLedgerDbContext(options);
        Assert.EndsWith("_PostgreSqlLedgerBaseline", Assert.Single(setup.Database.GetMigrations()));
        await setup.Database.MigrateAsync();
        Assert.Empty(await setup.Database.GetPendingMigrationsAsync());
        await setup.Database.MigrateAsync();
        var account = new LedgerAccountEntity
        {
            AccountId = "migration-test-account", AccountType = "ASSET", AccountClass = "TREASURY",
            AccountName = "Original", CurrencyCode = "USD", OwnerType = "SYSTEM",
            OwnerId = "migration-test-owner", CreatedBy = "integration-test", CreatedAt = DateTime.UtcNow,
            RowVersion = new byte[] { 0, 0, 0, 0, 0, 0, 1, 255 }
        };
        setup.LedgerAccounts.Add(account);
        await setup.SaveChangesAsync();
        Assert.Equal("00000000000001ff", await database.ScalarAsync(
            "SELECT encode(\"RowVersion\", 'hex') FROM ledger.\"LedgerAccounts\""));
        await using var first = new KoreNetLedgerDbContext(options);
        await using var stale = new KoreNetLedgerDbContext(options);
        var firstAccount = await first.LedgerAccounts.SingleAsync();
        var staleAccount = await stale.LedgerAccounts.SingleAsync();
        firstAccount.AccountName = "First writer";
        await first.SaveChangesAsync();
        staleAccount.AccountName = "Stale writer";
        await Assert.ThrowsAsync<DbUpdateConcurrencyException>(() => stale.SaveChangesAsync());
        Assert.Equal("00000000000001ff", await database.ScalarAsync(
            "SELECT encode(\"RowVersion\", 'hex') FROM ledger.\"LedgerAccounts\""));
        Assert.Equal("First writer", await database.ScalarAsync("SELECT \"AccountName\" FROM ledger.\"LedgerAccounts\""));
        stale.Entry(staleAccount).State = EntityState.Deleted;
        await Assert.ThrowsAsync<DbUpdateConcurrencyException>(() => stale.SaveChangesAsync());
        Assert.Equal(1L, await database.ScalarAsync("SELECT count(*) FROM ledger.\"LedgerAccounts\""));
    }

    [Fact]
    public async Task PostgreSqlBaselinePreservesExistingPublicCanonicalLedger()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE public."LedgerEntries" (
                "Id" uuid PRIMARY KEY,
                "Amount" numeric(28,8) NOT NULL,
                "TargetAccountId" text NOT NULL,
                "DestinationVaultId" text,
                "EntryHash" text NOT NULL
            );
            INSERT INTO public."LedgerEntries" VALUES (
                '00000000-0000-4000-8000-000000000007',
                12.12345678, 'unresolved-account-reference', 'distinct-vault-reference',
                'recorded-test-hash-not-a-finality-attestation'
            );
            """);
        const string rowQuery = """
            SELECT row_to_json(entry)::text FROM public."LedgerEntries" entry
            WHERE "Id" = '00000000-0000-4000-8000-000000000007'
            """;
        const string schemaQuery = """
            SELECT json_agg(json_build_array(attname, format_type(atttypid, atttypmod), attnotnull)
                ORDER BY attnum)::text
            FROM pg_attribute
            WHERE attrelid = 'public."LedgerEntries"'::regclass
                AND attnum > 0 AND NOT attisdropped
            """;
        var originalRow = await database.ScalarAsync(rowQuery);
        var originalSchema = await database.ScalarAsync(schemaQuery);
        Assert.NotNull(originalRow);
        Assert.NotNull(originalSchema);
        var options = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseKoreDb(database.ConnectionString, null, npgsql: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"), sqlserver: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger")).Options;
        await using var context = new KoreNetLedgerDbContext(options);

        var migration = Assert.Single(context.Database.GetMigrations());
        var script = context.GetService<IMigrator>().GenerateScript(
            fromMigration: "0", toMigration: migration,
            options: MigrationsSqlGenerationOptions.Idempotent);
        await database.ExecuteAsync(script);
        await database.ExecuteAsync(script);
        await context.Database.MigrateAsync();

        Assert.Equal(originalRow, await database.ScalarAsync(rowQuery));
        Assert.Equal(originalSchema, await database.ScalarAsync(schemaQuery));
        Assert.Equal(1L, await database.ScalarAsync("SELECT count(*) FROM public.\"LedgerEntries\""));
        Assert.Equal(0L, await database.ScalarAsync("SELECT count(*) FROM ledger.\"LedgerAccounts\""));
        Assert.Equal(0L, await database.ScalarAsync("SELECT count(*) FROM ledger.\"LedgerEntries\""));
        Assert.Single(await context.Database.GetAppliedMigrationsAsync());
        Assert.Empty(await context.Database.GetPendingMigrationsAsync());
    }

    [Fact]
    public async Task PostgreSqlBaselineDoesNotAdoptOrOverwriteExistingLedgerTables()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE ledger."LedgerAccounts" ("Id" integer PRIMARY KEY, original_claim text);
            INSERT INTO ledger."LedgerAccounts" VALUES (42, 'RECORDED_UNVERIFIED');
            """);
        var options = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseKoreDb(database.ConnectionString, null, npgsql: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"), sqlserver: postgres => postgres.MigrationsHistoryTable("__EFMigrationsHistory", "ledger")).Options;
        await using var context = new KoreNetLedgerDbContext(options);
        var error = await Assert.ThrowsAsync<PostgresException>(() => context.Database.MigrateAsync());
        Assert.Equal(PostgresErrorCodes.DuplicateTable, error.SqlState);
        Assert.Equal("RECORDED_UNVERIFIED", await database.ScalarAsync(
            "SELECT original_claim FROM ledger.\"LedgerAccounts\" WHERE \"Id\" = 42"));
        Assert.Empty(await context.Database.GetAppliedMigrationsAsync());
        Assert.Equal(true, await database.ScalarAsync("SELECT to_regclass('ledger.\"AccountBalances\"') IS NULL"));
    }

    [Fact]
    public async Task SqlRunnerPreservesHistoryAndRollsBackTheEntireFailedBatch()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("DROP SCHEMA IF EXISTS migrations CASCADE");
        var directory = Directory.CreateTempSubdirectory("postgres-batch-").FullName;
        try
        {
            await File.WriteAllTextAsync(Path.Combine(directory, "001.sql"), """
                CREATE TABLE public.historical_claims (id integer PRIMARY KEY, amount numeric(38,18), status text);
                INSERT INTO public.historical_claims VALUES (1, -12.123456789012345678, 'RECORDED_UNVERIFIED');
                """);
            var failurePath = Path.Combine(directory, "002.sql");
            await File.WriteAllTextAsync(failurePath, "SELECT 1/0;");
            var failed = await database.RunSqlBatchAsync(directory);
            Assert.Equal(1, failed.ExitCode);
            Assert.Contains("FAILED", failed.Output);
            Assert.Equal(true, await database.ScalarAsync("SELECT to_regclass('public.historical_claims') IS NULL"));
            Assert.Equal(true, await database.ScalarAsync("SELECT to_regclass('migrations.postgres_migration_history') IS NULL"));

            File.Delete(failurePath);
            var success = await database.RunSqlBatchAsync(directory);
            Assert.Equal(0, success.ExitCode);
            using var report = JsonDocument.Parse(success.Output);
            Assert.Equal("BATCH_COMMITTED", report.RootElement.GetProperty("status").GetString());
            Assert.False(report.RootElement.GetProperty("dataParityVerified").GetBoolean());
            Assert.Equal("-12.123456789012345678:RECORDED_UNVERIFIED", await database.ScalarAsync(
                "SELECT amount::text || ':' || status FROM public.historical_claims WHERE id = 1"));
            var repeat = await database.RunSqlBatchAsync(directory);
            Assert.Equal(0, repeat.ExitCode);
            using var repeatedReport = JsonDocument.Parse(repeat.Output);
            Assert.Equal(0, repeatedReport.RootElement.GetProperty("applied").GetArrayLength());
            Assert.Equal(1, repeatedReport.RootElement.GetProperty("skipped").GetArrayLength());
            Assert.Equal(1L, await database.ScalarAsync("SELECT count(*) FROM public.historical_claims"));

            await File.AppendAllTextAsync(Path.Combine(directory, "001.sql"), "\nSELECT 2;");
            Assert.Equal(1, (await database.RunSqlBatchAsync(directory)).ExitCode);
            Assert.Equal(1L, await database.ScalarAsync("SELECT count(*) FROM migrations.postgres_migration_history"));
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    [Fact]
    public async Task SqlRunnerRejectsWrongDatabaseBeforeSchemaWrites()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("DROP SCHEMA IF EXISTS migrations CASCADE");
        var directory = Directory.CreateTempSubdirectory("postgres-target-").FullName;
        try
        {
            await File.WriteAllTextAsync(Path.Combine(directory, "001.sql"), "CREATE TABLE public.must_not_exist (id integer);");
            Assert.Equal(1, (await database.RunSqlBatchAsync(directory, "wrong_target")).ExitCode);
            Assert.Equal(true, await database.ScalarAsync("SELECT to_regclass('public.must_not_exist') IS NULL"));
            Assert.Equal(true, await database.ScalarAsync("SELECT to_regnamespace('migrations') IS NULL"));
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    [Fact]
    public async Task PackagedPostgresJobRunsActualScriptsAndFailsBeforeSuccessOnSqlErrors()
    {
        await database.ResetAsync();
        var missingTables = await database.RunAppendOnlyJobAsync();
        Assert.NotEqual(0, missingTables.ExitCode);
        Assert.Contains("migration.failed", missingTables.Output);
        Assert.DoesNotContain("migration.append_only.verified", missingTables.Output);

        await database.ExecuteAsync("""
            CREATE TABLE ledger."GenesisAnchors" ("Id" uuid PRIMARY KEY);
            CREATE TABLE ledger."ForensicEvents" ("Id" uuid PRIMARY KEY);
            """);
        var applied = await database.RunAppendOnlyJobAsync();
        Assert.Equal(0, applied.ExitCode);
        Assert.Contains("migration.append_only.verified", applied.Output);
        Assert.DoesNotContain("migration.failed", applied.Output);
        Assert.Equal(0, (await database.RunAppendOnlyJobAsync()).ExitCode);
    }

    [Fact]
    public async Task PostgreSqlAppendOnlyScriptsPreserveRowsAndAllowInserts()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE ledger."GenesisAnchors" ("Id" uuid PRIMARY KEY, payload text);
            CREATE TABLE ledger."ForensicEvents" ("Id" uuid PRIMARY KEY, payload text);
            """);
        var migration = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "001_CreateAppendOnlyTriggers.sql"));
        var validation = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "002_ValidateAppendOnlyEnforcement.sql"));
        await database.ExecuteAsync(migration);
        await database.ExecuteAsync(migration);
        await database.ExecuteAsync(validation);
        foreach (var table in new[] { "GenesisAnchors", "ForensicEvents" })
        {
            await database.ExecuteAsync($"INSERT INTO ledger.\"{table}\" VALUES (gen_random_uuid(), 'test fixture')");
            foreach (var statement in new[]
            {
                $"UPDATE ledger.\"{table}\" SET payload = 'changed'",
                $"DELETE FROM ledger.\"{table}\"",
                $"TRUNCATE ledger.\"{table}\"",
                $"SET session_replication_role = replica; DELETE FROM ledger.\"{table}\""
            })
            {
                var error = await Assert.ThrowsAsync<PostgresException>(() => database.ExecuteAsync(statement));
                Assert.Equal("P7501", error.SqlState);
            }
        }
        await database.ExecuteAsync(validation);
        await using var connection = KoreDb.CreateResolved(database.ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.Command(KoreDb.Sql("""
            SELECT (SELECT count(*) FROM ledger."GenesisAnchors" WHERE payload = 'test fixture')
                 + (SELECT count(*) FROM ledger."ForensicEvents" WHERE payload = 'test fixture')
            """, null, null));
        Assert.Equal(2L, await command.ExecuteScalarAsync());
    }

    [Fact]
    public async Task AppendOnlyValidationRejectsMissingDisabledAndIneffectiveTriggers()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE ledger."GenesisAnchors" ("Id" uuid PRIMARY KEY);
            CREATE TABLE ledger."ForensicEvents" ("Id" uuid PRIMARY KEY);
            """);
        var migration = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "001_CreateAppendOnlyTriggers.sql"));
        var validation = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "002_ValidateAppendOnlyEnforcement.sql"));
        await Assert.ThrowsAsync<PostgresException>(() => database.ExecuteAsync(validation));
        await database.ExecuteAsync(migration);
        await database.ExecuteAsync("ALTER TABLE ledger.\"ForensicEvents\" DISABLE TRIGGER \"TR_ForensicEvents_PreventDelete\"");
        await Assert.ThrowsAsync<PostgresException>(() => database.ExecuteAsync(validation));
        await database.ExecuteAsync(migration);
        await database.ExecuteAsync("""
            CREATE OR REPLACE FUNCTION ledger.reject_audit_record_mutation()
            RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END; $$;
            """);
        await Assert.ThrowsAsync<PostgresException>(() => database.ExecuteAsync(validation));
    }

    [Fact]
    public async Task AppendOnlyMigrationRejectsMissingEfTables()
    {
        await database.ResetAsync();
        var migration = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "AppendOnly", "001_CreateAppendOnlyTriggers.sql"));
        var error = await Assert.ThrowsAsync<PostgresException>(() => database.ExecuteAsync(migration));
        Assert.Equal(PostgresErrorCodes.UndefinedTable, error.SqlState);
    }

    [Fact]
    public async Task MatchingStructuresAndExactDataPass()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            INSERT INTO public.transactions VALUES (1, 123.123456789012, 'a|b'), (2, NULL, '');
            INSERT INTO ledger.transactions SELECT * FROM public.transactions;
            """);
        var hashes = await HashValidator().ValidateAsync();
        Assert.True(hashes.AllPassed);
        Assert.Equal(4, hashes.TableHashes.Count);
        Assert.True((await PostVerifier().VerifyAsync()).Passed);
    }

    [Fact]
    public async Task PreflightCountsUnanalyzedTablesExactly()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("INSERT INTO public.transactions VALUES (1, 10.000000000001, NULL), (2, 20, '')");
        var verifier = new PreFlightValidator(database.ConnectionString, NullLogger<PreFlightValidator>.Instance);
        var result = await verifier.ValidateAsync();
        Assert.True(result.Passed);
        Assert.Equal(2, result.PostgresTotalRows);
        Assert.Equal(2, result.TableRowCounts["\"public\".\"transactions\""]);
        Assert.Equal(8, result.PostgresTableCount);
    }

    [Fact]
    public async Task PreflightDetectsHeldMigrationAdvisoryLock()
    {
        await database.ResetAsync();
        await using var connection = KoreDb.CreateResolved(database.ConnectionString);
        await connection.OpenAsync();
        await using var transaction = await connection.BeginTransactionAsync();
        await using var command = connection.Command(KoreDb.Sql("SELECT pg_advisory_xact_lock(777777)", null, null), transaction);
        await command.ExecuteNonQueryAsync();
        var verifier = new PreFlightValidator(database.ConnectionString, NullLogger<PreFlightValidator>.Instance);
        var result = await verifier.ValidateAsync();
        Assert.False(result.Passed);
        Assert.False(result.NoActiveMigrationJob);
        await transaction.RollbackAsync();
    }

    [Fact]
    public async Task ReadOnlyCommandWritesScopedEvidenceWithoutMigrationOrWriteProbes()
    {
        await database.ResetAsync();
        var directory = Directory.CreateTempSubdirectory("migration-evidence-").FullName;
        var previousConnection = Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING");
        var previousReportDirectory = Environment.GetEnvironmentVariable("MIGRATOR_REPORT_DIR");
        try
        {
            var mappingsPath = Path.Combine(directory, "mappings.json");
            await File.WriteAllTextAsync(mappingsPath, JsonSerializer.Serialize(new[]
            {
                new LedgerTableDef("public.transactions", "ledger.transactions", "id")
            }));
            Environment.SetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING", database.ConnectionString);
            Environment.SetEnvironmentVariable("MIGRATOR_REPORT_DIR", directory);
            Assert.Equal(0, await Program.Main(["--verify-only", "--mapping-file", mappingsPath]));
            var reportPath = Assert.Single(Directory.GetFiles(directory, "migration_report_*.json"));
            var report = JsonSerializer.Deserialize<MigrationReport>(await File.ReadAllTextAsync(reportPath))!;
            Assert.Equal("MAPPED_TABLE_PARITY_PASSED", report.Status);
            Assert.Single(report.ComparedMappings);
            Assert.Null(report.MigrationResult);
            Assert.Null(report.DataMigrationResult);
            Assert.Null(report.PostVerificationResult);
            Assert.Contains("Does not certify", report.VerificationScope);

            await database.ExecuteAsync("DROP TABLE ledger.transactions");
            Assert.Equal(4, await Program.Main(["--verify-only", "--mapping-file", mappingsPath]));
            Assert.Equal(2, Directory.GetFiles(directory, "migration_report_*.json").Length);
        }
        finally
        {
            Environment.SetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING", previousConnection);
            Environment.SetEnvironmentVariable("MIGRATOR_REPORT_DIR", previousReportDirectory);
            Directory.Delete(directory, recursive: true);
        }
    }

    [Fact]
    public async Task QuotedCaseSensitiveTablesAreComparedWithoutRenaming()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE public."SourceEntries" ("Id" integer PRIMARY KEY, amount numeric(30,12));
            CREATE TABLE ledger."TargetEntries" (LIKE public."SourceEntries" INCLUDING ALL);
            INSERT INTO public."SourceEntries" VALUES (1, 1.000000000001);
            INSERT INTO ledger."TargetEntries" SELECT * FROM public."SourceEntries";
            """);
        var validator = new LedgerHashValidator(database.ConnectionString, NullLogger<LedgerHashValidator>.Instance,
            [new("public.SourceEntries", "ledger.TargetEntries", "Id")]);
        Assert.True((await validator.ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task NonUniqueComparisonKeysFail()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            ALTER TABLE public.transactions DROP CONSTRAINT transactions_pkey;
            INSERT INTO public.transactions VALUES (1, 10, 'a'), (1, 20, 'b');
            """);
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task MissingTargetCannotBeSkippedAsPassed()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("DROP TABLE ledger.transactions");
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task SubFourDecimalDifferencesFail()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            INSERT INTO public.transactions VALUES (1, 1.000000000001, NULL);
            INSERT INTO ledger.transactions VALUES (1, 1.000000000002, NULL);
            """);
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task MissingPrimaryKeyFailsEvenForEmptyTables()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("ALTER TABLE ledger.transactions DROP CONSTRAINT transactions_pkey");
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task DifferentDefaultsAndCheckConstraintsFail()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("ALTER TABLE ledger.transactions ALTER COLUMN memo SET DEFAULT 'changed'");
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
        await database.ExecuteAsync("""
            ALTER TABLE ledger.transactions ALTER COLUMN memo DROP DEFAULT;
            ALTER TABLE public.transactions ADD CONSTRAINT positive_amount CHECK (amount >= 0);
            """);
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task MissingIndexFailsAndEquivalentIndexWithDifferentNamePasses()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("CREATE INDEX source_amount_idx ON public.transactions(amount) WHERE amount > 0");
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
        await database.ExecuteAsync("CREATE INDEX target_amount_idx ON ledger.transactions(amount) WHERE amount > 0");
        Assert.True((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task EmptyTablesWithDifferentPrecisionFail()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("ALTER TABLE ledger.transactions ALTER COLUMN amount TYPE numeric(18,4)");
        Assert.False((await HashValidator().ValidateAsync()).AllPassed);
    }

    [Fact]
    public async Task InvalidForeignKeysCannotBeWarningsWithSuccessfulVerification()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE public.parent (id integer PRIMARY KEY);
            CREATE TABLE public.child (id integer PRIMARY KEY, parent_id integer);
            INSERT INTO public.child VALUES (1, 99);
            ALTER TABLE public.child ADD CONSTRAINT parent_fk FOREIGN KEY (parent_id) REFERENCES public.parent(id) NOT VALID;
            """);
        var result = await PostVerifier().VerifyAsync();
        Assert.False(result.Passed);
        Assert.False(result.ForeignKeysValid);
    }

    [Fact]
    public async Task ProbesPreserveExistingTablesWithTheSameNames()
    {
        await database.ResetAsync();
        await database.ExecuteAsync("""
            CREATE TABLE public._migration_write_test (marker text);
            INSERT INTO public._migration_write_test VALUES ('preserve');
            CREATE TABLE public._migration_tx_test (marker text);
            INSERT INTO public._migration_tx_test VALUES ('preserve');
            """);
        Assert.True((await PostVerifier().VerifyAsync()).Passed);
        await using var connection = KoreDb.CreateResolved(database.ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.Command(KoreDb.Sql("""
            SELECT (SELECT marker FROM public._migration_write_test) = 'preserve'
               AND (SELECT marker FROM public._migration_tx_test) = 'preserve'
            """, null, null));
        Assert.Equal(true, await command.ExecuteScalarAsync());
    }
}